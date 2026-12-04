"""Session-scoped incident routes and PostgreSQL persistence."""

import asyncio
import hashlib
import os
import re
import secrets
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.agent import Agent, AgentFailure, Limits, validate_proposal
from app.db import connect
from app.mcp_client import call_tool, connect_tools
from app.model_client import ModelFailure, open_model
from app.schemas import Diagnosis, Incident, Step
from app.tool_contracts import Contract, FailedRuns, TaskRequest

router = APIRouter()
SESSION_COOKIE = "pipeline_rescue_session"


# Recovery policy. The model only diagnoses. This table decides which recovery is allowed.
# Each cause maps to (policy class, one-line reason, checklist).
CLASSES = {
    "retry": (
        "Safe to retry",
        "This looks like a temporary fault. A clean retry of the failed task is the right fix.",
    ),
    "fix_then_rerun": (
        "Fix first, then rerun",
        "A plain retry would fail the same way. Apply the fix, confirm it, then rerun the task.",
    ),
    "escalate": (
        "Escalate to the owner",
        "The problem is upstream of this pipeline. Send it to the source or data owner. Rerun only after they confirm the input or dependency is fixed.",
    ),
    "do_not_rerun": (
        "Do not rerun",
        "A rerun would load the data again and make things worse. Clean up first.",
    ),
}
POLICY = {
    "api_throttling": ("retry", "The API rate-limited the call, and the limit resets on its own.", (
        "Wait for the rate-limit window to pass.", "Retry the failed task.",
        "If it is throttled again, lower concurrency or add backoff.")),
    "api_timeout": ("retry", "The remote API timed out, which is usually temporary.", (
        "Check the API status page.", "Retry the failed task.",
        "If it times out again, raise the timeout or add retries with backoff.")),
    "db_deadlock": ("retry", "The database rolled back one transaction to break a deadlock, so a retry starts clean.", (
        "Confirm no partial rows were written.", "Retry the failed task.",
        "If deadlocks repeat, look for loads that overlap on the same tables.")),
    "dns_failure": ("retry", "The host name did not resolve, which is normally a short network blip.", (
        "Check that the host name resolves now.", "Retry the failed task.",
        "If it keeps failing, ask the network team.")),
    "hung_task": ("retry", "The task stopped making progress and was killed. It can start again from the top.", (
        "Check that the worker is healthy.", "Confirm the killed attempt left no partial output.",
        "Retry the failed task.", "If it hangs again, look for a stuck connection or lock.")),
    "schema_drift": ("fix_then_rerun", "The source columns no longer match what the task expects, so a retry fails the same way.", (
        "Confirm with the source owner whether the column change is intended.",
        "Compare the source columns with the expected columns.",
        "Update the column mapping or the destination schema.",
        "Validate the change on a small sample.",
        "Check downstream tables and backfill needs for loads before the failure.",
        "Rerun the failed task.")),
    "bad_data_type": ("fix_then_rerun", "A value in the batch does not fit its column type, so the same batch fails again.", (
        "Find the rows or fields with the wrong type.",
        "Fix the data, or add a cast or a validation step.",
        "Test on a small sample.", "Rerun the failed task.")),
    "invalid_partition": ("fix_then_rerun", "The task points at a partition that is missing or wrong, so a retry hits the same error.", (
        "Check the partition key and date in the task config.",
        "Create or correct the partition.", "Rerun the failed task.")),
    "disk_full": ("fix_then_rerun", "The disk ran out of space, so a retry fails until space is freed.", (
        "Free up or expand the disk.", "Remove leftover temp files from the failed attempt.",
        "Rerun the failed task.")),
    "oom": ("fix_then_rerun", "The task ran out of memory, so a retry with the same limits fails again.", (
        "Check peak memory use in the log.",
        "Raise the memory limit or process the data in smaller chunks.", "Rerun the failed task.")),
    "permission_denied": ("fix_then_rerun", "The account is not allowed to do this, and a retry cannot change that.", (
        "Find which account and resource were denied.",
        "Get the missing permission granted through your normal access process.", "Rerun the failed task.")),
    "expired_credentials": ("fix_then_rerun", "The credentials are no longer valid, so a retry is rejected the same way.", (
        "Renew or rotate the credential in the secrets store.",
        "Test a connection with the new credential.", "Rerun the failed task.")),
    "missing_file": ("escalate", "The expected source file is not there, and only its owner can supply it.", (
        "Confirm the file path and date are correct.", "Ask the source owner to deliver the file.",
        "Rerun once the file is in place.")),
    "late_file": ("escalate", "The source file has not arrived, so a retry now fails or reads old data.", (
        "Check the expected delivery time.", "Ask the source owner for an ETA.",
        "Rerun after the file lands.")),
    "empty_extract": ("escalate", "The source sent a file with no records, which points to a problem upstream.", (
        "Compare the row count with the last good run.",
        "Ask the source owner whether an empty extract is expected.",
        "Rerun after they confirm or resend.")),
    "upstream_partial_delivery": ("escalate", "The source only delivered part of the data, and loading it would leave gaps.", (
        "Compare the delivered record count with the expected count.",
        "Ask the source owner to finish or resend the delivery.", "Rerun after the full delivery is confirmed.")),
    "corrupt_file": ("escalate", "The source file is damaged, and only a fresh copy from the owner fixes it.", (
        "Check the file size and header against a good run.", "Ask the source owner to resend the file.",
        "Rerun once a clean copy is in place.")),
    "checksum_mismatch": ("escalate", "The file does not match the checksum the source published, so it cannot be trusted.", (
        "Compare the file checksum with the published value.",
        "Ask the source owner to republish or resend the file.", "Rerun once the checksum matches.")),
    "dependency_failure": ("escalate", "A task or DAG this one depends on failed, so the fix belongs to that owner.", (
        "Find the upstream failure.", "Ask the upstream owner to fix it and rerun it.",
        "Rerun this task after the upstream run succeeds.")),
    "duplicate_load": ("do_not_rerun", "The data was already loaded, so a rerun would insert it a second time.", (
        "Count the rows that were loaded twice.",
        "Remove the duplicates, or restore the table to before the load.",
        "Check that a dedupe key stops a second load.", "Only then decide whether a rerun is needed.")),
}
NO_CAUSE = ("escalate", "No root cause could be established, so this needs investigation by a person.", (
    "Read the task log and the run history.", "Check the source file.",
    "Hand it to the pipeline owner with what you found."))
TOOL_WORDS = {
    "get_task_logs": "task log", "get_run_history": "run history",
    "check_source_file": "source file", "get_dag_structure": "DAG structure",
}


class RecoveryAdvice(Contract):
    policy: str
    label: str
    root_cause: str | None
    reason: str
    next_step: str
    checklist: list[str]
    retry_allowed: bool
    needs_fix_confirmation: bool
    needs_input_confirmation: bool
    escalation_note: str | None


def escalation_note(root_cause, reason, dag_id, task_id, run_id, explanation, tools):
    cause = root_cause.replace("_", " ") if root_cause else "unknown, needs investigation"
    seen = ", ".join(dict.fromkeys(TOOL_WORDS.get(tool, tool) for tool in tools if tool)) or "none recorded"
    summary = " ".join((explanation or "No summary was recorded.").split())
    if len(summary) > 500:
        summary = summary[:497].rstrip() + "..."
    return "\n".join((
        f"Subject: Pipeline failure needs your help: {dag_id} / {task_id}", "",
        "Hi,", "",
        f"Run {run_id} of {dag_id} failed at task {task_id}.",
        f"Likely cause: {cause}. {reason}",
        f"What we saw: {summary}",
        f"Checked: {seen}.", "",
        "I have not rerun the task. Can you look into this and tell me when it is safe to rerun?", "",
        "Thanks",
    ))


def recovery_advice(root_cause, *, dag_id, run_id, task_id, explanation=None, evidence_tools=()):
    """Build the recovery advice for one diagnosis. Unknown or missing causes escalate."""
    cause = root_cause if root_cause in POLICY else None
    policy, reason, checklist = POLICY.get(cause, NO_CAUSE)
    label, next_step = CLASSES[policy]
    if cause is None:
        label = "Needs investigation"
    note = escalation_note(
        cause, reason, dag_id, task_id, run_id, explanation, evidence_tools,
    ) if policy == "escalate" else None
    return RecoveryAdvice(
        policy=policy, label=label, root_cause=cause, reason=reason, next_step=next_step,
        checklist=list(checklist), retry_allowed=policy != "do_not_rerun" and cause is not None,
        needs_fix_confirmation=policy == "fix_then_rerun",
        needs_input_confirmation=policy == "escalate" and cause is not None, escalation_note=note,
    )


def incident_advice(row, task_id=None):
    """Advice for a stored incident row. A row with no stored diagnosis escalates."""
    payload = row["diagnosis"] if isinstance(row["diagnosis"], dict) else {}
    result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
    evidence = result.get("evidence") if isinstance(result.get("evidence"), list) else []
    return recovery_advice(
        result.get("root_cause"), dag_id=row["dag_id"], run_id=row["run_id"],
        task_id=task_id or payload.get("selected_task_id") or "unknown",
        explanation=result.get("explanation"),
        evidence_tools=[item.get("tool_name") for item in evidence if isinstance(item, dict)],
    )


class IncidentView(Incident):
    recovery: RecoveryAdvice | None = None


@router.post("/sessions", status_code=204)
def create_session(request: Request, response: Response):
    response.set_cookie(
        SESSION_COOKIE, secrets.token_urlsafe(32), httponly=True, samesite="strict",
        secure=request.url.scheme == "https",
    )


def require_session(token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> UUID:
    if not token or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise HTTPException(401, "Start a Pipeline Rescue session first.")
    return UUID(bytes=hashlib.sha256(token.encode()).digest()[:16])


def adapter_mode():
    mode = os.environ.get("PIPELINE_RESCUE_ADAPTER", "replay")
    if mode not in {"airflow", "replay"}:
        raise HTTPException(503, "The diagnostics adapter is not configured.")
    return mode


def investigation_limits():
    try:
        maximum = int(os.environ.get("PIPELINE_RESCUE_MAX_MODEL_CALLS", "6"))
        if not 1 <= maximum <= 6:
            raise ValueError
    except ValueError:
        raise HTTPException(503, "Set PIPELINE_RESCUE_MAX_MODEL_CALLS between 1 and 6.") from None
    return Limits(model_calls=maximum)


async def configured_model():
    try:
        async with open_model() as model:
            yield model
    except ModelFailure as exc:
        raise HTTPException(503, {"code": exc.code}) from None


def persist_incident(session_id, selection, trace, diagnosis, proposal=None, failure=None, *, mode=None):
    if proposal is not None:
        proposal = validate_proposal(proposal, selection)
        if diagnosis is None or diagnosis.root_cause is None or failure:
            raise AgentFailure("invalid_proposal")
    incident_id = uuid4()
    proposal_id = None
    scope = (session_id, incident_id, selection.dag_id, selection.run_id)
    payload = {
        "result": diagnosis.model_dump(mode="json") if diagnosis else None, "error": failure,
        "adapter_mode": mode, "selected_task_id": selection.task_id,
    }
    with connect() as connection:
        connection.execute(
            "INSERT INTO incidents (session_id, id, dag_id, run_id, diagnosis) VALUES (%s, %s, %s, %s, %s)",
            (*scope, Jsonb(payload)),
        )
        if proposal is not None:
            proposal_id, = connection.execute(
                """
                INSERT INTO action_proposals
                    (session_id, incident_id, dag_id, run_id, task_id, map_index, action, expected_state)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
                """,
                (*scope, proposal.task_id, proposal.map_index, proposal.action,
                 Jsonb(proposal.expected_state.model_dump())),
            ).fetchone()
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO agent_steps
                    (session_id, incident_id, dag_id, run_id, step_number, kind, tool_name,
                     sanitized_inputs, elapsed_ms, status, origin, provider, model, input_tokens, output_tokens,
                     estimated_cost_usd)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (*scope, number, step.kind, step.tool, Jsonb(step.inputs), step.elapsed_ms, step.status,
                     step.origin, step.provider, step.model, step.usage.input_tokens if step.usage else None,
                     step.usage.output_tokens if step.usage else None,
                     step.usage.estimated_cost_usd if step.usage else None)
                    for number, step in enumerate(trace, 1)
                ],
            )
    return IncidentView(
        incident_id=incident_id, dag_id=selection.dag_id, run_id=selection.run_id,
        diagnosis=diagnosis, proposal_id=proposal_id, error=failure,
        recovery=recovery_advice(
            diagnosis.root_cause, dag_id=selection.dag_id, run_id=selection.run_id, task_id=selection.task_id,
            explanation=diagnosis.explanation, evidence_tools=[item.tool_name for item in diagnosis.evidence],
        ) if diagnosis else None,
    )


@router.get("/failed-runs", response_model=FailedRuns)
async def failed_runs(session_id: Annotated[UUID, Depends(require_session)]):
    mode = adapter_mode()
    try:
        async with asyncio.timeout(20):
            async with connect_tools(mode) as client:
                return await call_tool(client, "get_failed_runs", {})
    except TimeoutError:
        raise HTTPException(504, {"code": "tool_timeout"}) from None
    except Exception:
        raise HTTPException(502, {"code": "tool_unavailable"}) from None


@router.post("/incidents", status_code=201, response_model=IncidentView)
async def diagnose(
    selection: TaskRequest,
    session_id: Annotated[UUID, Depends(require_session)],
    model: Annotated[object, Depends(configured_model)],
    limits: Annotated[Limits, Depends(investigation_limits)],
):
    mode = adapter_mode()
    agent = None
    diagnosis = proposal = failure = None
    try:
        async with asyncio.timeout(limits.total_seconds):
            async with connect_tools(mode) as client:
                agent = Agent(selection, client, model, limits)
                try:
                    diagnosis, proposal = await agent.run()
                except AgentFailure as exc:
                    failure = exc.code
    except TimeoutError:
        failure = "investigation_timeout"
    except Exception:
        failure = "tool_unavailable"

    if failure == "selection_not_found":
        raise HTTPException(404, {"code": failure})
    status = 504 if failure and failure.endswith("timeout") else 502
    if agent is None or not agent.authorized:
        raise HTTPException(status, {"code": failure or "tool_unavailable"})
    if failure:
        diagnosis = proposal = None
    incident = await asyncio.to_thread(
        persist_incident, session_id, selection, agent.trace, diagnosis, proposal, failure, mode=mode,
    )
    if failure:
        raise HTTPException(status, {"code": failure, "incident_id": str(incident.incident_id)})
    return incident


def owned_incident(cursor, session_id, incident_id):
    row = cursor.execute(
        """
        SELECT i.dag_id, i.run_id, i.diagnosis,
               (SELECT p.id FROM action_proposals AS p
                WHERE p.incident_id = i.id AND p.session_id = i.session_id
                ORDER BY p.created_at, p.id LIMIT 1) AS proposal_id
        FROM incidents AS i WHERE i.id = %s AND i.session_id = %s
        """,
        (incident_id, session_id),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Incident not found.")
    return row


@router.get("/incidents/{incident_id}", response_model=IncidentView)
def incident(incident_id: UUID, session_id: Annotated[UUID, Depends(require_session)]):
    with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
        row = owned_incident(cursor, session_id, incident_id)
    payload = row["diagnosis"] or {}
    return IncidentView(
        incident_id=incident_id, dag_id=row["dag_id"], run_id=row["run_id"],
        diagnosis=Diagnosis.model_validate(payload["result"]) if payload.get("result") else None,
        proposal_id=row["proposal_id"], error=payload.get("error"),
        recovery=incident_advice(row) if payload.get("result") else None,
    )


@router.get("/incidents/{incident_id}/steps", response_model=list[Step])
def steps(incident_id: UUID, session_id: Annotated[UUID, Depends(require_session)]):
    with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
        owned_incident(cursor, session_id, incident_id)
        rows = cursor.execute(
            """
            SELECT step_number, kind, tool_name, sanitized_inputs, elapsed_ms, status,
                   origin, provider, model, input_tokens, output_tokens, estimated_cost_usd, created_at
            FROM agent_steps WHERE incident_id = %s AND session_id = %s ORDER BY step_number
            """,
            (incident_id, session_id),
        ).fetchall()
    return [Step.model_validate(row) for row in rows]
