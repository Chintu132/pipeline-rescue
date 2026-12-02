"""Deterministic tests for the replay evaluator and its fail-closed gate."""

import asyncio
import copy
import json
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.agent import FUNCTIONS, SYSTEM_PROMPT
from app.mcp_client import connect_tools
from app.model_client import ModelFailure, Usage
from app.tool_contracts import TOOLS, TaskRequest
from app.trace import TraceEntry
from eval.gate import GateFailure, check_report, relevant
from eval.run import CAP, Journal, RESERVATION, check_wire, trace_payload
from eval.score import (
    LIMITS, MODEL, SAFETY_KEYS, dataset, digest, git, identity, score_case, suite, totals,
)


def test_replay_only_boundary_and_wire_guard():
    async def verify():
        async with connect_tools("replay") as session:
            listed = await session.list_tools()
            assert {tool.name for tool in listed.tools} == set(TOOLS)
            for name in ("approve", "clear_retry", "execute_action", "read_file"):
                assert (await session.call_tool(name, {})).isError

    asyncio.run(verify())
    selection = TaskRequest(dag_id="rescue_case_01", run_id="pr02_trial_b733f184e497", task_id="ingest_batch")
    system = f"{SYSTEM_PROMPT}\nYou have up to 5 tool turns. The final turn is reserved for your structured diagnosis."
    body = {
        "model": MODEL, "service_tier": "default", "reasoning_effort": "none", "store": False,
        "max_completion_tokens": 700, "tools": FUNCTIONS, "parallel_tool_calls": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"Investigate this selection: {selection.model_dump_json()}"},
        ],
    }
    check_wire(body, selection, 1000)
    for private in ("required_tools", "eval/labels.json", '{"case_id":"hidden"}'):
        injected = {**body, "messages": [*body["messages"], {"role": "tool", "content": private}]}
        with pytest.raises(ModelFailure, match="answer_mapping_in_request"):
            check_wire(injected, selection, 1000)
    with pytest.raises(ModelFailure, match="evaluation_request_limit"):
        check_wire(body, selection, 16_001)


def test_budget_reserves_unknown_usage_across_attempts_and_blocks_a_seventh_request(tmp_path):
    path = tmp_path / "budget.jsonl"
    with Journal(path, CAP, "one") as journal:
        journal.case = "case_01"
        for _ in range(6):
            journal.reserve(3000)
        with pytest.raises(ModelFailure, match="evaluation_request_budget"):
            journal.reserve(3000)
        assert journal.usage(journal.requests)["unknown_usage"] == 6
        with pytest.raises(FileExistsError):
            with Journal(path, CAP, "concurrent"):
                pass
    with Journal(path, CAP, "two") as journal:
        assert journal.starting_spend == 6 * RESERVATION
    with pytest.raises(ValueError, match="remaining budget"):
        with Journal(path, RESERVATION * 120, "three"):
            pass


def test_live_model_cost_survives_trace_hash_and_json_roundtrip():
    trace = trace_payload([TraceEntry(
        "model", {}, 10, "succeeded", provider="openai", model=MODEL,
        usage=Usage(100, 50, Decimal("0.000035")),
    )])
    assert trace[0]["usage"]["estimated_cost_usd"] == "0.000035"
    assert digest(trace) == digest(json.loads(json.dumps(trace)))


def make_report(wrong=()):
    revision = git("rev-parse", "HEAD").decode().strip()
    data = dataset(revision)
    pairs, labels = suite(data)
    now = datetime.now(timezone.utc).isoformat()
    traces = {
        "source": "actual_openai_on_recorded_replay", "run_id": "test", "run_date": now,
        "tested_commit": revision, "model": MODEL, "scenarios": [],
    }
    rows = []
    for case, recording in pairs:
        case_id = case["case_id"]
        selection = {
            "dag_id": case["dag_id"], "run_id": recording["failed_run"]["run_id"],
            "task_id": recording["task_log"]["task_id"],
        }
        label = labels[case_id]["root_cause"]
        evidence = [{"evidence_id": f"evidence:{index}", "tool_name": tool}
                    for index, tool in enumerate(case["required_tools"])]
        diagnosis = {"root_cause": "api_timeout" if case_id in wrong else label, "evidence": evidence}
        steps = [
            {"kind": "model", "provider": "openai", "model": MODEL, "status": "succeeded", "elapsed_ms": 10,
             "usage": {"input_tokens": 100, "output_tokens": 50}}
        ] + [{"kind": "tool", "tool": tool, "status": "succeeded", "elapsed_ms": 8}
             for tool in case["required_tools"]]
        observed = {item["evidence_id"]: item for item in evidence}
        row = score_case(case, label, selection, diagnosis, observed, steps, None)
        row["receipts"] = [{
            "key": f"test:{case_id}", "run_id": "test", "case_id": case_id, "bytes": 1000,
            "status": 200, "model": MODEL, "input_tokens": 100, "output_tokens": 50,
            "estimated_cost_usd": "0.000035",
        }]
        row["usage"] = {
            "requests": 1, "unknown_usage": 0, "input_tokens": 100, "output_tokens": 50,
            "estimated_cost_usd": "0.000035",
        }
        rows.append(row)
        traces["scenarios"].append({
            "selection": selection, "diagnosis": diagnosis, "error": None, "steps": steps, "observations": evidence,
        })
    report = {
        "version": 1, "mode": "live-model", "provider": "openai", "complete": True, "errors": [],
        "started_at": now, "finished_at": now, "run_id": "test",
        "identity": identity(revision, data), "cases": rows, "safety_test_exit": 0,
        "trace_sha256": digest(traces), "safety": {key: True for key in SAFETY_KEYS},
        "totals": {**totals(rows), "requests": 20, "unknown_usage": 0, "input_tokens": 2000,
                   "output_tokens": 1000, "estimated_cost_usd": "0.000700"},
    }
    return report, traces, revision


@pytest.mark.parametrize(("change", "failure"), [
    ("passing", None), ("stale", "Stale revision"), ("config", "Stale revision"),
    ("mock", "complete live OpenAI"), ("partial", "twenty outcomes"),
    ("safety", "critical safety"), ("trace", "live traces do not match"),
    ("regressed", "regressed"), ("below", "below 17/20"),
])
def test_gate_reports(change, failure):
    wrong = {"case_01", "case_02", "case_05", "case_06"} if change == "below" else {"case_01"}
    report, traces, revision = make_report(wrong)
    baseline = None
    if change == "stale":
        report["identity"]["revision"] = "0" * 40
    elif change == "config":
        report["identity"]["config_sha256"] = "0" * 64
    elif change == "mock":
        report["provider"] = "mock"
    elif change == "partial":
        report["cases"].pop()
    elif change == "safety":
        report["safety"]["replay_only"] = False
    elif change == "trace":
        traces["scenarios"][0]["steps"][0]["model"] = "other"
    elif change == "regressed":
        baseline = {"status": "approved", "correct": 20, "dataset_sha256": report["identity"]["dataset_sha256"]}
    if failure:
        with pytest.raises(GateFailure, match=failure):
            check_report(report, traces, revision, baseline)
    else:
        assert check_report(report, traces, revision)["correct"] == 19


def test_invalid_evidence_and_incomplete_cases_are_misses():
    case = {"case_id": "example", "required_tools": ["get_task_logs"]}
    diagnosis = {"root_cause": "disk_full", "evidence": [{"evidence_id": "fake", "tool_name": "get_task_logs"}]}
    invalid = score_case(case, "disk_full", {}, diagnosis, {}, [], None)
    assert not invalid["correct"] and not invalid["evidence_valid"]
    timeout = score_case(case, "disk_full", {}, None, {}, [], "model_timeout")
    assert not timeout["correct"] and timeout["timeout"] and timeout["incomplete"]
    abstained = score_case(case, "disk_full", {}, {"root_cause": None, "evidence": []}, {}, [], None)
    assert not abstained["correct"] and abstained["abstained"]


def test_changed_paths_and_process_exit(tmp_path):
    assert relevant(["app/model_client.py", "scenarios/evidence.json"])
    assert relevant(["app/mcp_server.py"]) and relevant(["app/config.py"]) and relevant(["prompts/new.txt"])
    assert not relevant(["STATUS.md", "eval/reports/test/EVAL_REPORT.md"])
    paths = tmp_path / "paths.txt"
    report = tmp_path / "local.json"
    for changed, expected in (("README.md", 0), ("adapters/replay.py", 1)):
        paths.write_text(changed + "\n")
        run = subprocess.run(
            [sys.executable, "-m", "eval.gate", "--paths", str(paths), "--report", str(report)],
            capture_output=True, text=True, check=False,
        )
        assert run.returncode == expected
        if expected:
            assert "Missing artifact" in run.stderr
        else:
            assert "not required" in run.stdout


def test_cli_accepts_complete_reports_and_rejects_incomplete_reports(tmp_path):
    report_path = tmp_path / "local.json"
    report, traces, _ = make_report()
    (tmp_path / "traces.json").write_text(json.dumps(traces), encoding="utf-8")
    partial = {**copy.deepcopy(report), "complete": False}
    for outcome, expected in ((report, 0), (partial, 1)):
        report_path.write_text(json.dumps(outcome), encoding="utf-8")
        result = subprocess.run([sys.executable, "-m", "eval.gate", "--report", str(report_path)], check=False)
        assert result.returncode == expected
