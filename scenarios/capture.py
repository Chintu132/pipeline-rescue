import argparse
import hashlib
import json
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import httpx

from scenarios.selection import case_count, dataset_directory, select_dataset

VERSION = "3.3.2"
TASK_ID = "ingest_batch"
ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
RECORDING = ROOT / "evidence.json"
COMPOSE = ["docker", "compose", "-f", "compose.airflow.yml"]


def read_fixture(name, fixtures=FIXTURES):
    path = (fixtures / name).resolve()
    if not path.is_relative_to(fixtures.resolve()) or path.suffix != ".json":
        raise ValueError("Use a JSON file inside the sandbox fixtures.")
    return json.loads(path.read_text(encoding="utf-8"))


def case_identity(case_id, fixture):
    snapshot = json.dumps(fixture, sort_keys=True).encode()
    digest = hashlib.sha256(snapshot).hexdigest()[:12]
    return f"rescue_{case_id}", f"pr02_reference_{digest}", f"pr02_trial_{digest}"


@contextmanager
def airflow_client():
    password = os.environ.get("AIRFLOW_SANDBOX_PASSWORD")
    if not password:
        output = subprocess.check_output(
            COMPOSE + ["exec", "-T", "airflow", "cat", "/opt/airflow/simple_auth_manager_passwords.json.generated"],
            text=True,
            timeout=30,
        )
        password = json.loads(output)["sandbox"]
    port = int(os.environ.get("AIRFLOW_PORT", "8080"))
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=20, trust_env=False) as client:
        token = client.post("/auth/token", json={"username": "sandbox", "password": password})
        token.raise_for_status()
        client.headers["Authorization"] = f"Bearer {token.json()['access_token']}"
        if get(client, "/version")["version"] != VERSION:
            raise RuntimeError(f"Expected sandbox Airflow {VERSION}.")
        yield client


def get(client, path, **params):
    for attempt in range(3):
        try:
            response = client.get(f"/api/v2{path}", params=params)
            break
        except httpx.TransportError:
            if attempt == 2:
                raise
            time.sleep(2)
    response.raise_for_status()
    return response.json()


def trigger(client, dag, run, sample):
    response = client.post(
        f"/api/v2/dags/{dag}/dagRuns",
        json={"dag_run_id": run, "logical_date": None, "conf": {"sample": sample}},
    )
    if response.status_code == 409:
        existing = get(client, f"/dags/{dag}/dagRuns/{run}")
        if existing["conf"] != {"sample": sample}:
            raise RuntimeError(f"Unexpected configuration for {dag}/{run}.")
    else:
        response.raise_for_status()


def wait_for_dags(client, targets):
    deadline = time.monotonic() + 90
    expected = {dag for dag, _, _ in targets}
    while time.monotonic() < deadline:
        registered = {dag["dag_id"] for dag in get(client, "/dags", limit=100)["dags"]}
        if expected <= registered:
            return
        time.sleep(2)
    missing = ", ".join(sorted(expected - registered))
    raise TimeoutError(f"Airflow did not register these sandbox DAGs: {missing}")


def wait_for_runs(client, runs, expected, *, timeout=600):
    pending = set(runs)
    deadline = time.monotonic() + timeout
    while pending and time.monotonic() < deadline:
        offset = 0
        while pending:
            page = get(client, "/dags/~/dagRuns", limit=100, offset=offset)
            for item in page["dag_runs"]:
                pair = item["dag_id"], item["dag_run_id"]
                state = item["state"]
                if pair in pending and state in {"success", "failed"}:
                    if state != expected:
                        raise RuntimeError(f"{pair[0]}/{pair[1]} ended in {state}, expected {expected}.")
                    pending.remove(pair)
            offset += len(page["dag_runs"])
            if not page["dag_runs"] or offset >= page["total_entries"]:
                break
        if pending:
            time.sleep(4)
    if pending:
        raise TimeoutError(f"{len(pending)} Airflow runs did not finish within {timeout} seconds.")


def select_log(client, task_path, attempt, prefix):
    payload = get(client, f"{task_path}/logs/{attempt}", full_content="true")
    content = payload["content"]
    lines = content.splitlines() if isinstance(content, str) else content
    for line in lines:
        try:
            record = json.loads(line) if isinstance(line, str) else line
        except ValueError:
            record = line
        event = record.get("event", "") if isinstance(record, dict) else record
        if isinstance(event, str) and prefix in event:
            return event.partition(prefix)[2].strip()
    raise RuntimeError(f"Task log marker is absent for {task_path}.")


def read_evidence(client, case_id, fixture):
    dag, reference, trial = case_identity(case_id, fixture)
    dag_path = f"/dags/{dag}"
    prior = get(client, f"{dag_path}/dagRuns/{reference}")
    failed = get(client, f"{dag_path}/dagRuns/{trial}")
    if prior["state"] != "success" or failed["state"] != "failed" or prior["end_date"] > failed["start_date"]:
        raise RuntimeError(f"Expected a completed success before the failed run for {dag}.")

    prior_task = f"{dag_path}/dagRuns/{reference}/taskInstances/{TASK_ID}"
    failed_task = f"{dag_path}/dagRuns/{trial}/taskInstances/{TASK_ID}"
    earlier = get(client, prior_task)
    latest = get(client, failed_task)
    if earlier["state"] != "success" or latest["state"] != "failed":
        raise RuntimeError(f"Unexpected task states for {dag}.")
    tasks = get(client, f"{dag_path}/tasks")["tasks"]
    return {
        "case_id": case_id,
        "synthetic_emulation": True,
        "failed_run": {"dag_id": dag, "run_id": trial, "state": failed["state"]},
        "task_log": {
            "task_id": TASK_ID,
            "state": latest["state"],
            "try_number": latest["try_number"],
            "message": select_log(client, failed_task, latest["try_number"], "PR02_DIAGNOSTIC "),
        },
        "dag_structure": [
            {"task_id": task["task_id"], "downstream_task_ids": sorted(task["downstream_task_ids"])}
            for task in sorted(tasks, key=lambda task: task["task_id"])
        ],
        "run_history": {
            "run_id": reference,
            "state": prior["state"],
            "measurements": json.loads(
                select_log(client, prior_task, earlier["try_number"], "PR02_BASELINE ")
            ),
        },
        "source_snapshot": (
            json.loads(select_log(client, failed_task, latest["try_number"], "PR02_SOURCE "))
            if "records_read" in fixture["source"] else fixture["source"]
        ),
    }


def capture_all():
    version = select_dataset()
    directory = ROOT.joinpath(*dataset_directory(version))
    fixture_dir = directory / "fixtures"
    configured = os.environ.get("PIPELINE_RESCUE_FIXTURE_DIR")
    # Compose resolves bind paths relative to the repository, even when called elsewhere.
    if configured and (ROOT.parent / configured).resolve() != fixture_dir:
        raise ValueError("The Airflow fixture directory does not match the selected dataset.")
    if version != "v1" and not configured:
        raise ValueError("Set PIPELINE_RESCUE_FIXTURE_DIR to the selected dataset's fixture directory.")
    fixtures = read_fixture("catalog.json", fixture_dir)
    if len(fixtures) != case_count(version):
        raise ValueError("The Airflow fixture has an unexpected case count.")
    recording = directory / "evidence.json"
    targets = [case_identity(case_id, fixture) for case_id, fixture in sorted(fixtures.items())]
    with airflow_client() as client:
        wait_for_dags(client, targets)
        for dag, reference, _ in targets:
            trigger(client, dag, reference, "reference")
        wait_for_runs(client, [(dag, reference) for dag, reference, _ in targets], "success")
        print(f"Verified {len(targets)} successful reference runs.", flush=True)
        for dag, _, trial in targets:
            trigger(client, dag, trial, "trial")
        wait_for_runs(client, [(dag, trial) for dag, _, trial in targets], "failed")
        print(f"Verified {len(targets)} failed trial runs.", flush=True)
        evidence = [read_evidence(client, case_id, fixture) for case_id, fixture in sorted(fixtures.items())]
    content = json.dumps(evidence, indent=2, sort_keys=True) + "\n"
    if version == "v1":
        if recording.read_text(encoding="utf-8") != content:
            raise ValueError("The capture differs from frozen v1 evidence.")
    else:
        temporary = recording.with_suffix(".json.tmp")
        temporary.write_text(content, encoding="utf-8", newline="\n")
        temporary.replace(recording)
    print(f"Captured task logs, states, history, DAGs and source metadata for {len(evidence)} cases.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", required=True)
    parser.parse_args()
    capture_all()


if __name__ == "__main__":
    main()
