"""Human approval and audit for a single sandbox task retry."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import StringConstraints, ValidationError

from adapters.airflow import AirflowRecovery
from adapters.replay import AdapterError, RejectedRecovery, ReplayAdapter, ReplayRecovery, StaleRecovery, UnknownRecovery
from app.db import connect
from app.incidents import RecoveryAdvice, adapter_mode, incident_advice, owned_incident, require_session
from app.schemas import ActionEvent, Proposal, RecoveryDecision, RecoveryRecord
from app.tool_contracts import ActionProposal, Contract

router = APIRouter(prefix="/incidents/{incident_id}/proposals")
Session = Annotated[UUID, Depends(require_session)]
ACTIVE = {"claimed", "submitted", "unknown"}
log = logging.getLogger("pipeline_rescue.actions")
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300, pattern=r"^[^\x00-\x1f\x7f]*$")]


class ApprovalRequest(Contract):
    """Optional body for approve.

    fix_applied unlocks a rerun for fix_then_rerun causes. input_ready unlocks it for escalate causes.
    Retry-class causes ignore both. fix_note is a short plain-text note kept in the audit trail.
    """
    fix_applied: bool = False
    input_ready: bool = False
    fix_note: Note | None = None


class PolicyRecord(RecoveryRecord):
    recovery: RecoveryAdvice | None = None


def enforce_policy(advice, request, incident, proposal):
    """Refuse a retry the recovery policy does not allow. A refusal is logged and returned as a 409."""
    code = None
    if not advice.retry_allowed:
        code = "retry_not_allowed"
    elif advice.needs_fix_confirmation and not request.fix_applied:
        code = "fix_confirmation_required"
    elif advice.needs_input_confirmation and not request.input_ready:
        code = "input_confirmation_required"
    if code:
        log.warning(
            "retry refused incident=%s proposal=%s policy=%s code=%s", incident, proposal, advice.policy, code,
        )
        raise HTTPException(409, {"code": code, "policy": advice.policy, "reason": advice.reason})


def confirmation(advice, request):
    """What the operator confirmed, for the audit trail. Retry-class causes record nothing."""
    return {
        "fix_confirmed": advice.needs_fix_confirmation and request.fix_applied,
        "input_confirmed": advice.needs_input_confirmation and request.input_ready,
        "fix_note": (request.fix_note or None) if advice.policy in {"fix_then_rerun", "escalate"} else None,
    }


def _payload(row):
    try:
        return ActionProposal.model_validate({
            key: row[key] for key in ("dag_id", "run_id", "task_id", "map_index", "action", "expected_state")
        })
    except ValidationError:
        raise HTTPException(422, "The proposal payload is invalid.") from None


def _proposal(row):
    return Proposal(
        proposal_id=row["id"], incident_id=row["incident_id"],
        payload=_payload(row), status=row["status"],
    )


def _find(cursor, session, incident, proposal_id, *, lock=False):
    query = "SELECT * FROM action_proposals WHERE session_id = %s AND incident_id = %s AND id = %s"
    row = cursor.execute(query + (" FOR UPDATE" if lock else ""), (session, incident, proposal_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Proposal not found.")
    row["incident"] = owned_incident(cursor, session, incident)
    row["advice"] = incident_advice(row["incident"], row["task_id"])
    return row


def _events(cursor, row):
    return cursor.execute(
        """
        SELECT id, event_type, details, created_at FROM action_events
        WHERE session_id = %s AND incident_id = %s AND proposal_id = %s
        ORDER BY created_at, id
        """,
        (row["session_id"], row["incident_id"], row["id"]),
    ).fetchall()


def _record(cursor, row, event, details, key=None):
    cursor.execute(
        """
        INSERT INTO action_events
            (session_id, incident_id, dag_id, run_id, proposal_id, event_type, idempotency_key, details, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, clock_timestamp())
        """,
        (row["session_id"], row["incident_id"], row["dag_id"], row["run_id"], row["id"], event, key, Jsonb(details)),
    )


def _set_status(cursor, row, status):
    cursor.execute("UPDATE action_proposals SET status = %s WHERE id = %s", (status, row["id"]))
    row["status"] = status


def _view(row, events):
    outcome = {"stale": "failed", "approved": "unknown"}.get(row["status"], row["status"])
    if events:
        last = events[-1]
        outcome = "simulated" if last["details"].get("simulated") is True else last["event_type"]
    return PolicyRecord(
        proposal=_proposal(row), outcome=outcome, recovery=row.get("advice"),
        audit=[ActionEvent(event_type=e["event_type"], details=e["details"], created_at=e["created_at"]) for e in events],
    )


@router.get("", response_model=list[Proposal])
def pending_proposals(incident_id: UUID, session: Session):
    with connect() as database, database.cursor(row_factory=dict_row) as cursor:
        owned_incident(cursor, session, incident_id)
        rows = cursor.execute(
            """
            SELECT * FROM action_proposals WHERE session_id = %s AND incident_id = %s AND status = 'pending'
            ORDER BY created_at, id
            """,
            (session, incident_id),
        ).fetchall()
    return [_proposal(row) for row in rows]


@router.get("/{proposal_id}", response_model=PolicyRecord)
def proposal_record(incident_id: UUID, proposal_id: UUID, session: Session):
    with connect() as database, database.cursor(row_factory=dict_row) as cursor:
        row = _find(cursor, session, incident_id, proposal_id)
        return _view(row, _events(cursor, row))


@router.post("/{proposal_id}/reject", response_model=PolicyRecord)
def reject(incident_id: UUID, proposal_id: UUID, session: Session, _decision: RecoveryDecision | None = None):
    with connect() as database, database.cursor(row_factory=dict_row) as cursor:
        row = _find(cursor, session, incident_id, proposal_id, lock=True)
        if row["status"] != "pending":
            raise HTTPException(409, "The proposal already has a decision.")
        _set_status(cursor, row, "rejected")
        _record(cursor, row, "rejected", {"code": "human_rejected", "policy": row["advice"].policy})
        return _view(row, _events(cursor, row))


def _claim(session, incident, proposal_id, mode, request):
    with connect() as database, database.cursor(row_factory=dict_row) as cursor:
        row = _find(cursor, session, incident, proposal_id, lock=True)
        if row["status"] != "pending":
            raise HTTPException(409, "The proposal already has a decision.")
        payload = _payload(row)
        scope = row["incident"]["diagnosis"]
        if not isinstance(scope, dict) or scope.get("adapter_mode") != mode:
            raise HTTPException(409, "This proposal belongs to a different or unknown recovery mode.")
        if scope.get("selected_task_id") != payload.task_id:
            raise HTTPException(422, "The proposal task differs from the incident task.")
        try:
            ReplayAdapter().case_for(payload)
        except AdapterError:
            raise HTTPException(422, "The proposal is outside the approved sandbox.") from None
        enforce_policy(row["advice"], request, incident, proposal_id)
        prefix = "airflow" if mode == "airflow" else f"replay:{session}"
        target = f"{prefix}:{payload.dag_id}:{payload.run_id}:{payload.task_id}:-1"
        key = f"{target}:{payload.expected_state.try_number}"
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (target,))
        prior = cursor.execute(
            """
            SELECT c.idempotency_key, (
                SELECT e.event_type FROM action_events e
                WHERE e.proposal_id = c.proposal_id ORDER BY e.created_at DESC, e.id DESC LIMIT 1
            ) AS latest
            FROM action_events c WHERE c.event_type = 'claimed' AND c.details->>'target' = %s
            """,
            (target,),
        ).fetchall()
        if any(item["idempotency_key"] == key or item["latest"] in ACTIVE for item in prior):
            raise HTTPException(409, "This task attempt was already claimed or a previous outcome remains open.")
        _set_status(cursor, row, "approved")
        _record(cursor, row, "approved", {
            "code": "human_approved", "mode": mode, "policy": row["advice"].policy,
            **confirmation(row["advice"], request),
        })
        _record(cursor, row, "claimed", {
            "code": "execution_claimed", "mode": mode, "target": target,
            "expected_try_number": payload.expected_state.try_number,
        }, key)
        return payload, _events(cursor, row)[-1]["id"]


def _finish(session, incident, proposal, expected_event, event, details, *, stale=False):
    with connect() as database, database.cursor(row_factory=dict_row) as cursor:
        row = _find(cursor, session, incident, proposal, lock=True)
        history = _events(cursor, row)
        if history and history[-1]["id"] == expected_event:
            if stale:
                _set_status(cursor, row, "stale")
            _record(cursor, row, event, details)
            history = _events(cursor, row)
        return _view(row, history)


@asynccontextmanager
async def recovery_connection(mode):
    if mode == "replay":
        yield ReplayRecovery()
        return
    executor = AirflowRecovery()
    try:
        yield executor
    finally:
        await executor.close()


@router.post("/{proposal_id}/approve", response_model=PolicyRecord)
async def approve(incident_id: UUID, proposal_id: UUID, session: Session, decision: ApprovalRequest | None = None):
    mode = adapter_mode()
    payload, claim = await asyncio.to_thread(_claim, session, incident_id, proposal_id, mode, decision or ApprovalRequest())
    details = {"mode": mode}
    stale = False
    try:
        async with asyncio.timeout(25), recovery_connection(mode) as executor:
            simulated = await executor.submit(payload)
        event = "succeeded" if simulated else "submitted"
        details.update(
            code="simulated_retry" if simulated else "airflow_accepted_clear",
            simulated=simulated,
        )
    except StaleRecovery:
        event, stale = "failed", True
        details["code"] = "stale_or_disallowed"
    except (UnknownRecovery, TimeoutError):
        event = "unknown"
        details["code"] = "submission_unconfirmed"
    except RejectedRecovery:
        event = "failed"
        details["code"] = "airflow_rejected_clear"
    except AdapterError:
        event = "failed"
        details["code"] = "preflight_unavailable"
    result = await asyncio.to_thread(_finish, session, incident_id, proposal_id, claim, event, details, stale=stale)
    if stale:
        # The incident retains its audit record even when approval was stale.
        raise HTTPException(409, "The proposed task attempt is stale or outside the disposable scope.")
    return result


def _observation_target(session, incident, proposal_id):
    with connect() as database, database.cursor(row_factory=dict_row) as cursor:
        row = _find(cursor, session, incident, proposal_id)
        history = _events(cursor, row)
    last = history[-1] if history else None
    return row, history, last


@router.post("/{proposal_id}/reconcile", response_model=PolicyRecord)
async def reconcile(incident_id: UUID, proposal_id: UUID, session: Session):
    row, history, last = await asyncio.to_thread(_observation_target, session, incident_id, proposal_id)
    current = _view(row, history)
    if row["status"] != "approved" or not last or last["details"].get("mode") != "airflow" or current.outcome not in ACTIVE:
        return current
    if adapter_mode() != "airflow":
        raise HTTPException(409, "Live reconciliation requires the local Airflow adapter.")
    if current.outcome == "claimed" and (datetime.now(timezone.utc) - last["created_at"]).total_seconds() < 30:
        return current

    payload = current.proposal.payload
    try:
        async with asyncio.timeout(20), recovery_connection("airflow") as executor:
            state, attempt = await executor.observe(payload)
    except (AdapterError, TimeoutError):
        state, attempt = None, None
    if attempt is not None and attempt > payload.expected_state.try_number and state in {"success", "failed", "skipped", "upstream_failed"}:
        event = "succeeded" if state == "success" else "failed"
        details = {"mode": "airflow", "code": "retry_observed", "task_state": state, "try_number": attempt}
    elif current.outcome == "claimed":
        event = "unknown"
        details = {"mode": "airflow", "code": "submission_unconfirmed"}
    else:
        return current
    return await asyncio.to_thread(_finish, session, incident_id, proposal_id, last["id"], event, details)
