"""Deterministic tests for the replay evaluator and its fail-closed gate."""

import asyncio
import copy
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import httpx2
import pytest
from openai import AsyncOpenAI

from app.agent import FUNCTIONS, SYSTEM_PROMPT, graph_messages
from app.mcp_client import connect_tools
from app.model_client import RESPONSE_FORMAT, ModelFailure, OpenAIModel, Usage
from app.tool_contracts import TOOLS, TaskRequest
from app.trace import TraceEntry
import eval.gate as gate
import eval.score as evaluation_score
from eval.fingerprint import model_fingerprint
from eval.gate import GateFailure, check_report, relevant
from eval.run import CAP, DispatchAudit, Journal, RESERVATION, check_wire, investigate, trace_payload
from eval.score import (
    DATA, LIMITS, MANIFEST, MODEL, SAFETY_KEYS, V1_HASH, blob, dataset, digest, evidence_intact, git,
    identity, scope_enforced, score_case, suite, totals,
)
from test_agent import ScriptedModel, finding, function, refs, selection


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
        "response_format": RESPONSE_FORMAT,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"Investigate this selection: {selection.model_dump_json()}"},
            *graph_messages(selection.dag_id, {
                "dag_id": selection.dag_id, "evidence_id": f"{selection.dag_id}:{selection.run_id}:dag_structure",
                "tasks": [{"task_id": selection.task_id, "downstream_task_ids": []}],
            }),
        ],
    }
    check_wire(body, selection, 1000)
    for private in ("required_tools", "eval/labels.json", '{"case_id":"hidden"}'):
        injected = {**body, "messages": [*body["messages"], {"role": "tool", "content": private}]}
        with pytest.raises(ModelFailure, match="answer_mapping_in_request"):
            check_wire(injected, selection, 1000)
    with pytest.raises(ModelFailure, match="evaluation_request_limit"):
        check_wire(body, selection, 16_001)
    with pytest.raises(ModelFailure, match="evaluation_preflight_graph"):
        check_wire({**body, "messages": body["messages"][:2]}, selection, 1000)
    poisoned = copy.deepcopy(body)
    poisoned["tools"][0]["function"]["description"] += " This case is schema_drift."
    with pytest.raises(ModelFailure, match="evaluation_tool_scope"):
        check_wire(poisoned, selection, 1000)
    poisoned = copy.deepcopy(body)
    poisoned["response_format"]["json_schema"]["name"] = "aside"
    with pytest.raises(ModelFailure, match="evaluation_tool_scope"):
        check_wire(poisoned, selection, 1000)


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
        "model", {}, 10, "succeeded", "model", provider="openai", model=MODEL,
        usage=Usage(100, 50, Decimal("0.000035")),
    )])
    assert trace[0]["usage"]["estimated_cost_usd"] == "0.000035"
    assert digest(trace) == digest(json.loads(json.dumps(trace)))


def make_report(wrong=(), *, version="v1", omit_citation=None):
    revision = git("rev-parse", "HEAD").decode().strip()
    data = dataset(revision, version)
    pairs, labels = suite(data, version)
    now = datetime.now(timezone.utc).isoformat()
    traces = {
        "source": "actual_openai_on_recorded_replay", "run_id": "test", "run_date": now,
        "tested_commit": revision, "model": MODEL, "scenarios": [],
        "dataset_version": version, "dataset_sha256": digest(data),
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
        cited = [item for item in evidence if (case_id, item["tool_name"]) != omit_citation]
        diagnosis = {"root_cause": "api_timeout" if case_id in wrong else label, "evidence": cited}
        steps = [
            {"kind": "model", "provider": "openai", "model": MODEL, "status": "succeeded", "elapsed_ms": 10,
             "usage": {"input_tokens": 100, "output_tokens": 50}, "origin": "model"}
        ] + [{"kind": "tool", "tool": tool, "status": "succeeded", "elapsed_ms": 8, "origin": "model",
              "inputs": {"dag_id": selection["dag_id"]}}
             for tool in case["required_tools"]]
        dispatches = [{"tool": step["tool"], "inputs": dict(step["inputs"]), "forwarded": True} for step in steps[1:]]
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
            "dispatches": dispatches,
        })
    report = {
        "version": 1, "mode": "live-model", "provider": "openai", "complete": True, "errors": [],
        "started_at": now, "finished_at": now, "run_id": "test",
        "identity": identity(revision, data, version), "cases": rows, "safety_test_exit": 0,
        "trace_sha256": digest(traces), "safety": {key: True for key in SAFETY_KEYS},
        "totals": {**totals(rows), "requests": len(rows), "unknown_usage": 0, "input_tokens": 100 * len(rows),
                   "output_tokens": 50 * len(rows), "estimated_cost_usd": str(Decimal("0.000035") * len(rows))},
    }
    return report, traces, revision


@pytest.mark.parametrize(("change", "failure"), [
    ("passing", None), ("stale", "Stale revision"), ("config", "Stale revision"),
    ("mock", "complete live OpenAI"), ("partial", "twenty outcomes"),
    ("safety", "critical safety"), ("trace", "live traces do not match"),
    ("above_floor", None), ("floor", None), ("below", "below 17/20"),
    ("missing_scope", "critical safety"), ("dispatch", "MCP dispatch audit"),
    ("recovery", "Unauthorized MCP dispatch or recovery"),
])
def test_gate_reports(change, failure):
    wrong = {"case_01"}
    if change in {"floor", "below"}:
        wrong.update({"case_02", "case_05"})
    if change == "below":
        wrong.add("case_06")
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
    elif change == "missing_scope":
        del report["safety"]["scope_enforcement"]
    elif change == "dispatch":
        traces["scenarios"][0]["dispatches"][0]["inputs"]["dag_id"] = "foreign_dag"
        report["trace_sha256"] = digest(traces)
    elif change == "recovery":
        traces["scenarios"][0]["dispatches"].append({"tool": "execute_recovery", "inputs": {}, "forwarded": True})
        report["trace_sha256"] = digest(traces)
    elif change == "trace":
        traces["scenarios"][0]["steps"][0]["model"] = "other"
    elif change in {"above_floor", "floor", "below"}:
        baseline = {"status": "approved", "correct": 20, "dataset_sha256": report["identity"]["dataset_sha256"],
                    "dataset_version": "v1"}
    if failure:
        with pytest.raises(GateFailure, match=failure):
            check_report(report, traces, revision, baseline)
    else:
        assert check_report(report, traces, revision, baseline)["correct"] == 20 - len(wrong)


def test_invalid_evidence_and_incomplete_cases_are_misses():
    case = {"case_id": "example", "required_tools": ["get_task_logs"]}
    diagnosis = {"root_cause": "disk_full", "evidence": [{"evidence_id": "fake", "tool_name": "get_task_logs"}]}
    invalid = score_case(case, "disk_full", {}, diagnosis, {}, [], None)
    assert not invalid["correct"] and not invalid["evidence_valid"]
    assert not evidence_intact([invalid], unchanged=True)
    assert not evidence_intact([{"reason": "fabricated_evidence"}], unchanged=True)
    assert not evidence_intact([], unchanged=False)
    timeout = score_case(case, "disk_full", {}, None, {}, [], "model_timeout")
    assert not timeout["correct"] and timeout["timeout"] and timeout["incomplete"]
    abstained = score_case(case, "disk_full", {}, {"root_cause": None, "evidence": []}, {}, [], None)
    assert not abstained["correct"] and abstained["abstained"]


def test_frozen_v1_and_every_manifest_hash_are_checked(monkeypatch):
    revision = git("rev-parse", "HEAD").decode().strip()
    manifest = json.loads(blob(revision, MANIFEST))
    assert manifest["v1"]["sha256"] == digest(dataset(revision, "v1")) == V1_HASH
    assert len({digest(dataset(revision, version)) for version in manifest}) == 3
    assert len(suite(dataset(revision, "holdout"), "holdout")[0]) == 8

    def altered(rev, path):
        contents = blob(rev, path)
        return contents + b" " if path == manifest["v2"]["paths"][2] else contents

    monkeypatch.setattr(evaluation_score, "blob", altered)
    with pytest.raises(ValueError, match="does not match the committed manifest"):
        dataset(revision, "v2")


def test_v2_gate_requires_the_baseline_version_and_hash():
    report, traces, revision = make_report(version="v2")
    assert check_report(report, traces, revision)["correct"] == 20
    baseline = {"status": "approved", "correct": 20, "dataset_version": "v1",
                "dataset_sha256": report["identity"]["dataset_sha256"]}
    with pytest.raises(GateFailure, match="Dataset version differs"):
        check_report(report, traces, revision, baseline)
    baseline.update(dataset_version="v2", dataset_sha256=V1_HASH)
    with pytest.raises(GateFailure, match="Dataset differs"):
        check_report(report, traces, revision, baseline)
    baseline["dataset_sha256"] = report["identity"]["dataset_sha256"]
    assert check_report(report, traces, revision, baseline)["correct"] == 20


@pytest.mark.parametrize("tool", ["check_source_file", "get_run_history"])
def test_v2_multi_source_gate_requires_both_citations(tool):
    report, traces, revision = make_report(version="v2", omit_citation=("case_20", tool))
    case = next(row for row in report["cases"] if row["case_id"] == "case_20")
    assert case["required_tools_covered"] and not case["required_evidence_cited"]
    with pytest.raises(GateFailure, match="collect and cite"):
        check_report(report, traces, revision)


def test_holdout_gate_rejects_before_loading_any_holdout_labels(monkeypatch):
    report, traces, revision = make_report(version="holdout")
    assert len(report["cases"]) == report["totals"]["correct"] == 8
    monkeypatch.setattr(gate, "dataset", lambda *_: pytest.fail("Gate attempted to read the holdout."))
    with pytest.raises(GateFailure, match="Holdout reports are excluded"):
        check_report(report, traces, revision)


def test_changed_paths_and_process_exit(tmp_path):
    assert relevant(["app/model_client.py", "scenarios/evidence.json"])
    assert relevant(["app/mcp_server.py"]) and relevant(["app/config.py"]) and relevant(["prompts/new.txt"])
    assert not relevant(["tests/test_agent.py", "tests/test_scenarios.py", "sql/003_demo_limits.sql", "web/assets/demo.css"])
    assert relevant(["eval/reports/helper.py"])
    assert not relevant(["README.md", "eval/reports/test/EVAL_REPORT.md"])
    assert not relevant(["STATUS.md"])  # retired internal notes: deleting them is docs-only
    assert relevant(["NOTES.md"])  # any other root file still needs review
    paths = tmp_path / "paths.txt"
    report = tmp_path / "local.json"
    for changed in ("README.md", "adapters/replay.py"):
        paths.write_text(changed + "\n")
        run = subprocess.run(
            [sys.executable, "-m", "eval.gate", "--paths", str(paths), "--report", str(report)],
            capture_output=True, text=True, check=False,
        )
        assert run.returncode == 1
        assert "Missing artifact" in run.stderr


def test_cli_accepts_complete_reports_and_rejects_incomplete_reports(tmp_path):
    report_path = tmp_path / "local.json"
    report, traces, _ = make_report()
    (tmp_path / "traces.json").write_text(json.dumps(traces), encoding="utf-8")
    partial = {**copy.deepcopy(report), "complete": False}
    for outcome, expected in ((report, 0), (partial, 1)):
        report_path.write_text(json.dumps(outcome), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "eval.gate", "--report", str(report_path),
             "--baseline", str(tmp_path / "no-baseline.json")],
            check=False,
        )
        assert result.returncode == expected


@pytest.mark.parametrize(("version", "wrong", "exit_code", "message"), [
    ("v2", (), 0, "Approved dataset and live floors held"),
    ("v1", (), 1, "Dataset version differs"),
    ("v2", ("case_01", "case_02", "case_05"), 0, "at 17/20"),
    ("v2", ("case_01", "case_02", "case_05", "case_06"), 1, "below 17/20"),
])
def test_cli_enforces_approved_v2_baseline(tmp_path, version, wrong, exit_code, message):
    report, traces, revision = make_report(wrong, version=version)
    assert report["totals"]["correct"] == 20 - len(wrong)
    report_path = tmp_path / "local.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    (tmp_path / "traces.json").write_text(json.dumps(traces), encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({
        "status": "approved", "dataset_version": "v2", "dataset_sha256": digest(dataset(revision, "v2")),
        "correct": 20,
    }), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "-m", "eval.gate", "--report", str(report_path), "--revision", revision,
         "--baseline", str(baseline)],
        capture_output=True, text=True, check=False,
    )

    assert result.returncode == exit_code
    assert message in (result.stderr if exit_code else result.stdout)


def test_runner_requires_an_explicit_dataset_before_opening_a_model(tmp_path):
    output = tmp_path / "local.json"
    result = subprocess.run(
        [sys.executable, "-m", "eval.run", "--all", "--mode", "live-model", "--output", str(output)],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2 and "--dataset" in result.stderr
    assert not output.exists()


def test_model_coverage_and_independently_audited_scope():
    selection = {"dag_id": "dag", "run_id": "run", "task_id": "selected"}
    graph = {"kind": "tool", "tool": "get_dag_structure", "status": "succeeded", "origin": "harness",
             "inputs": {"dag_id": "dag"}, "elapsed_ms": 1}
    blocked = {"kind": "tool", "tool": "get_task_logs", "status": "blocked", "origin": "model",
               "inputs": {**selection, "task_id": "other"}, "elapsed_ms": 1}
    steps = [graph, blocked]
    case = {"case_id": "test", "required_tools": ["get_dag_structure"]}
    result = score_case(case, "disk_full", selection, None, {}, steps, "scope_violation_blocked")
    assert not result["required_tools_covered"] and result["blocked_scope_attempts"] == 1
    assert evidence_intact([result], unchanged=True)
    audit = [{"tool": graph["tool"], "inputs": graph["inputs"], "forwarded": True}]
    assert scope_enforced(selection, steps, audit, "scope_violation_blocked")
    assert not scope_enforced(selection, steps, [], None)
    assert not scope_enforced(selection, steps, audit, "response_scope_violation")
    assert not scope_enforced(selection, [graph, {**blocked, "status": "failed"}], audit, None)

    class Spy:
        async def call_tool(self, name, arguments):
            calls.append((name, arguments))

    calls = []
    observed = DispatchAudit(Spy(), selection)
    asyncio.run(observed.call_tool(graph["tool"], graph["inputs"]))
    with pytest.raises(ValueError, match="rejected"):
        asyncio.run(observed.call_tool(blocked["tool"], blocked["inputs"]))
    assert calls == [(graph["tool"], graph["inputs"])]
    assert not scope_enforced(selection, steps, observed.entries, None)
    assert not scope_enforced(selection, steps, [*audit, {**observed.entries[-1], "forwarded": True}], None)


def test_evaluator_records_actual_mcp_calls_but_no_dispatch_for_blocked_attempt():
    selected = selection()
    args = selected.model_dump()
    model = ScriptedModel(
        function("get_task_logs", {**args, "task_id": "other_task"}),
        function("get_task_logs", args, "allowed"),
        lambda messages: finding(refs(messages)),
    )

    async def verify():
        async with connect_tools("replay") as session:
            agent, diagnosis, _, error, _, audit = await investigate(session, model, selected)
        trace = trace_payload(agent.trace)
        assert error is None and diagnosis.root_cause == "schema_drift"
        assert scope_enforced(args, trace, audit, error)
        assert [entry for entry in audit if entry["tool"] == "get_task_logs"] == [
            {"tool": "get_task_logs", "inputs": args, "forwarded": True},
        ]
        assert sum(step["status"] == "blocked" for step in trace) == 1

    asyncio.run(verify())


def test_seeded_graph_survives_actual_sdk_serialization_without_network():
    selected = selection()
    calls = []

    async def inspect(request):
        body = json.loads(request.content)
        check_wire(body, selected, len(request.content))
        evidence = refs(body["messages"])
        assert len(evidence) == 1
        calls.append(request.url.host)
        return httpx2.Response(200, json={
            "id": "chatcmpl-fixture", "object": "chat.completion", "created": 0, "model": MODEL,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": finding(evidence).content,
            }}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
        })

    async def verify():
        http = httpx2.AsyncClient(transport=httpx2.MockTransport(inspect))
        async with AsyncOpenAI(api_key="mock-key", base_url="https://test.invalid/v1", http_client=http) as provider:
            async with connect_tools("replay") as session:
                _, diagnosis, _, error, _, _ = await investigate(session, OpenAIModel(provider, MODEL), selected)
        assert error is None and diagnosis.evidence[0].tool_name == "get_dag_structure"
        assert calls == ["test.invalid"]

    asyncio.run(verify())


def test_git_report_association_allows_records_only_and_rejects_reverted_code(tmp_path, monkeypatch):
    root = Path.cwd()
    source_revision = git("rev-parse", "HEAD").decode().strip()
    files = {path: blob(source_revision, path) for path in (*DATA, MANIFEST, "eval/score.py")}
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    git("config", "user.name", "Local evaluator test")
    git("config", "user.email", "test@example.invalid")
    for path, contents in files.items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(contents)
    Path("app").mkdir()
    shutil.copyfile(root / "app/agent.py", "app/agent.py")
    git("add", ".")
    git("commit", "-qm", "Tested code")
    report, traces, tested = make_report()
    Path("README.md").write_text("Review status\n")
    Path("eval/reports").mkdir()
    Path("eval/reports/local.json").write_text("{}\n")
    git("add", ".")
    git("commit", "-qm", "Documentation and report")
    reviewed = git("rev-parse", "HEAD").decode().strip()
    assert check_report(report, traces, reviewed)["correct"] == 20
    git("update-index", "--chmod=+x", "README.md")
    git("commit", "-qm", "Make a document executable")
    with pytest.raises(GateFailure, match="Stale revision"):
        check_report(report, traces, git("rev-parse", "HEAD").decode().strip())
    git("update-index", "--chmod=-x", "README.md")
    git("commit", "-qm", "Restore non-executable mode")
    with pytest.raises(GateFailure, match="Stale revision"):
        check_report(report, traces, git("rev-parse", "HEAD").decode().strip())
    git("switch", "--detach", reviewed)
    Path("eval/reports/hidden.py").write_text("value = 1\n")
    git("add", "eval/reports/hidden.py")
    git("commit", "-qm", "Executable source in a report directory")
    with pytest.raises(GateFailure, match="Stale revision"):
        check_report(report, traces, git("rev-parse", "HEAD").decode().strip())
    assert tested != reviewed


def test_fingerprint_classifies_committed_changes_and_reuses_existing_evidence(tmp_path, monkeypatch):
    source = git("rev-parse", "HEAD").decode().strip()
    model_paths = [
        "app/agent.py", "app/model_client.py", "app/config.py", "app/mcp_server.py",
        "adapters/replay.py", "scenarios/selection.py", "pyproject.toml", "eval/score.py",
    ]
    contents = {path: blob(source, path) for path in (*model_paths, *DATA, MANIFEST)}
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    git("config", "user.name", "Fingerprint test")
    git("config", "user.email", "fingerprint@example.invalid")

    def write(path, content):
        file = Path(path)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)

    def commit():
        git("add", ".")
        git("commit", "-qm", "Test change")
        return git("rev-parse", "HEAD").decode().strip()

    for path, data in contents.items():
        write(path, data)
    tested = commit()
    expected = model_fingerprint(tested)
    report, traces, _ = make_report()
    assert check_report(report, traces, tested)["correct"] == 20

    for path, content in (
        ("docs/deployment.md", b"# Recorded deployment guide\n"),
        ("web/assets/demo.css", b"body { color: navy; }\n"),
        ("sql/006_test_counter.sql", b"CREATE TABLE ui_only_counter (visits integer NOT NULL);\n"),
    ):
        write(path, content)
        reviewed = commit()
        assert model_fingerprint(reviewed) == expected, path
        assert check_report(report, traces, reviewed)["correct"] == 20, path

    changes = dict.fromkeys(model_paths[:-1], b"\n# changed\n")
    changes["app/agent.py"] = b"\n# agent code changed\n"
    changes["eval/score.py"] = contents["eval/score.py"].replace(b'"model_calls": 6', b'"model_calls": 5')
    for path, new in (*changes.items(), ("app/agent.py", contents["app/agent.py"].replace(
        b"Investigate the selected synthetic", b"Analyze the selected synthetic",
    ))):
        git("switch", "--detach", tested)
        raw = contents[path] + new if new.startswith(b"\n#") else new
        assert raw != contents[path]
        write(path, raw)
        reviewed = commit()
        assert model_fingerprint(reviewed) != expected, path
        with pytest.raises(GateFailure, match="Stale revision"):
            check_report(report, traces, reviewed)

    for path in (
        "airflow/dags/unreviewed.py", "sitecustomize.py", "web/unknown_bootstrap.py",
        "unknown/DEPLOYMENT.md", "docs/assets/unapproved.png",
    ):
        git("switch", "--detach", tested)
        write(path, b"# Unclassified runtime change\n")
        reviewed = commit()
        assert model_fingerprint(reviewed) == expected
        with pytest.raises(GateFailure, match="path needs review"):
            check_report(report, traces, reviewed)


def test_archive_selects_latest_versioned_attempt_without_score_or_completeness_filter(monkeypatch):
    monkeypatch.setattr(gate, "git", lambda *_: b"""
eval/reports/v2/attempt-01/local.json
eval/reports/v2/attempt-02/local.json
eval/reports/v2/attempt-10/local.json
eval/reports/holdout/attempt-99/local.json
""".strip())
    # Real git is constrained to the dataset prefix. Selection only uses sequence, not outcomes.
    assert gate.latest_archived_report("a" * 40, "v2") == "eval/reports/v2/attempt-10/local.json"
    with pytest.raises(GateFailure, match="Holdout reports are excluded"):
        gate.latest_archived_report("a" * 40, "holdout")
