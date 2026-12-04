import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

import app.demo_limits as budgets
from app.db import connect, initialize_schema
from app.main import app
from app.model_client import DEFAULT_MODEL, FunctionCall, ModelTurn, usage_for


@pytest.fixture
def demo_database(empty_database, monkeypatch):
    monkeypatch.setenv("PIPELINE_RESCUE_DATASET", "v2")
    monkeypatch.setenv("PIPELINE_RESCUE_ADAPTER", "replay")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    for variable in ("PIPELINE_RESCUE_DEMO_SESSION_USD", "PIPELINE_RESCUE_DEMO_DAILY_USD"):
        monkeypatch.setenv(variable, "")
    initialize_schema()
    budgets.initialize_demo_schema()


@pytest.fixture
def fake_provider(demo_database, monkeypatch):
    calls = []
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-no-network")
    monkeypatch.setenv("OPENAI_MODEL", DEFAULT_MODEL)
    monkeypatch.setenv("PIPELINE_RESCUE_DEMO_SESSION_RUNS", "2")
    monkeypatch.setenv("PIPELINE_RESCUE_DEMO_DAILY_CALLS", "18")
    monkeypatch.setenv("PIPELINE_RESCUE_DEMO_SESSION_USD", ".04")
    monkeypatch.setenv("PIPELINE_RESCUE_DEMO_DAILY_USD", ".06")

    class FakeModel:
        model = DEFAULT_MODEL
        provider = "openai"

        async def complete(self, messages, tools, max_output_tokens):
            calls.append(max_output_tokens)
            task = json.loads(messages[1]["content"].partition(": ")[2])
            history = [json.loads(message["content"]) for message in messages if message["role"] == "tool"]
            if len(history) == 1:
                return ModelTurn(self.model, calls=(FunctionCall("log", "get_task_logs", json.dumps(task)),))
            if len(history) == 2:
                return ModelTurn(self.model, calls=(
                    FunctionCall("proposal", "propose_action", json.dumps({**task, "action": "clear_retry"})),
                ))
            payload = {
                "root_cause": "schema_drift", "evidence_ids": [history[1]["evidence_id"]],
                "explanation": "The selected ingest log reports an incompatible field.",
                "proposed_fix": "Reconcile the source schema before retrying.",
                "uncertainty": None, "request_recovery": True,
            }
            return ModelTurn(self.model, content=json.dumps(payload), usage=usage_for(self.model, 250, 50))

    @asynccontextmanager
    async def mocked_open_model():
        yield FakeModel()

    monkeypatch.setattr(budgets, "open_model", mocked_open_model)
    return calls


def client():
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://pipeline-rescue.test")


async def select(browser):
    started = await browser.post("/sessions")
    assert started.status_code == 204
    first = (await browser.get("/failed-runs")).json()["runs"][0]
    return {key: first[key] for key in ("dag_id", "run_id")} | {"task_id": "ingest_batch"}


def test_recorded_mode_is_provenanced_and_cannot_create_recovery(demo_database):
    async def verify():
        async with client() as browser:
            assert (await browser.get("/demo/context")).status_code == 401
            selection = await select(browser)
            assert (await browser.get("/demo/context")).json()["allowance"]["reason"] == "model_not_configured"
            blocked = await browser.post("/incidents", json=selection)
            assert blocked.status_code == 503
            record = await browser.get("/demo/recorded", params=selection)
            assert record.status_code == 200
            data = record.json()
            assert data["mode"] == "recorded"
            assert data["provenance"]["label"] == "Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2"
            assert set(data) == {"mode", "provenance", "selection", "diagnosis", "steps", "proposal_only", "recovery"}
            assert (await browser.get("/demo/recorded", params={**selection, "task_id": "wrong"})).status_code == 404
            fabricated = "/incidents/" + str(uuid4()) + "/proposals/" + str(uuid4()) + "/approve"
            assert (await browser.post(fabricated)).status_code == 404
            for path in ("/assets/../recordings/v2.json", "/eval/holdout/labels.json", "/.env", "/review/CP2-final-review.md"):
                assert (await browser.get(path)).status_code == 404

    asyncio.run(verify())
    with connect() as database:
        for table in ("incidents", "action_proposals", "action_events", "demo_session_budget"):
            assert database.execute("SELECT count(*) FROM " + table).fetchone() == (0,)


def test_live_default_approval_rejection_and_caps_over_api(fake_provider):
    async def verify():
        async with client() as owner, client() as outsider:
            first = await select(owner)
            await select(outsider)
            assert (await owner.get("/demo/context")).json()["allowance"]["live_available"]
            actual = await owner.post("/incidents", json=first)
            assert actual.status_code == 201, actual.text
            incident = actual.json()
            assert incident["diagnosis"]["evidence"][0]["tool_name"] == "get_task_logs"
            base = "/incidents/" + incident["incident_id"]
            proposal = base + "/proposals/" + incident["proposal_id"]
            assert (await outsider.get(base)).status_code == 404
            assert (await outsider.post(proposal + "/approve")).status_code == 404
            assert (await owner.get(proposal)).json()["outcome"] == "pending"
            # The fake provider diagnoses schema drift, so a plain retry needs the fix confirmed first.
            assert incident["recovery"]["policy"] == "fix_then_rerun"
            refused = await owner.post(proposal + "/approve")
            assert refused.status_code == 409 and refused.json()["detail"]["code"] == "fix_confirmation_required"
            assert (await owner.get(proposal)).json()["outcome"] == "pending"
            approved = (await owner.post(proposal + "/approve", json={"fix_applied": True})).json()
            assert approved["outcome"] == "simulated"
            assert approved["audit"][0]["event_type"] == "approved"
            assert approved["audit"][0]["details"]["policy"] == "fix_then_rerun"
            assert approved["audit"][0]["details"]["fix_confirmed"] is True
            steps = (await owner.get(base + "/steps")).json()
            assert steps[-1]["input_tokens"] == 250
            second = (await owner.post("/incidents", json=first)).json()
            declined = await owner.post("/incidents/" + second["incident_id"] + "/proposals/"
                                        + second["proposal_id"] + "/reject")
            assert declined.json()["outcome"] == "rejected"
            capped = await owner.post("/incidents", json=first)
            assert capped.status_code == 429 and capped.json()["detail"]["code"] == "demo_session_cap"
            assert (await owner.get("/demo/recorded", params=first)).status_code == 200
            assert (await outsider.get("/demo/context")).json()["allowance"]["session"]["runs"] == 0

    asyncio.run(verify())
    assert len(fake_provider) == 6


@pytest.mark.parametrize("scope", ["session", "daily"])
def test_concurrent_budget_reservations_enforce_money_and_call_caps(demo_database, scope):
    settings = budgets.Budget(10, 60, 6_400 if scope == "session" else 1_000_000,
                             6_400 if scope == "daily" else 1_000_000)
    owner = uuid4()

    def try_run(_):
        try:
            budgets.reserve_run(owner if scope == "session" else uuid4(), settings, 2)
            return "reserved"
        except HTTPException as error:
            return error.detail["code"]

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(try_run, range(5)))
    assert results.count("reserved") == 1
    assert results.count("demo_" + scope + "_cap") == 4
    with connect() as database:
        assert database.execute("SELECT model_calls, reserved_usd_micros FROM demo_daily_budget").fetchone() == (2, 6400)
        assert database.execute("SELECT count(*) FROM demo_session_budget").fetchone() == (1,)


def test_daily_call_cap_rolls_over_in_utc_and_denies_before_model_open(fake_provider, monkeypatch):
    monkeypatch.setenv("PIPELINE_RESCUE_DEMO_DAILY_CALLS", "6")
    with connect() as connection:
        connection.execute(
            f"INSERT INTO demo_daily_budget (budget_day, model_calls) VALUES ({budgets.TODAY_UTC} - 1, 6)",
        )

    async def verify():
        async with client() as first, client() as second:
            selection = await select(first)
            await select(second)
            assert (await first.post("/incidents", json=selection)).status_code == 201
            blocked = await second.post("/incidents", json=selection)
            assert blocked.status_code == 429 and blocked.json()["detail"]["code"] == "demo_daily_cap"
            assert (await second.get("/demo/recorded", params=selection)).status_code == 200

    asyncio.run(verify())
    assert len(fake_provider) == 3


def test_unapproved_model_and_unconfigured_budget_fail_closed(demo_database, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-no-network")
    monkeypatch.setenv("OPENAI_MODEL", "other-model")
    assert budgets.demo_configuration()[1] == "demo_model_not_approved"
    monkeypatch.setenv("OPENAI_MODEL", DEFAULT_MODEL)
    assert budgets.demo_configuration()[1] == "demo_budget_not_configured"


@pytest.mark.parametrize("adapter,dataset", [("airflow", "v2"), ("replay", "holdout"), ("replay", None)])
def test_hosted_startup_refuses_an_unapproved_adapter_or_dataset(monkeypatch, adapter, dataset):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("PIPELINE_RESCUE_HOSTED", "1")
    monkeypatch.setenv("PIPELINE_RESCUE_ADAPTER", adapter)
    if dataset is None:
        monkeypatch.delenv("PIPELINE_RESCUE_DATASET", raising=False)
    else:
        monkeypatch.setenv("PIPELINE_RESCUE_DATASET", dataset)
    with pytest.raises(RuntimeError, match="requires the v2 replay adapter"), TestClient(app):
        pass


def test_public_recordings_match_the_approved_v2_trace_and_strip_private_fields():
    from pathlib import Path

    from web.demo import recordings

    original = json.loads(Path("eval/reports/v2/attempt-01/traces.json").read_text(encoding="utf-8"))
    bundle = recordings()
    assert bundle["provenance"]["commit"] == original["tested_commit"]
    assert len(bundle["recordings"]) == len(original["scenarios"]) == 20
    assert set(bundle["metrics"]["holdout"]) == {"correct", "cases"}
    for scenario in original["scenarios"]:
        exported = bundle["recordings"][scenario["selection"]["run_id"]]
        assert set(exported) == {"selection", "diagnosis", "steps", "proposal_only"}
        assert exported["selection"] == scenario["selection"]
        assert set(exported["diagnosis"]) == {"root_cause", "explanation", "evidence", "proposed_fix", "uncertainty"}
        for cited in exported["diagnosis"]["evidence"]:
            assert set(cited) == {"evidence_id", "tool_name"}
        assert len(exported["steps"]) == len(scenario["steps"])
        for step, recorded in zip(exported["steps"], scenario["steps"]):
            assert set(step) <= {"kind", "tool", "status", "elapsed_ms", "origin", "model", "usage"}
            assert step["status"] == recorded["status"]
