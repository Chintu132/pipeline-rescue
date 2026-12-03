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
from app.tool_contracts import FailedRuns, TaskRequest

router = APIRouter()
SESSION_COOKIE = "pipeline_rescue_session"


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
    return Incident(
        incident_id=incident_id, dag_id=selection.dag_id, run_id=selection.run_id,
        diagnosis=diagnosis, proposal_id=proposal_id, error=failure,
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


@router.post("/incidents", status_code=201, response_model=Incident)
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


@router.get("/incidents/{incident_id}", response_model=Incident)
def incident(incident_id: UUID, session_id: Annotated[UUID, Depends(require_session)]):
    with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
        row = owned_incident(cursor, session_id, incident_id)
    payload = row["diagnosis"] or {}
    return Incident(
        incident_id=incident_id, dag_id=row["dag_id"], run_id=row["run_id"],
        diagnosis=Diagnosis.model_validate(payload["result"]) if payload.get("result") else None,
        proposal_id=row["proposal_id"], error=payload.get("error"),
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
