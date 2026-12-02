import asyncio
from uuid import uuid4

import httpx
import pytest

from app.agent import AgentFailure
from app.db import connect, initialize_schema
from app.incidents import configured_model, persist_incident
from app.main import app
from app.model_client import ModelFailure
from app.schemas import Diagnosis
from test_agent import ScriptedModel, finding, function, refs, selection


@pytest.fixture
def initialized_db(empty_database):
    initialize_schema()


def http():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://pipeline-rescue.test")


def override_model(monkeypatch, model):
    async def provided():
        yield model

    monkeypatch.setitem(app.dependency_overrides, configured_model, provided)
    monkeypatch.setenv("PIPELINE_RESCUE_ADAPTER", "replay")


def test_routes_persist_pending_proposal_and_trace_with_session_isolation(initialized_db, monkeypatch):
    chosen = selection()
    args = chosen.model_dump()
    model = ScriptedModel(
        function("get_task_logs", args),
        function("propose_action", {**args, "action": "clear_retry"}, "call_2"),
        lambda messages: finding(refs(messages), recovery=True),
    )
    override_model(monkeypatch, model)

    async def verify():
        async with http() as client, http() as outsider:
            assert (await client.get("/failed-runs")).status_code == 401
            session = await client.post("/sessions")
            assert session.status_code == 204
            assert "httponly" in session.headers["set-cookie"].lower()
            run_list = await client.get("/failed-runs")
            assert len(run_list.json()["runs"]) == 20
            result = await client.post("/incidents", json=args)
            assert result.status_code == 201, result.text
            created = result.json()
            assert created["diagnosis"]["root_cause"] == "schema_drift"
            assert created["diagnosis"]["evidence"][0]["tool_name"] == "get_task_logs"
            assert created["proposal_id"] is not None
            path = f"/incidents/{created['incident_id']}"
            assert (await client.get(path)).json() == created
            trace = (await client.get(path + "/steps")).json()
            assert [row["step_number"] for row in trace] == list(range(1, 8))
            for row in trace:
                assert row["status"] == "succeeded" and row["elapsed_ms"] >= 0
                if row["kind"] == "tool":
                    assert row["input_tokens"] is None and row["estimated_cost_usd"] is None
            assert trace[-1]["provider"] == "mock"
            assert trace[-1]["input_tokens"] == 100 and trace[-1]["output_tokens"] == 20
            assert trace[-1]["estimated_cost_usd"] == "0.00002000"
            assert (await outsider.post("/sessions")).status_code == 204
            assert (await outsider.get(path)).status_code == 404
            assert (await outsider.get(path + "/steps")).status_code == 404

        with connect() as connection:
            proposal = connection.execute(
                "SELECT dag_id, run_id, task_id, action, status, expected_state FROM action_proposals"
            ).fetchone()
            assert proposal == (
                chosen.dag_id, chosen.run_id, chosen.task_id, "clear_retry", "pending",
                {"state": "failed", "try_number": 1},
            )
            assert connection.execute("SELECT count(*) FROM action_events").fetchone() == (0,)

    asyncio.run(verify())


def test_bad_selection_and_missing_credentials_are_explicit(initialized_db, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    args = selection().model_dump()

    async def verify():
        async with http() as client:
            await client.post("/sessions")
            missing = await client.post("/incidents", json=args)
            assert missing.status_code == 503 and missing.json()["detail"]["code"] == "model_not_configured"
            override_model(monkeypatch, ScriptedModel())
            wrong_run = {**args, "run_id": selection(1).run_id}
            assert (await client.post("/incidents", json=wrong_run)).status_code == 404
            assert (await client.post("/incidents", json={**args, "task_id": "../unsafe"})).status_code == 422
            invalid = await client.post("/incidents", json={**args, "task_id": "sk-unintended-secret"})
            assert invalid.status_code == 422 and "sk-unintended-secret" not in invalid.text
        with connect() as connection:
            assert connection.execute("SELECT count(*) FROM incidents").fetchone() == (0,)

    asyncio.run(verify())


def test_provider_failure_persists_redacted_trace_without_proposal(initialized_db, monkeypatch):
    args = selection().model_dump()
    override_model(monkeypatch, ScriptedModel(ModelFailure("model_unavailable")))

    async def verify():
        async with http() as client:
            await client.post("/sessions")
            response = await client.post("/incidents", json=args)
            assert response.status_code == 502
            outcome = response.json()["detail"]
            assert outcome["code"] == "model_unavailable"
            path = f"/incidents/{outcome['incident_id']}"
            incident = (await client.get(path)).json()
            assert incident["diagnosis"] is None and incident["proposal_id"] is None
            trace = (await client.get(path + "/steps")).json()
            assert trace[-1]["status"] == "failed"
            assert trace[-1]["input_tokens"] is None and trace[-1]["estimated_cost_usd"] is None

    asyncio.run(verify())


def test_persistence_rejects_invalid_proposal_before_writing(initialized_db):
    chosen = selection()
    diagnosis = Diagnosis(
        root_cause="schema_drift", explanation="Synthetic test.", proposed_fix="Correct the source contract.",
        uncertainty=None, evidence=[],
    )
    proposal = {
        **selection(1).model_dump(), "action": "clear_retry", "map_index": -1,
        "expected_state": {"state": "failed", "try_number": 1},
    }
    with pytest.raises(AgentFailure, match="invalid_proposal"):
        persist_incident(uuid4(), chosen, [], diagnosis, proposal)
    with connect() as connection:
        assert connection.execute("SELECT count(*) FROM incidents").fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM action_proposals").fetchone() == (0,)
