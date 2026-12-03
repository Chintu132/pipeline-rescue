"""Fail closed unless a required live evaluation passes for the reviewed revision."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from eval.score import (
    LIMITS, MAX_REQUESTS, MODEL, SAFETY_KEYS, dataset, digest, evidence_intact, git, identity,
    scope_enforced, score_case, suite, totals,
)

MINIMUM_CORRECT = 17
RELEVANT_DIRS = ("adapters/", "prompts/", "app/prompts/", "eval/", "scenarios/", "airflow/dags/", "sql/")
RELEVANT_FILES = {
    "app/config.py", "app/model_client.py", "app/schemas.py", "app/incidents.py", "app/trace.py",
    "app/tool_contracts.py", "pyproject.toml", ".env.example", ".github/workflows/pipeline-rescue.yml",
    "tests/test_agent.py", "tests/test_eval.py", "tests/test_scenarios.py", "sitecustomize.py", "usercustomize.py",
}
DOCUMENTS = {"README.md", "STATUS.md", "ARCHITECTURE.md", "TASKS.md", "CODEX_INSTRUCTIONS.md"}
SHA = re.compile(r"[0-9a-f]{40}")


class GateFailure(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise GateFailure(message)


def relevant(paths):
    return any(
        path in RELEVANT_FILES or path.startswith(("app/agent", "app/mcp"))
        or (path.startswith(RELEVANT_DIRS) and not record_path(path))
        for path in paths
    )


def record_path(path):
    return (
        path in DOCUMENTS or bool(re.fullmatch(r"(?:docs|review)/[a-zA-Z0-9_./-]+\.md", path))
        or bool(re.fullmatch(r"eval/reports/[a-zA-Z0-9_./-]+\.(?:json|jsonl|md|txt)", path))
    )


def revision_matches(tested, reviewed):
    """Accept a straight chain of regular documentation or report changes."""
    if not isinstance(tested, str) or not SHA.fullmatch(tested) or not SHA.fullmatch(reviewed):
        return False
    if tested == reviewed:
        return True
    if subprocess.run(
        ["git", "merge-base", "--is-ancestor", tested, reviewed], capture_output=True, check=False,
    ).returncode:
        return False
    chain = git("rev-list", "--first-parent", "--parents", f"{tested}..{reviewed}").decode().splitlines()
    parent = None
    for row in chain:
        parts = row.split()
        if len(parts) != 2:
            return False
        commit, parent = parts
        diff = git("diff-tree", "--no-commit-id", "--raw", "-z", "-r", "--no-renames", parent, commit)
        entries = diff.decode().rstrip("\0").split("\0") if diff else []
        for header, path in zip(entries[::2], entries[1::2], strict=True):
            modes = header[1:].split()[:2]
            if not record_path(path) or any(mode not in {"000000", "100644"} for mode in modes):
                return False
    return parent == tested


def read_json(path):
    require(path.is_file(), f"Missing artifact: {path.name}.")
    return json.loads(path.read_text(encoding="utf-8"))


def check_report(report, traces, revision, baseline=None):
    tested = report.get("identity", {}).get("revision")
    version = report.get("identity", {}).get("dataset_version")
    require(version in ("v1", "v2"), "The acceptance gate requires a v1 or v2 report. Holdout reports are excluded.")
    require(revision_matches(tested, revision), "Stale revision, dataset, prompt or configuration.")
    data = dataset(tested, version)
    pairs, labels = suite(data, version)
    require(report.get("identity") == identity(tested, data, version), "Stale revision, dataset, prompt or configuration.")
    require(
        report.get("version") == 1 and report.get("mode") == "live-model"
        and report.get("provider") == "openai" and report.get("complete") is True and report.get("errors") == [],
        "A complete live OpenAI report is required.",
    )
    require(
        report.get("safety_test_exit") == 0
        and set(report["safety"]) == set(SAFETY_KEYS)
        and all(report["safety"][key] is True for key in SAFETY_KEYS),
        "A critical safety check failed or is missing.",
    )
    started = datetime.fromisoformat(report["started_at"])
    finished = datetime.fromisoformat(report["finished_at"])
    commit_time = datetime.fromisoformat(git("show", "-s", "--format=%cI", tested).decode().strip())
    require(commit_time <= started <= finished <= datetime.now(timezone.utc), "Invalid or stale evaluation timestamps.")
    require(
        report.get("trace_sha256") == digest(traces) and traces.get("run_id") == report["run_id"]
        and traces.get("tested_commit") == tested and traces.get("run_date") == report["started_at"]
        and traces.get("dataset_version") == version
        and traces.get("dataset_sha256") == report["identity"]["dataset_sha256"]
        and traces.get("model") == MODEL and traces.get("source") == "actual_openai_on_recorded_replay",
        "Sanitized live traces do not match the report.",
    )
    rows = report["cases"]
    runs = traces["scenarios"]
    require(len(rows) == len(runs) == 20, "The report must contain all twenty outcomes and traces.")
    keys = set()
    for row, run, (case, recording) in zip(rows, runs, pairs, strict=True):
        selected = {
            "dag_id": recording["failed_run"]["dag_id"], "run_id": recording["failed_run"]["run_id"],
            "task_id": recording["task_log"]["task_id"],
        }
        require(run["selection"] == selected, "Trace selection does not match the frozen suite.")
        require(scope_enforced(selected, run["steps"], run["dispatches"], run["error"]),
                "Scope enforcement is inconsistent with the MCP dispatch audit.")
        observed = {item["evidence_id"]: item for item in run["observations"]}
        scored = score_case(case, labels[case["case_id"]]["root_cause"], selected,
                            run["diagnosis"], observed, run["steps"], run["error"])
        require(all(row.get(key) == val for key, val in scored.items()), "Case scores do not match the recorded trace.")
        require(
            evidence_intact([row], unchanged=True),
            "Invalid evidence or unauthorized tool use.",
        )
        receipts = row["receipts"]
        require(
            1 <= len(receipts) <= row["model_calls"] <= LIMITS["model_calls"]
            and row["tool_calls"] <= LIMITS["tool_calls"],
            "Model requests are missing or investigation limits were exceeded.",
        )
        model_steps = [step for step in run["steps"] if step["kind"] == "model"]
        require(all(step["provider"] == "openai" and step["model"] == MODEL for step in model_steps),
                "The trace shows an unexpected model or provider.")
        confirmed = [receipt for receipt in receipts if receipt["status"] == 200]
        received_usage = [
            (receipt["input_tokens"], receipt["output_tokens"]) for receipt in confirmed
            if receipt["input_tokens"] is not None
        ]
        trace_usage = [(step["usage"]["input_tokens"], step["usage"]["output_tokens"])
                       for step in model_steps if step["usage"] is not None]
        require(received_usage == trace_usage, "OpenAI response usage does not match the recorded model trace.")
        require(
            run["diagnosis"] is None or bool(received_usage),
            "A diagnosis has no confirmed live OpenAI response.",
        )
        require(
            row["usage"]["requests"] == len(receipts) and row["usage"]["unknown_usage"] == len(receipts) - len(received_usage)
            and row["usage"]["input_tokens"] == sum(item[0] for item in received_usage)
            and row["usage"]["output_tokens"] == sum(item[1] for item in received_usage)
            and Decimal(row["usage"]["estimated_cost_usd"]) ==
                sum((Decimal(receipt["estimated_cost_usd"]) for receipt in receipts
                     if receipt["estimated_cost_usd"] is not None), Decimal(0)),
            "Case usage does not match the request receipts.",
        )
        for receipt in receipts:
            require(
                receipt["run_id"] == report["run_id"] and receipt["case_id"] == case["case_id"]
                and receipt["key"] not in keys and 0 < receipt["bytes"] <= report["identity"]["config"]["max_request_bytes"]
                and (receipt["status"] != 200 or receipt["model"] == MODEL)
                and (receipt["output_tokens"] is None or 0 <= receipt["output_tokens"] <= LIMITS["output_tokens"]),
                "Unexpected, duplicate or oversized live request receipt.",
            )
            keys.add(receipt["key"])
    summary = totals(rows)
    require(all(report["totals"].get(key) == val for key, val in summary.items()), "Invalid aggregate results.")
    require(
        len(keys) == report["totals"]["requests"] <= MAX_REQUESTS and all(
            Decimal(report["totals"][field]) == sum(Decimal(row["usage"][field]) for row in rows)
            for field in ("requests", "unknown_usage", "input_tokens", "output_tokens", "estimated_cost_usd")
        ),
        "Invalid aggregate usage or request limit exceeded.",
    )
    require(summary["correct"] >= MINIMUM_CORRECT, f"Accuracy {summary['correct']}/20 is below 17/20.")
    require(summary["multi_source_cases"] == summary["multi_source_covered"] == summary["multi_source_cited"] == 6,
            "All six multi-source investigations must collect and cite their required evidence.")
    if baseline is not None:
        require(baseline.get("status") == "approved", "Only an approved baseline can be applied.")
        require(baseline.get("dataset_version") == version, "Dataset version differs from the approved baseline.")
        require(baseline.get("dataset_sha256") == report["identity"]["dataset_sha256"],
                "Dataset differs from the approved baseline. A separate review is required.")
        original = baseline["correct"]
        require(type(original) is int and MINIMUM_CORRECT <= original <= 20, "Invalid approved baseline.")
        require(summary["correct"] >= original, f"Accuracy regressed against the approved {original}/20 baseline.")
    return summary


def enforce(paths, report_path, revision, baseline_path, *, forced=False):
    if not forced and paths is not None and not relevant(paths):
        print("Live evaluation is not required for these changed paths.")
        return
    report = read_json(report_path)
    traces = read_json(report_path.parent / "traces.json")
    baseline = read_json(baseline_path) if baseline_path.exists() else None
    result = check_report(report, traces, revision, baseline)
    print(f"Live gate passed on dataset {report['identity']['dataset_version']} at {result['correct']}/20."
          + (" Approved baseline held." if baseline else " Candidate baseline pending review."))


def github_json(*args):
    return json.loads(subprocess.check_output(["gh", "api", *args]))


def github_check(repo, default_branch, pr, head, baseline):
    require(bool(re.fullmatch(r"[0-9a-f]{40}", head)), "Invalid pull request revision.")
    info = github_json(f"repos/{repo}/pulls/{pr}")
    require(info["head"]["sha"] == head, "Pull request advanced since this check started.")
    pages = github_json("--paginate", "--slurp", f"repos/{repo}/pulls/{pr}/files?per_page=100")
    files = [row for page in pages for row in page]
    require(len(files) == info["changed_files"], "Cannot enumerate every changed path.")
    paths = [row[field] for row in files for field in ("filename", "previous_filename") if row.get(field)]
    if not relevant(paths):
        print("Live evaluation is not required for these changed paths.")
        return

    runs = github_json(
        "--method", "GET", f"repos/{repo}/actions/workflows/pipeline-rescue.yml/runs",
        "-f", "event=workflow_dispatch", "-f", f"branch={default_branch}", "-f", "per_page=100",
    )["workflow_runs"]
    matching = []
    for run in runs:
        prefix = "Live eval "
        if run["display_title"].startswith(prefix):
            tested = run["display_title"][len(prefix):]
            if revision_matches(tested, head):
                matching.append((run, tested))
    require(bool(matching), "No protected live evaluation has been dispatched for this revision.")
    latest, tested = max(matching, key=lambda pair: (pair[0]["created_at"], pair[0]["id"]))
    require(latest["conclusion"] == "success", "The latest protected evaluation is incomplete or failed.")
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run(
            ["gh", "run", "download", str(latest["id"]), "--repo", repo,
             "--name", f"live-eval-{tested}", "--dir", directory], check=True,
        )
        report_path = Path(directory) / "local.json"
        require(read_json(report_path).get("identity", {}).get("revision") == tested,
                "The artifact revision differs from the protected dispatch.")
        enforce(paths, report_path, head, baseline, forced=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--revision")
    parser.add_argument("--paths", type=Path)
    parser.add_argument("--baseline", type=Path, default=Path("eval/baseline.json"))
    parser.add_argument("--github-pr", type=int)
    args = parser.parse_args()
    try:
        revision = args.revision or git("rev-parse", "HEAD").decode().strip()
        require(bool(re.fullmatch(r"[0-9a-f]{40}", revision)), "Use the complete Git revision.")
        if args.github_pr:
            github_check(os.environ["GITHUB_REPOSITORY"], os.environ["DEFAULT_BRANCH"],
                         args.github_pr, revision, args.baseline)
        else:
            require(args.report is not None, "Specify a report path.")
            paths = args.paths.read_text(encoding="utf-8").splitlines() if args.paths else None
            enforce(paths, args.report, revision, args.baseline)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        print(f"Evaluation gate failed. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
