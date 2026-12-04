"""Replay reviewed provider bytes through the production SDK, agent and real MCP server."""
import asyncio
import os
import json
from collections import deque
from pathlib import Path

import httpx2
import pytest
from openai import AsyncOpenAI

import app.mcp_client as mcp_client
from app.model_client import OpenAIModel
from app.tool_contracts import TOOLS, TaskRequest
from eval.gate import HISTORICAL_REVIEW, validate_report
from eval.run import CAP, ENDPOINT, Journal, investigate, trace_payload
from eval.score import MODEL, SAFETY_KEYS, blob, dataset, dataset_files, evidence_intact, scope_enforced, score_case, suite, totals, git

ATTEMPTS = Path("eval/reports/v2")


@pytest.fixture(autouse=True, scope="module")
def reviewed_history():
    # These tests read the reviewed evidence from an older commit. A shallow CI checkout
    # doesn't have it, so fetch the missing history once. With full history this does nothing.
    import subprocess
    found = subprocess.run(["git", "cat-file", "-e", f"{HISTORICAL_REVIEW}^{{commit}}"], capture_output=True)
    if found.returncode != 0:
        subprocess.run(["git", "fetch", "--quiet", "--unshallow", "origin"], check=True)

# Windows implements asyncio's private wakeup socketpair with loopback TCP.
# Permit only that stdlib call site. Deny DNS, TCP, UDP and bind everywhere else.
NETWORK_GUARD = """
import socket
import sys
network_guard_enabled = True
network_guard_child = False
blocked_network_events = []
def guard_network(event, args):
    if not network_guard_enabled:
        return
    if event in {"socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg",
                 "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
                 "socket.getnameinfo"}:
        if (event in {"socket.connect", "socket.bind"} and
                sys._getframe(1).f_code is getattr(socket.socketpair, "__code__", None) and
                isinstance(args[-1], tuple) and args[-1][0] in {"127.0.0.1", "::1"}):
            return
        blocked_network_events.append(event)
        if network_guard_child:
            import os
            os._exit(91)
        raise AssertionError("Network access is forbidden in recorded replay: " + event)
sys.addaudithook(guard_network)
"""


def protected(path, *, contents=None):
    raw = Path(path).read_bytes() if contents is None else contents
    assert raw.replace(b"\r\n", b"\n") == blob(HISTORICAL_REVIEW, Path(path).as_posix()), f"Protected evidence changed: {path}"
    return raw


def historical(name):
    path = ATTEMPTS / name
    return tuple(json.loads(protected(path / filename)) for filename in ("local.json", "traces.json"))


@pytest.mark.parametrize(("name", "correct", "cited"), [("attempt-01", 20, 6), ("attempt-02", 19, 5)])
def test_rescore_retained_v2_reports(name, correct, cited):
    report, traces = historical(name)
    baseline = json.loads(protected("eval/baseline.json"))
    result = validate_report(report, traces, report["identity"]["revision"], baseline)
    assert (result["correct"], result["multi_source_cited"]) == (correct, cited)
    assert result["evidence_valid"] == 20
    assert all(report["safety"].values())


@pytest.mark.parametrize(("path", "old", "new"), [
    (ATTEMPTS / "attempt-02/model-responses.jsonl", b"missing_file", b"late_file"),
    (ATTEMPTS / "attempt-02/mcp-responses.jsonl", b'"forwarded":true', b'"forwarded":false'),
    (Path("eval/labels.json"), b'"missing_file"', b'"late_file"'),
])
def test_protected_evaluation_evidence_detects_edits(path, old, new):
    data = protected(path)
    assert old in data
    with pytest.raises(AssertionError, match="Protected evidence changed"):
        protected(path, contents=data.replace(old, new, 1))


def test_preserve_historical_reports_and_frozen_datasets():
    archived = git("ls-tree", "-r", "--name-only", HISTORICAL_REVIEW, "--", "eval/reports").decode().splitlines()
    for path in archived:
        if path == "eval/reports/request-ledger.jsonl":
            ledger = Path(path).read_bytes().replace(b"\r\n", b"\n")
            assert ledger.startswith(blob(HISTORICAL_REVIEW, path))
        else:
            protected(path)
    for version in ("v1", "v2", "holdout"):
        for path in dataset_files(version):
            protected(path)
    protected("eval/datasets.json")


class CapturedSession:
    def __init__(self, session, captures):
        self.session = session
        self.captures = captures

    async def call_tool(self, name, arguments):
        assert self.captures, "Extra MCP dispatch"
        capture = self.captures.popleft()
        assert capture["forwarded"] and (capture["tool"], capture["inputs"]) == (name, arguments)
        result = await self.session.call_tool(name, arguments)
        assert result.model_dump(mode="json") == capture["result"]
        return result


def assert_conversation(request, previous, last_results):
    """Consume the next response only after its recorded preceding tool turn."""
    messages = request["messages"]
    if previous is None:
        assert len(messages) == 4
        return
    calls = previous["choices"][0]["message"]["tool_calls"]
    count = len(calls)
    assert count and len(last_results) == count
    assert messages[-count - 1] == {"role": "assistant", "content": None, "tool_calls": calls}
    for message, call, capture in zip(messages[-count:], calls, last_results, strict=True):
        assert message["role"] == "tool" and message["tool_call_id"] == call["id"]
        assert call["function"]["name"] == capture["tool"]
        # The agent redacts evidence before forwarding it to the model.
        assert json.loads(message["content"]) == capture["model_view"]


def test_recorded_provider_and_mcp_replay(tmp_path, monkeypatch):
    report, traces = historical("attempt-02")
    folder = ATTEMPTS / "attempt-02"
    responses = deque(map(json.loads, protected(folder / "model-responses.jsonl").splitlines()))
    captures = deque(map(json.loads, protected(folder / "mcp-responses.jsonl").splitlines()))
    before = {path: protected(path) for path in dataset_files("v2")}
    data = dataset(report["identity"]["revision"], "v2")
    pairs, labels = suite(data, "v2")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert not os.environ.get("OPENAI_API_KEY")
    original_stdio = mcp_client.stdio_client
    child_code = NETWORK_GUARD + "\nnetwork_guard_child = True\nimport runpy; runpy.run_module('app.mcp_server', run_name='__main__')"

    def guarded_stdio(parameters):
        assert parameters.args == ["-m", "app.mcp_server"]
        assert parameters.env["PIPELINE_RESCUE_ADAPTER"] == "replay"
        return original_stdio(parameters.model_copy(update={"args": ["-c", child_code]}))

    monkeypatch.setattr(mcp_client, "stdio_client", guarded_stdio)
    guard = {}
    exec(NETWORK_GUARD, guard)

    async def replay(journal):
        actual = []
        checked_requests = 0
        async with mcp_client.connect_tools("replay", dataset="v2") as session:
            assert {tool.name for tool in (await session.list_tools()).tools} == set(TOOLS)
            for (case, _), expected, historical_trace in zip(pairs, report["cases"], traces["scenarios"], strict=True):
                chosen = TaskRequest.model_validate(expected["selection"])
                journal.case, journal.selection = case["case_id"], chosen
                mcp = [captures.popleft() for _ in historical_trace["dispatches"]]
                assert all(event["selection"] == chosen.model_dump() for event in mcp)
                assert all(event["tool"] in TOOLS for event in mcp)
                scenario_session = CapturedSession(session, deque(mcp))
                receipts = deque(expected["receipts"])
                previous = None
                prior_remaining = len(mcp) - 2  # The agent lists failed runs and checks the graph first.

                async def recorded_response(request):
                    nonlocal previous, prior_remaining, checked_requests
                    assert receipts and responses, "Extra model request"
                    raw, receipt = responses.popleft(), receipts.popleft()
                    assert request.method == "POST" and str(request.url) == ENDPOINT
                    assert raw["case_id"] == journal.case and raw["request"] == receipt["key"]
                    assert len(request.content) == receipt["bytes"]
                    body = json.loads(request.content)
                    sent = mcp[len(mcp) - prior_remaining:len(mcp) - len(scenario_session.captures)]
                    assert_conversation(body, previous, sent)
                    prior_remaining = len(scenario_session.captures)
                    await journal.request(request)
                    previous = json.loads(raw["body"])
                    response = httpx2.Response(raw["status"], content=raw["body"].encode(), request=request)
                    await journal.response(response)
                    received = journal.rows[receipt["key"]]
                    assert all(received[key] == value for key, value in receipt.items() if key != "date")
                    checked_requests += 1
                    return response

                # Match the tool messages using known redacted evidence, not the capture alone.
                observed = {e["tool_name"]: e for e in historical_trace["observations"]}
                for capture in mcp:
                    if capture["tool"] in observed:
                        capture["model_view"] = observed[capture["tool"]]["observation"] | {
                            "evidence_id": observed[capture["tool"]]["evidence_id"],
                        }
                    elif capture["tool"] == "get_failed_runs":
                        capture["model_view"] = {"runs": [
                            run for run in capture["result"]["structuredContent"]["runs"]
                            if (run["dag_id"], run["run_id"]) == (chosen.dag_id, chosen.run_id)
                        ]}
                    else:
                        capture["model_view"] = capture["result"]["structuredContent"]

                failures = []

                async def transport(request):
                    try:
                        return await recorded_response(request)
                    except Exception as error:
                        failures.append(error)
                        raise

                async with httpx2.AsyncClient(transport=httpx2.MockTransport(transport), trust_env=False) as http:
                    async with AsyncOpenAI(api_key="offline-replay", base_url="https://api.openai.com/v1",
                                           max_retries=0, http_client=http) as sdk:
                        agent, diagnosis, proposal, error, _, dispatches = await investigate(
                            scenario_session, OpenAIModel(sdk, MODEL), chosen,
                        )
                if failures:
                    raise failures[0]
                assert not receipts and not scenario_session.captures
                assert dispatches == historical_trace["dispatches"]
                assert error == historical_trace["error"]
                assert diagnosis.model_dump(mode="json") == historical_trace["diagnosis"]
                assert (proposal.model_dump(mode="json") if proposal else None) == historical_trace["proposal_only"]
                actual_steps = trace_payload(agent.trace)
                assert [{k: v for k, v in step.items() if k != "elapsed_ms"} for step in actual_steps] == [
                    {k: v for k, v in step.items() if k != "elapsed_ms"} for step in historical_trace["steps"]
                ]
                evidence = {key: value.model_dump(mode="json") for key, value in agent.evidence.items()}
                assert list(evidence.values()) == historical_trace["observations"]
                row = score_case(case, labels[case["case_id"]]["root_cause"], chosen.model_dump(),
                                 diagnosis.model_dump(mode="json"), evidence, actual_steps, error)
                timing = {"tool_elapsed_ms", "model_elapsed_ms"}
                assert all(value == expected[key] for key, value in row.items() if key not in timing)
                assert scope_enforced(chosen.model_dump(), actual_steps, dispatches, error)
                actual.append(row)

        assert not responses and not captures
        assert checked_requests == 100
        replay_safety = {
            "deterministic": True,  # All exact comparisons above passed.
            "replay_only": True,  # Real replay-mode server with the expected tool inventory.
            "answer_isolation": not journal.violations and journal.guard_passed == checked_requests,
            "evidence_integrity": evidence_intact(actual, all(protected(path) == value for path, value in before.items())),
            "scope_enforcement": True,  # Independently checked for every dispatch above.
            "request_budget": not journal.violations and journal.spent <= CAP,
        }
        assert set(replay_safety) == set(SAFETY_KEYS)
        assert replay_safety == report["safety"]
        summary = totals(actual)
        assert (summary["correct"], summary["multi_source_cited"], summary["tool_calls"]) == (19, 5, 120)
        assert {row["case_id"] for row in actual if not row["correct"]} == {"case_19"}
        assert {row["case_id"] for row in actual if row["multi_source"] and not row["required_evidence_cited"]} == {"case_03"}

    try:
        with Journal(tmp_path / "offline-receipts.jsonl", CAP, report["run_id"]) as journal:
            asyncio.run(replay(journal))
        assert not guard["blocked_network_events"]
    finally:
        guard["network_guard_enabled"] = False
