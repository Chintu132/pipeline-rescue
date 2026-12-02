import asyncio
import json
import os
import time
import warnings
from pathlib import Path
from uuid import uuid4

import pytest
from pytest import PytestUnknownMarkWarning

from app.db import connect
from scenarios.capture import airflow_client, get, select_log, wait_for_dags, wait_for_runs
from test_actions import action_db, client, seed
from test_agent import selection

with warnings.catch_warnings():
    warnings.simplefilter("ignore", PytestUnknownMarkWarning)
    pytestmark = pytest.mark.airflow_live


def test_disposable_airflow_retry_is_submitted_once_and_observed_to_fail(action_db, monkeypatch, request):
    if "airflow_live" not in request.config.getoption("-m").split():
        pytest.skip("Run explicitly with -m airflow_live against a disposable Airflow stack.")
    assert os.environ.get("PR05_LIVE") == "1", "Enable PR05_LIVE only for the disposable stack."
    assert os.environ.get("AIRFLOW_PORT") not in {None, "", "8080"}, "Use a separate loopback port."
    assert os.environ.get("AIRFLOW_SANDBOX_PASSWORD")
    monkeypatch.setenv("PIPELINE_RESCUE_ADAPTER", "airflow")
    chosen = selection()
    control = f"pr05_control_{uuid4().hex[:12]}"
    dag = chosen.dag_id
    prefix = f"/dags/{dag}/dagRuns"
    selected_task = f"{prefix}/{chosen.run_id}/taskInstances/{chosen.task_id}"
    control_task = f"{prefix}/{control}/taskInstances/{chosen.task_id}"

    with airflow_client() as airflow:
        wait_for_dags(airflow, [(dag, control, chosen.run_id)])
        assert airflow.get(f"/api/v2{prefix}/{chosen.run_id}").status_code == 404
        for run_id, conf in [
            (chosen.run_id, {"sample": "trial", "purpose": "pr05_recovery"}),
            (control, {"sample": "trial"}),
        ]:
            response = airflow.post(f"/api/v2{prefix}", json={
                "dag_run_id": run_id, "logical_date": None, "conf": conf,
            })
            response.raise_for_status()
        wait_for_runs(airflow, [(dag, chosen.run_id), (dag, control)], "failed", timeout=120)
        before = get(airflow, selected_task)
        control_before = get(airflow, control_task)
        assert before["state"] == control_before["state"] == "failed"
        assert before["try_number"] == control_before["try_number"] == 1
        initial_log = select_log(airflow, selected_task, 1, "PR02_DIAGNOSTIC ")

        async def approve_and_observe():
            async with client() as api:
                _, rejected_path = await seed(api, chosen=chosen)
                _, path = await seed(api, chosen=chosen)
                rejected = (await api.post(rejected_path + "/reject")).json()
                assert rejected["outcome"] == "rejected"
                accepted = await api.post(path + "/approve")
                assert accepted.status_code == 200, accepted.text
                submitted = accepted.json()
                assert submitted["outcome"] == "submitted", submitted
                assert (await api.post(path + "/approve")).status_code == 409

                deadline = time.monotonic() + 80
                while time.monotonic() < deadline:
                    result = await api.post(path + "/reconcile")
                    assert result.status_code == 200, result.text
                    observed = result.json()
                    if observed["outcome"] != "submitted":
                        break
                    await asyncio.sleep(1)
                assert observed["outcome"] == "failed", observed
                assert observed["audit"][-1]["details"]["try_number"] == 2
                assert observed["audit"][-1]["details"]["task_state"] == "failed"
                assert (await api.get(path)).json() == observed
                return rejected, submitted, observed

        rejected, submitted, observed = asyncio.run(approve_and_observe())
        after = get(airflow, selected_task)
        control_after = get(airflow, control_task)
        assert after["state"] == "failed" and after["try_number"] == 2
        assert control_after["state"] == "failed" and control_after["try_number"] == 1
        final_log = select_log(airflow, selected_task, 2, "PR02_DIAGNOSTIC ")
        assert final_log == initial_log

    with connect() as database:
        audits = database.execute(
            "SELECT event_type, details, created_at FROM action_events ORDER BY created_at, id"
        ).fetchall()
    assert [row[0] for row in audits] == ["rejected", "approved", "claimed", "submitted", "failed"]
    if destination := os.environ.get("PR05_REPORT_FILE"):
        def snapshot(task):
            return {key: task[key] for key in ("dag_id", "dag_run_id", "task_id", "map_index", "try_number", "state")}

        Path(destination).write_text(json.dumps({
            "source": "Airflow 3.3.2 on a separate disposable Docker Compose project",
            "approval": submitted, "rejection": rejected, "final": observed,
            "selected_before": snapshot(before), "selected_after": snapshot(after),
            "control_before": snapshot(control_before), "control_after": snapshot(control_after),
            "first_failure_log": initial_log, "retry_failure_log": final_log,
            "postgresql_audit": [
                {"event_type": event, "details": details, "created_at": created.isoformat()}
                for event, details, created in audits
            ],
        }, indent=2) + "\n", encoding="utf-8")
