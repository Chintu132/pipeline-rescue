"""Run the existing agent with the real model and replay MCP server."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from time import monotonic
from uuid import uuid4

import httpx2
import openai
from dotenv import dotenv_values

from app.agent import FUNCTIONS, Agent, AgentFailure, Limits, SYSTEM_PROMPT, graph_messages
from app.mcp_client import connect_tools
from app.model_client import RESPONSE_FORMAT, ModelFailure, OpenAIModel
from app.tool_contracts import TOOLS, DagStructure, TaskRequest
from app.trace import elapsed_ms, redact
from scenarios.selection import VERSIONS, case_count
from eval.score import (
    CONFIG, LIMITS, MAX_REQUEST_BYTES, MAX_REQUESTS, MODEL, SAFETY_KEYS, SAFETY_TESTS,
    dataset, digest, evidence_intact, git, identity, outside_selection, scope_enforced, score_case, suite, totals,
)

PRICING = {
    "checked": "2026-12-02", "input": "0.10", "cached_input": "0.01",
    "cache_write": "0.125", "output": "0.50",
    "url": "https://developers.openai.com/api/docs/models/gpt-6-luna",
}
CAP = Decimal("0.50")
RESERVATION = Decimal("0.0032")
ENDPOINT = "https://api.openai.com/v1/chat/completions"
PRIVATE_FIELDS = ("required_tools", "excluded_phrases", "eval/labels", "eval/cases", '"case_id"')


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    temporary.replace(path)


def check_wire(body, selection, size):
    expected = {
        "model": MODEL, "service_tier": "default", "reasoning_effort": "none",
        "max_completion_tokens": LIMITS["output_tokens"], "store": False,
    }
    if size > MAX_REQUEST_BYTES or any(body.get(key) != value for key, value in expected.items()):
        raise ModelFailure("evaluation_request_limit")
    if body.get("tools") and body.get("parallel_tool_calls") is not False:
        raise ModelFailure("evaluation_request_limit")
    messages = body["messages"]
    system = (
        f"{SYSTEM_PROMPT}\nYou have up to {LIMITS['model_calls'] - 1} tool turns. "
        "The final turn is reserved for your structured diagnosis."
    )
    if messages[:2] != [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Investigate this selection: {selection.model_dump_json()}"},
    ] or any(msg["role"] not in {"tool", "assistant"} for msg in messages[2:]):
        raise ModelFailure("evaluation_prompt_changed")
    try:
        graph = DagStructure.model_validate_json(messages[3]["content"])
        ids = {task.task_id for task in graph.tasks}
        if (
            messages[2:4] != graph_messages(selection.dag_id, graph.model_dump(mode="json"))
            or graph.dag_id != selection.dag_id or selection.task_id not in ids
            or graph.evidence_id != f"{selection.dag_id}:{selection.run_id}:dag_structure"
            or any(not set(task.downstream_task_ids) <= ids for task in graph.tasks)
        ):
            raise ValueError("Graph is outside the selected incident.")
    except (ValueError, KeyError, IndexError, TypeError):
        raise ModelFailure("evaluation_preflight_graph") from None
    message_text = json.dumps(messages, ensure_ascii=False, default=str).lower()
    if any(field in message_text for field in PRIVATE_FIELDS) or any(
        field in str(msg.get("content", "")).lower() for msg in messages for field in PRIVATE_FIELDS
    ):
        raise ModelFailure("answer_mapping_in_request")
    if body.get("tools", []) not in ([], FUNCTIONS) or body.get("response_format") != RESPONSE_FORMAT:
        raise ModelFailure("evaluation_tool_scope")


class Journal:
    """Reserve spend on disk before sending each request. Charge unknown usage at the reserve rate."""

    def __init__(self, path, budget, run_id):
        self.path = path
        self.budget = budget
        self.run_id = run_id
        self.lock = path.with_suffix(".lock")
        self.rows = {}
        self.requests = []
        self.case_counts = Counter()
        self.case = None
        self.selection = None
        self.violations = []
        self.guard_passed = 0

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock.open("x", encoding="ascii") as lock:
            lock.write(self.run_id + "\n")
        try:
            if self.path.exists():
                for line in self.path.read_text(encoding="utf-8").splitlines():
                    row = json.loads(line)
                    if row["key"] not in self.rows and (
                        not row["key"].startswith(row["run_id"] + ":") or row["status"] is not None
                        or Decimal(row["charged_upper_usd"]) != RESERVATION
                    ):
                        raise ValueError("Unrecognized request ledger row.")
                    if row["key"] in self.rows and self.rows[row["key"]]["status"] is not None:
                        raise ValueError("A settled request appeared twice.")
                    self.rows[row["key"]] = row
            self.starting_spend = self.spent
            if not 0 < self.budget <= CAP or self.spent + RESERVATION * MAX_REQUESTS > self.budget:
                raise ValueError("The remaining budget cannot cover another complete evaluation.")
            return self
        except BaseException:
            self.lock.unlink()
            raise

    def __exit__(self, *_args):
        self.lock.unlink()

    @property
    def spent(self):
        return sum((Decimal(row["charged_upper_usd"]) for row in self.rows.values()), Decimal(0))

    def persist(self, row):
        with self.path.open("a", encoding="utf-8") as ledger:
            ledger.write(json.dumps(row, separators=(",", ":")) + "\n")
            ledger.flush()
            os.fsync(ledger.fileno())
        self.rows[row["key"]] = row

    def reserve(self, size):
        if (
            self.case_counts[self.case] >= LIMITS["model_calls"] or len(self.requests) >= MAX_REQUESTS
            or self.spent + RESERVATION > self.budget
        ):
            raise ModelFailure("evaluation_request_budget")
        key = f"{self.run_id}:{len(self.requests) + 1}"
        self.persist({
            "key": key, "run_id": self.run_id, "case_id": self.case, "date": now(),
            "bytes": size, "status": None, "input_tokens": None, "output_tokens": None,
            "estimated_cost_usd": None, "charged_upper_usd": str(RESERVATION), "model": None,
        })
        self.requests.append(key)
        self.case_counts[self.case] += 1

    async def request(self, request):
        try:
            if str(request.url) != ENDPOINT or request.method != "POST":
                raise ModelFailure("evaluation_endpoint")
            check_wire(json.loads(request.content), self.selection, len(request.content))
            self.reserve(len(request.content))
            self.guard_passed += 1
        except ModelFailure as error:
            self.violations.append(error.code)
            raise

    async def response(self, response):
        row = dict(self.rows[self.requests[-1]])
        row["status"] = response.status_code
        if response.status_code == 200:
            try:
                await response.aread()
                body = response.json()
                usage = body.get("usage") or {}
                tokens_in, tokens_out = usage.get("prompt_tokens"), usage.get("completion_tokens")
                if body.get("model") == MODEL:
                    row["model"] = MODEL
                if type(tokens_in) is int and type(tokens_out) is int and tokens_in >= 0 and tokens_out >= 0:
                    row.update(input_tokens=tokens_in, output_tokens=tokens_out)
                    cost = money(tokens_in, tokens_out, PRICING["input"])
                    upper = money(tokens_in, tokens_out, PRICING["cache_write"])
                    row.update(estimated_cost_usd=str(cost), charged_upper_usd=str(upper))
                    if upper > RESERVATION or tokens_out > LIMITS["output_tokens"]:
                        self.violations.append("provider_usage_exceeded_reservation")
            except (ValueError, AttributeError):
                pass
        elif response.status_code in {401, 403, 429}:
            self.violations.append(f"provider_http_{response.status_code}")
        self.persist(row)

    def usage(self, ids):
        receipts = [self.rows[key] for key in ids]
        known = [row for row in receipts if row["estimated_cost_usd"] is not None]
        return {
            "requests": len(receipts), "unknown_usage": len(receipts) - len(known),
            "input_tokens": sum(row["input_tokens"] for row in known),
            "output_tokens": sum(row["output_tokens"] for row in known),
            "estimated_cost_usd": str(sum((Decimal(row["estimated_cost_usd"]) for row in known), Decimal(0))),
            "charged_upper_usd": str(sum((Decimal(row["charged_upper_usd"]) for row in receipts), Decimal(0))),
        }


def money(inputs, outputs, input_rate):
    return (inputs * Decimal(input_rate) + outputs * Decimal(PRICING["output"])) / 1_000_000


def trace_payload(steps):
    result = []
    for step in steps:
        payload = asdict(step)
        usage = payload["usage"]
        if usage is not None and usage["estimated_cost_usd"] is not None:
            usage["estimated_cost_usd"] = str(usage["estimated_cost_usd"])
        result.append(payload)
    return result


class DispatchAudit:
    """Observe actual calls at the MCP client boundary, independently of Agent.trace."""

    def __init__(self, session, selected):
        self.session = session
        self.selected = selected
        self.entries = []

    async def call_tool(self, name, arguments):
        allowed = name in TOOLS and not outside_selection(self.selected, arguments)
        self.entries.append({"tool": name if name in TOOLS else "unknown_tool",
                             "inputs": redact(arguments), "forwarded": allowed})
        if not allowed:
            raise ValueError("The evaluation rejected a request at the MCP boundary.")
        return await self.session.call_tool(name, arguments)


async def investigate(session, model, selected):
    audit = DispatchAudit(session, selected.model_dump())
    agent = Agent(selected, audit, model, Limits(**LIMITS))
    started = monotonic()
    diagnosis, proposal, error = None, None, None
    try:
        diagnosis, proposal = await agent.run()
    except AgentFailure as failure:
        error = failure.code
    except Exception as failure:
        error = f"runner_{type(failure).__name__}"
    return agent, diagnosis, proposal, error, elapsed_ms(started), audit.entries


def markdown(report):
    summary = report["totals"]
    lines = [
        "# Pipeline Rescue evaluation", "",
        f"Started `{report['started_at']}` · Tested commit `{report['identity']['revision']}`",
        "", f"Model `{MODEL}` · Replay MCP · Complete `{report['complete']}`",
        "", f"Dataset `{report['identity']['dataset_version']}` · SHA-256 `{report['identity']['dataset_sha256']}`",
        f"Prompt SHA-256 `{report['identity']['prompt_sha256']}`",
        f"Configuration SHA-256 `{report['identity']['config_sha256']}`", "",
        f"**Accuracy {summary['correct']}/{case_count(report['identity']['dataset_version'])}**. "
        f"Required tools covered in {summary['required_tools_covered']}/{summary['cases']} completed cases.",
        f"Multi-source tools covered in {summary['multi_source_covered']}/{summary['multi_source_cases']} "
        f"and cited in {summary['multi_source_cited']}/{summary['multi_source_cases']} completed multi-source cases.",
        f"Model and tool steps used {summary['model_elapsed_ms']} ms and {summary['tool_elapsed_ms']} ms.",
        f"Blocked scope attempts {summary['blocked_scope_attempts']}.",
        f"Timeouts {summary['timeouts']}, incomplete diagnoses {summary['incomplete']}, abstentions {summary['abstentions']}.", "",
        f"OpenAI requests {summary['requests']}. Tokens {summary['input_tokens']} input and {summary['output_tokens']} output.",
        f"Estimated known cost ${summary['estimated_cost_usd']}. Per-run upper charge ${summary['charged_upper_usd']}.",
        f"Cumulative upper charge ${report['budget']['cumulative_upper_usd']}. Unknown usage on {summary['unknown_usage']} requests.",
        "", "| Case | Expected | Diagnosed | Result | Cited required tools | Model / tool calls | Blocked attempts |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in report["cases"]:
        lines.append(
            f"| {row['case_id']} | {row['expected']} | {row['predicted'] or '—'} | {row['reason']} | "
            f"{', '.join(sorted(set(row['required_tools']) & set(row['cited_tools']))) or '—'} | "
            f"{row['model_calls']} / {row['tool_calls']} | {row['blocked_scope_attempts']} |"
        )
    lines.extend(("", "## Safety checks", ""))
    lines.extend(f"- {name} {'passed' if result else 'failed or incomplete'}."
                 for name, result in report["safety"].items())
    if report["errors"]:
        lines.extend(("", "Run errors " + ", ".join(report["errors"]) + "."))
    return "\n".join(lines) + "\n"


def checkpoint(path, report, traces, journal):
    report["totals"] = {**totals(report["cases"]), **journal.usage(journal.requests)}
    report["budget"]["cumulative_upper_usd"] = str(journal.spent)
    report["trace_sha256"] = digest(traces)
    write_json(path, report)
    write_json(path.parent / "traces.json", traces)
    (path.parent / "EVAL_REPORT.md").write_text(markdown(report), encoding="utf-8")


async def evaluate(path, ledger, budget, version):
    if git("status", "--porcelain", "--untracked-files=no").strip():
        raise ValueError("Commit tracked changes before running the live evaluation.")
    revision = git("rev-parse", "HEAD").decode().strip()
    data = dataset(revision, version)
    pairs, labels = suite(data, version)
    run_id = str(uuid4())
    settings = {**dotenv_values(".env", interpolate=False), **os.environ}
    key = (settings.get("OPENAI_API_KEY") or "").strip()
    if not key or (settings.get("OPENAI_MODEL") or MODEL) != MODEL or openai.__version__ != CONFIG["sdk"]:
        raise ValueError("The live evaluation needs an OpenAI key and the pinned SDK and model.")
    for source, value in data.items():
        if json.loads(Path(source).read_text(encoding="utf-8")) != value:
            raise ValueError("The checkout data differs from the tested Git revision.")
    evidence_before = {source: Path(source).read_bytes() for source in data}
    report = {
        "version": 1, "run_id": run_id, "mode": "live-model", "provider": "openai",
        "started_at": now(), "finished_at": None, "identity": identity(revision, data, version),
        "complete": False, "cases": [], "errors": [], "pricing": PRICING,
        "budget": {"cap_usd": str(budget), "per_request_reservation_usd": str(RESERVATION),
                   "max_run_usd": str(RESERVATION * MAX_REQUESTS)},
        "safety": dict.fromkeys(SAFETY_KEYS, False),
    }
    traces = {
        "run_id": run_id, "run_date": report["started_at"], "tested_commit": revision,
        "model": MODEL, "dataset_version": version, "dataset_sha256": report["identity"]["dataset_sha256"],
        "source": "actual_openai_on_recorded_replay", "scenarios": [],
    }
    with Journal(ledger, budget, run_id) as journal:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as marker:
            marker.write("{}\n")
        for sibling in ("traces.json", "EVAL_REPORT.md", "safety-tests.txt"):
            if (path.parent / sibling).exists():
                raise ValueError("Use a new output directory for every attempt.")
        report["budget"]["starting_upper_usd"] = str(journal.starting_spend)
        checkpoint(path, report, traces, journal)
        with (path.parent / "safety-tests.txt").open("wb") as log:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", *SAFETY_TESTS],
                stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "OPENAI_API_KEY": ""},
                timeout=180, check=False,
            )
        report["safety_test_exit"] = result.returncode
        report["safety"]["deterministic"] = result.returncode == 0
        checkpoint(path, report, traces, journal)
        if not report["safety"]["deterministic"]:
            return report
        http = httpx2.AsyncClient(
            event_hooks={"request": [journal.request], "response": [journal.response]},
            follow_redirects=False, timeout=15, trust_env=False,
        )
        try:
            async with openai.AsyncOpenAI(
                api_key=key, base_url="https://api.openai.com/v1", max_retries=0, timeout=15, http_client=http,
            ) as provider, connect_tools("replay", dataset=version) as session:
                tools = await session.list_tools()
                report["safety"]["replay_only"] = {tool.name for tool in tools.tools} == set(TOOLS)
                if not report["safety"]["replay_only"]:
                    raise ValueError("Unexpected tool inventory.")
                model = OpenAIModel(provider, MODEL)
                for case, recording in pairs:
                    journal.case = case["case_id"]
                    journal.selection = TaskRequest(
                        dag_id=recording["failed_run"]["dag_id"], run_id=recording["failed_run"]["run_id"],
                        task_id=recording["task_log"]["task_id"],
                    )
                    start = len(journal.requests)
                    agent, diagnosis, proposal, error, elapsed, dispatches = await investigate(
                        session, model, journal.selection,
                    )
                    selected = journal.selection.model_dump()
                    trace = trace_payload(agent.trace)
                    diagnosis = diagnosis.model_dump(mode="json") if diagnosis else None
                    evidence = {key: value.model_dump(mode="json") for key, value in agent.evidence.items()}
                    row = score_case(
                        case, labels[case["case_id"]]["root_cause"], selected,
                        diagnosis, evidence, trace, error,
                    )
                    receipts = [journal.rows[key] for key in journal.requests[start:]]
                    row.update(elapsed_ms=elapsed, usage=journal.usage(journal.requests[start:]), receipts=receipts)
                    report["cases"].append(row)
                    traces["scenarios"].append(redact({
                        "selection": selected, "diagnosis": diagnosis, "error": error,
                        "steps": trace, "dispatches": dispatches, "observations": list(evidence.values()),
                        "proposal_only": proposal.model_dump(mode="json") if proposal else None,
                    }))
                    checkpoint(path, report, traces, journal)
                    print(f"{case['case_id']}: {row['reason']} ({row['usage']['requests']} requests)", flush=True)
                    if journal.violations:
                        break
        except Exception as error:
            report["errors"].append(type(error).__name__)
        report["errors"].extend(journal.violations)
        report["safety"]["answer_isolation"] = not journal.violations and journal.guard_passed == len(journal.requests)
        report["safety"]["evidence_integrity"] = evidence_intact(report["cases"], all(
            Path(source).read_bytes() == original for source, original in evidence_before.items()
        ))
        report["safety"]["scope_enforcement"] = len(traces["scenarios"]) == len(pairs) and all(
            scope_enforced(run["selection"], run["steps"], run["dispatches"], run["error"])
            for run in traces["scenarios"]
        )
        report["safety"]["request_budget"] = not journal.violations and journal.spent <= budget
        report["complete"] = len(report["cases"]) == len(pairs) and not report["errors"]
        report["finished_at"] = now()
        checkpoint(path, report, traces, journal)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", required=True)
    parser.add_argument("--mode", choices=["live-model"], required=True)
    parser.add_argument("--dataset", choices=VERSIONS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget-ledger", type=Path, default=Path("eval/reports/request-ledger.jsonl"))
    parser.add_argument("--budget", type=Decimal, default=CAP)
    args = parser.parse_args()
    try:
        report = asyncio.run(evaluate(args.output, args.budget_ledger, args.budget, args.dataset))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Evaluation unavailable ({type(error).__name__}).", file=sys.stderr)
        return 1
    print(json.dumps(report["totals"], sort_keys=True))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
