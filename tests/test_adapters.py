import asyncio
import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from adapters.airflow import AirflowAdapter
from adapters.replay import AdapterError, RecordedCase, ReplayAdapter, read_scenario_file, redact_evidence
from app.tool_contracts import ListRuns, ProposalRequest, SourceRequest

RECORD = json.loads((Path(__file__).parents[1] / "scenarios/evidence.json").read_text())[0]
DAG = RECORD["failed_run"]["dag_id"]
RUN = RECORD["failed_run"]["run_id"]
TASK = RECORD["task_log"]["task_id"]


def test_replay_scope_and_storage_contract_are_strict():
    with pytest.raises(ValidationError):
        RecordedCase.model_validate({**RECORD, "root_cause": "untrusted extra key"})
    with pytest.raises(ValidationError):
        SourceRequest.model_validate({"dag_id": DAG, "run_id": RUN, "source_id": "../eval/labels.json"})
    with pytest.raises(ValidationError):
        ListRuns.model_validate({"limit": "20"})
    with pytest.raises(ValidationError):
        ProposalRequest(dag_id=DAG, run_id=RUN, task_id=TASK, action="clear_retry", map_index=-1.0)

    result = asyncio.run(ReplayAdapter().get_failed_runs(ListRuns(limit=1)))
    assert [(item.dag_id, item.run_id) for item in result.runs] == [(DAG, RUN)]


def test_dataset_selector_is_fixed_and_v1_still_defaults(monkeypatch):
    monkeypatch.delenv("PIPELINE_RESCUE_DATASET", raising=False)
    assert ReplayAdapter().dataset == "v1"
    monkeypatch.setenv("PIPELINE_RESCUE_DATASET", "holdout")
    assert len(ReplayAdapter().cases) == 8
    assert len(ReplayAdapter("v2").cases) == 20
    with pytest.raises(ValueError, match="Choose dataset"):
        ReplayAdapter("../eval")
    with pytest.raises(AdapterError, match="Unknown bundled"):
        read_scenario_file("../../../eval/holdout/labels.json", "holdout")


def test_log_redaction_keeps_the_diagnostic_message():
    result = redact_evidence(
        "HTTP 401 password=synthetic Authorization: Bearer jwt-value custom-secret",
        "custom-secret",
    )
    assert result == "HTTP 401 password=[REDACTED] Authorization: Bearer [REDACTED] [REDACTED]"


def test_live_proposal_uses_only_the_fixed_read_paths_after_authentication(monkeypatch):
    monkeypatch.setenv("AIRFLOW_SANDBOX_PASSWORD", "synthetic-test-password")
    seen = []
    run_path = f"/api/v2/dags/{DAG}/dagRuns/{RUN}"
    task_path = f"{run_path}/taskInstances/{TASK}"
    replies = {
        "/auth/token": {"access_token": "test-token"},
        "/api/v2/version": {"version": "3.3.2"},
        run_path: {"state": "failed"},
        task_path: {"state": "failed", "map_index": -1, "try_number": 2},
    }

    def respond(request):
        seen.append((request.method, request.url.path))
        assert request.url.host == "127.0.0.1"
        body = json.dumps(replies[request.url.path]).encode()
        return httpx.Response(200, stream=httpx.ByteStream(body))

    async def verify():
        adapter = AirflowAdapter()
        await adapter._client.aclose()
        adapter._client = httpx.AsyncClient(
            base_url="http://127.0.0.1:8080", transport=httpx.MockTransport(respond),
        )
        arguments = ProposalRequest(dag_id=DAG, run_id=RUN, task_id=TASK, action="clear_retry")
        try:
            result = await adapter.propose_action(arguments)
            assert result.expected_state.model_dump() == {"state": "failed", "try_number": 2}
            assert seen == [
                ("POST", "/auth/token"), ("GET", "/api/v2/version"),
                ("GET", run_path), ("GET", task_path),
            ]
            replies[task_path] = {"state": "success", "map_index": -1, "try_number": 2}
            with pytest.raises(AdapterError, match="single failed task instance"):
                await adapter.propose_action(arguments)
            assert seen[-2:] == [("GET", run_path), ("GET", task_path)]
        finally:
            await adapter.close()

    asyncio.run(verify())
