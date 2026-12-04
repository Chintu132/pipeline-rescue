import asyncio
import os
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from psycopg.types.json import Jsonb

import app.actions as actions
from adapters.airflow import AirflowRecovery
from adapters.replay import AdapterError, RejectedRecovery, StaleRecovery, UnknownRecovery
from app.db import connect, initialize_schema
from app.incidents import SESSION_COOKIE, require_session
from app.main import app
from app.tool_contracts import ActionProposal
from test_agent import ScriptedModel, finding, function, refs, selection
from test_incidents import override_model


@pytest.fixture
def action_db(empty_database):
    initialize_schema()


def client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://pipeline-rescue.test")


async def seed(api, *, chosen=None, changes=None, scope=None, cause="api_throttling"):
    chosen = chosen or selection()
    if not api.cookies.get(SESSION_COOKIE):
        assert (await api.post("/sessions")).status_code == 204
    session = require_session(api.cookies.get(SESSION_COOKIE))
    incident, proposal = uuid4(), uuid4()
    payload = {
        **chosen.model_dump(), "map_index": -1, "action": "clear_retry",
        "expected_state": {"state": "failed", "try_number": 1},
        **(changes or {}),
    }
    with connect() as database:
        database.execute(
            "INSERT INTO incidents (id, session_id, dag_id, run_id, diagnosis) VALUES (%s,%s,%s,%s,%s)",
            (incident, session, payload["dag_id"], payload["run_id"], Jsonb({
                "adapter_mode": os.environ.get("PIPELINE_RESCUE_ADAPTER", "replay"),
                "selected_task_id": chosen.task_id,
                "result": {"root_cause": cause},
                **(scope or {}),
            })),
        )
        database.execute(
            """
            INSERT INTO action_proposals
              (id, incident_id, session_id, dag_id, run_id, task_id, map_index, action, expected_state)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (proposal, incident, session, payload["dag_id"], payload["run_id"], payload["task_id"],
             payload["map_index"], payload["action"], Jsonb(payload["expected_state"])),
        )
    return f"/incidents/{incident}/proposals", f"/incidents/{incident}/proposals/{proposal}"


class FakeExecutor:
    def __init__(self, failure=None, observed=("failed", 2)):
        self.failure, self.observed = failure, observed
        self.submissions = []
        self.reads = []

    async def submit(self, payload):
        self.submissions.append(payload)
        await asyncio.sleep(0.02)
        if self.failure:
            raise self.failure
        return False

    async def observe(self, payload):
        self.reads.append(payload)
        return self.observed


@pytest.mark.parametrize(("scope", "status"), [
    ({"adapter_mode": "replay"}, 409),
    ({"adapter_mode": None}, 409),
    ({"selected_task_id": "another_task"}, 422),
])
def test_approval_cannot_change_mode_or_incident_task(action_db, monkeypatch, scope, status):
    executor = FakeExecutor()
    fake_live(monkeypatch, executor)

    async def verify():
        async with client() as api:
            _, path = await seed(api, scope=scope)
            assert (await api.post(path + "/approve")).status_code == status
            assert (await api.get(path)).json()["audit"] == []

    asyncio.run(verify())
    assert executor.submissions == []


def test_diagnosis_creates_a_pending_proposal_that_requires_a_human_decision(action_db, monkeypatch):
    args = selection().model_dump()
    override_model(monkeypatch, ScriptedModel(
        function("get_task_logs", args),
        function("propose_action", {**args, "action": "clear_retry"}, "call_2"),
        lambda messages: finding(refs(messages), root="api_throttling", recovery=True),
    ))

    async def verify():
        async with client() as api:
            assert (await api.post("/sessions")).status_code == 204
            response = await api.post("/incidents", json=args)
            assert response.status_code == 201
            incident = response.json()
            prefix = f"/incidents/{incident['incident_id']}/proposals"
            path = f"{prefix}/{incident['proposal_id']}"
            pending = (await api.get(prefix)).json()
            assert [proposal["proposal_id"] for proposal in pending] == [incident["proposal_id"]]
            assert (await api.post(path + "/reconcile")).json()["audit"] == []
            result = await api.post(path + "/approve")
            assert result.status_code == 200
            assert result.json()["outcome"] == "simulated"

    asyncio.run(verify())


def fake_live(monkeypatch, executor):
    monkeypatch.setenv("PIPELINE_RESCUE_ADAPTER", "airflow")

    @asynccontextmanager
    async def open_executor(mode):
        assert mode == "airflow"
        yield executor

    monkeypatch.setattr(actions, "recovery_connection", open_executor)


def test_pending_list_reject_and_session_isolation(action_db, monkeypatch):
    executor = FakeExecutor()
    fake_live(monkeypatch, executor)

    async def verify():
        async with client() as owner, client() as other:
            listing, path = await seed(owner)
            assert (await other.get(listing)).status_code == 401
            await other.post("/sessions")
            for suffix in ("/approve", "/reject", "/reconcile"):
                assert (await other.post(path + suffix)).status_code == 404
            assert (await other.get(listing)).status_code == 404
            assert len((await owner.get(listing)).json()) == 1
            assert (await owner.post(path + "/reconcile")).json()["outcome"] == "pending"
            assert (await owner.post(path + "/approve", json={"action": "backfill"})).status_code == 422
            rejected = (await owner.post(path + "/reject")).json()
            assert rejected["outcome"] == "rejected"
            assert [e["event_type"] for e in rejected["audit"]] == ["rejected"]
            assert (await owner.get(listing)).json() == []
            assert (await owner.post(path + "/approve")).status_code == 409
        assert not executor.submissions and not executor.reads

    asyncio.run(verify())


def test_concurrent_claims_submit_once_and_live_failure_is_audited(action_db, monkeypatch):
    executor = FakeExecutor()
    fake_live(monkeypatch, executor)

    async def verify():
        async with client() as first, client() as second:
            _, path = await seed(first)
            _, competing = await seed(second)
            same, duplicate, cross = await asyncio.gather(
                first.post(path + "/approve"), first.post(path + "/approve"), second.post(competing + "/approve"),
            )
            assert sorted(response.status_code for response in (same, duplicate, cross)) == [200, 409, 409]
            api, winning, accepted = (second, competing, cross) if cross.status_code == 200 else (
                first, path, same if same.status_code == 200 else duplicate,
            )
            assert accepted.json()["outcome"] == "submitted"
            assert [e["event_type"] for e in accepted.json()["audit"]] == ["approved", "claimed", "submitted"]
            failed = (await api.post(winning + "/reconcile")).json()
            assert failed["outcome"] == "failed"
            assert failed["audit"][-1]["details"]["task_state"] == "failed"
            assert failed["audit"][-1]["details"]["try_number"] == 2
            assert (await api.post(winning + "/reconcile")).json() == failed
            assert len(executor.submissions) == len(executor.reads) == 1
        with connect() as database:
            assert database.execute(
                "SELECT count(*) FROM action_events WHERE event_type='claimed' AND idempotency_key IS NOT NULL"
            ).fetchone() == (1,)

    asyncio.run(verify())


@pytest.mark.parametrize("changes", [
    {"dag_id": "rescue_case_99"}, {"run_id": "pr02_trial_000000000000"},
    {"task_id": "outside_task"}, {"map_index": 0}, {"expected_state": {"state": "success", "try_number": 1}},
])
def test_out_of_scope_or_unsupported_proposal_never_executes(action_db, monkeypatch, changes):
    executor = FakeExecutor()
    fake_live(monkeypatch, executor)

    async def verify():
        async with client() as api:
            _, path = await seed(api, changes=changes)
            result = await api.post(path + "/approve")
            assert result.status_code == 422
        assert not executor.submissions

    asyncio.run(verify())


@pytest.mark.parametrize(("manual_failure", "status", "outcome", "code"), [
    (StaleRecovery("stale"), 409, "failed", "stale_or_disallowed"),
    (AdapterError("connection failed"), 200, "failed", "preflight_unavailable"),
    (RejectedRecovery("rejected"), 200, "failed", "airflow_rejected_clear"),
    (UnknownRecovery("timed out"), 200, "unknown", "submission_unconfirmed"),
])
def test_audit_distinguishes_stale_definite_failure_and_ambiguous_submission(
    action_db, monkeypatch, manual_failure, status, outcome, code,
):
    executor = FakeExecutor(manual_failure, observed=("failed", 1))
    fake_live(monkeypatch, executor)

    async def verify():
        async with client() as api:
            _, path = await seed(api)
            assert (await api.post(path + "/approve")).status_code == status
            found = (await api.get(path)).json()
            assert found["outcome"] == outcome and found["audit"][-1]["details"]["code"] == code
            assert (await api.post(path + "/approve")).status_code == 409
            if outcome == "unknown":
                assert (await api.post(path + "/reconcile")).json() == found
                _, next_proposal = await seed(api, changes={"expected_state": {"state": "failed", "try_number": 2}})
                assert (await api.post(next_proposal + "/approve")).status_code == 409
                executor.observed = ("success", 2)
                observed = (await api.post(path + "/reconcile")).json()
                assert observed["outcome"] == "succeeded"
                assert observed["audit"][-1]["details"]["task_state"] == "success"
        assert len(executor.submissions) == 1

    asyncio.run(verify())


def test_replay_simulates_without_constructing_airflow(action_db, monkeypatch):
    monkeypatch.setenv("PIPELINE_RESCUE_ADAPTER", "replay")

    def stop_if_live():
        pytest.fail("Replay constructed a live Airflow executor.")

    monkeypatch.setattr(actions, "AirflowRecovery", stop_if_live)

    async def verify():
        async with client() as api:
            _, path = await seed(api)
            result = (await api.post(path + "/approve")).json()
            assert result["outcome"] == "simulated" and result["audit"][-1]["details"]["simulated"] is True
            assert (await api.post(path + "/reconcile")).json() == result

    asyncio.run(verify())


@pytest.mark.parametrize("case", ["valid", "wrong_attempt", "wrong_state", "non_disposable", "timeout", "api_500", "api_403"])
def test_airflow_wire_request_is_single_scoped_and_never_retried(monkeypatch, case):
    monkeypatch.setenv("AIRFLOW_SANDBOX_PASSWORD", "test-only")
    chosen = selection()
    proposal = ActionProposal(**chosen.model_dump(), action="clear_retry", expected_state={"state": "failed", "try_number": 1})
    seen = []
    run = f"/api/v2/dags/{chosen.dag_id}/dagRuns/{chosen.run_id}"
    task = {
        "dag_id": chosen.dag_id, "dag_run_id": chosen.run_id, "task_id": chosen.task_id, "map_index": -1,
        "state": "running" if case == "wrong_state" else "failed", "try_number": 2 if case == "wrong_attempt" else 1,
    }

    def respond(request):
        import json

        path = request.url.path
        seen.append((request.method, path))
        assert request.url.host == "127.0.0.1"
        if path == "/auth/token":
            data = {"access_token": "test-token"}
        elif path == "/api/v2/version":
            data = {"version": "3.3.2"}
        elif path == run:
            data = {"state": "failed", "conf": {
                "sample": "trial", "purpose": "evaluation" if case == "non_disposable" else "pr05_recovery",
            }}
        elif path == f"{run}/taskInstances/{chosen.task_id}":
            data = task
        else:
            assert request.method == "POST" and path == f"/api/v2/dags/{chosen.dag_id}/clearTaskInstances"
            body = json.loads(request.content)
            assert body == {
                "dag_run_id": chosen.run_id, "task_ids": [[chosen.task_id, -1]], "dry_run": False,
                "only_failed": True, "only_running": False, "reset_dag_runs": True, "prevent_running_task": True,
                "include_upstream": False, "include_downstream": False, "include_past": False,
                "include_future": False, "run_on_latest_version": False,
            }
            if case == "timeout":
                raise httpx.ReadTimeout("The clear reply did not arrive.")
            if case in {"api_500", "api_403"}:
                return httpx.Response(int(case[-3:]))
            data = {"total_entries": 1, "task_instances": [task]}
        return httpx.Response(200, stream=httpx.ByteStream(json.dumps(data).encode()))

    async def verify():
        executor = AirflowRecovery()
        await executor._client.aclose()
        executor._client = httpx.AsyncClient(base_url="http://127.0.0.1:8080", transport=httpx.MockTransport(respond))
        try:
            if case == "valid":
                assert await executor.submit(proposal) is False
            else:
                expected = {"timeout": UnknownRecovery, "api_500": UnknownRecovery, "api_403": RejectedRecovery}
                with pytest.raises(expected.get(case, StaleRecovery)):
                    await executor.submit(proposal)
        finally:
            await executor.close()
        assert sum(path.endswith("/clearTaskInstances") for _, path in seen) == (
            0 if case in {"wrong_attempt", "wrong_state", "non_disposable"} else 1
        )

    asyncio.run(verify())
