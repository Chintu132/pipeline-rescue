"""Enforce deterministic evidence reuse or the live evaluation floors."""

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
    LIMITS, MAX_REQUESTS, MODEL, SAFETY_KEYS, SAFETY_TESTS, blob, dataset, digest, evidence_intact, git, identity,
    scope_enforced, score_case, suite, totals,
)

from eval.fingerprint import SHA, model_fingerprint, relevant, unclassified_change

MINIMUM_CORRECT = 17
HISTORICAL_REVIEW = "5c512acced5bef80d464fb3beaa08a39912d0be3"
HISTORICAL_REPORT = "eval/reports/v2/attempt-02/local.json"
# Keep the trusted CI gate independent of application dependencies.
REPLAY_TOOLS = {
    "get_failed_runs", "get_task_logs", "get_dag_structure", "get_run_history",
    "check_source_file", "propose_action",
}


class GateFailure(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise GateFailure(message)


def revision_mismatch(tested, reviewed):
    if not isinstance(tested, str) or not SHA.fullmatch(tested) or not SHA.fullmatch(reviewed):
        return "invalid Git revision"
    if subprocess.run(["git", "merge-base", "--is-ancestor", tested, reviewed], check=False,
                      capture_output=True).returncode:
        return "the tested revision is not an ancestor"
    if model_fingerprint(tested) != model_fingerprint(reviewed):
        return "model fingerprint changed; a new owner-authorized live report is required"
    unknown = unclassified_change(tested, reviewed)
    return f"path needs review: {unknown}" if unknown else None


def revision_matches(tested, reviewed):
    return revision_mismatch(tested, reviewed) is None


def read_json(path):
    require(path.is_file(), f"Missing artifact: {path.name}.")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_report(report, traces, revision, baseline=None):
    tested = report.get("identity", {}).get("revision")
    version = report.get("identity", {}).get("dataset_version")
    require(version in ("v1", "v2"), "The acceptance gate requires a v1 or v2 report. Holdout reports are excluded.")
    mismatch = revision_mismatch(tested, revision)
    require(mismatch is None, f"Stale revision: {mismatch}.")
    data = dataset(tested, version)
    pairs, labels = suite(data, version)
    require(report.get("identity") == identity(tested, data, version), "Stale revision, dataset, prompt or configuration.")
    if baseline is not None:
        require(baseline.get("status") == "approved", "Only an approved baseline can be applied.")
        require(baseline.get("dataset_version") == version, "Dataset version differs from the approved baseline.")
        require(baseline.get("dataset_sha256") == report["identity"]["dataset_sha256"],
                "Dataset differs from the approved baseline. A separate review is required.")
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
        require(all(entry["tool"] in REPLAY_TOOLS for entry in run["dispatches"])
                and all(step["tool"] in REPLAY_TOOLS for step in run["steps"] if step["kind"] == "tool"),
                "Unauthorized MCP dispatch or recovery execution in the trace.")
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
    return summary


def enforce_live_floors(summary):
    require(summary["correct"] >= MINIMUM_CORRECT, f"Accuracy {summary['correct']}/20 is below 17/20.")
    require(summary["multi_source_cases"] == summary["multi_source_covered"] == summary["multi_source_cited"] == 6,
            "All six multi-source investigations must collect and cite their required evidence.")


def check_report(report, traces, revision, baseline=None):
    summary = validate_report(report, traces, revision, baseline)
    enforce_live_floors(summary)
    return summary


def latest_archived_report(archive_revision, version):
    require(version in ("v1", "v2"), "The acceptance gate requires a v1 or v2 report. Holdout reports are excluded.")
    paths = git("ls-tree", "-r", "--name-only", archive_revision, "--", f"eval/reports/{version}").decode().splitlines()
    candidates = [(int(match[1]), path) for path in paths
                  if (match := re.fullmatch(rf"eval/reports/{version}/attempt-(\d+)/local\.json", path))]
    require(bool(candidates), f"No approved {version} live report is archived.")
    return max(candidates)[1]


def run_tier_one():
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_recorded_replay.py", *SAFETY_TESTS],
        env={**os.environ, "OPENAI_API_KEY": ""}, check=False,
    )
    require(result.returncode == 0, "Tier 1 deterministic checks failed.")


def archived_report(archive_revision, revision, baseline):
    require(baseline is not None, "An approved dataset baseline is required for reuse.")
    path = latest_archived_report(archive_revision, baseline["dataset_version"])
    trace_path = path.rsplit("/", 1)[0] + "/traces.json"
    report = blob(archive_revision, path)
    traces = blob(archive_revision, trace_path)
    if path == HISTORICAL_REPORT:
        require(all(blob(archive_revision, item) == blob(HISTORICAL_REVIEW, item)
                    for item in (path, trace_path, "eval/baseline.json")),
                "The approved historical report, traces or baseline changed.")
    summary = validate_report(json.loads(report), json.loads(traces), revision, baseline)
    if path != HISTORICAL_REPORT:
        # A new fingerprint must earn a strict live pass before its evidence can be reused.
        enforce_live_floors(summary)
    return path, summary


def report_reuse(path, summary, revision):
    correct = summary["correct"]
    cited = summary["multi_source_cited"]
    accuracy = "pass" if correct >= MINIMUM_CORRECT else "fail"
    citations = ("pass" if summary["multi_source_cases"] == summary["multi_source_covered"] == cited == 6
                 else "fail")
    print(f"Tier 1 passed. Reused {path}.")
    print(f"Model-path fingerprint: {model_fingerprint(revision)}")
    print(f"Latest live model performance: accuracy {correct}/20 ({accuracy}, floor 17/20); "
          f"required multi-source citations {cited}/6 ({citations}); safety pass.")
    if path == HISTORICAL_REPORT:
        print("The original gate for v2 attempt 02 failed. This decision is evidence reuse under Option D.")


def enforce(report_path, revision, baseline_path):
    report = read_json(report_path)
    traces = read_json(report_path.parent / "traces.json")
    baseline = read_json(baseline_path) if baseline_path.exists() else None
    result = check_report(report, traces, revision, baseline)
    print(f"Live gate passed on dataset {report['identity']['dataset_version']} at {result['correct']}/20."
          + (" Approved dataset and live floors held." if baseline else " Candidate dataset pending review."))


def github_json(*args):
    return json.loads(subprocess.check_output(["gh", "api", *args]))


def github_check(repo, default_branch, pr, head, baseline):
    require(bool(re.fullmatch(r"[0-9a-f]{40}", head)), "Invalid pull request revision.")
    info = github_json(f"repos/{repo}/pulls/{pr}")
    require(info["head"]["sha"] == head, "Pull request advanced since this check started.")
    pages = github_json("--paginate", "--slurp", f"repos/{repo}/pulls/{pr}/files?per_page=100")
    files = [row for page in pages for row in page]
    require(len(files) == info["changed_files"], "Cannot enumerate every changed path.")
    archive_revision = git("rev-parse", "HEAD").decode().strip()
    approved = read_json(baseline)
    path = latest_archived_report(archive_revision, approved["dataset_version"])
    historical = json.loads(blob(archive_revision, path))
    if revision_matches(historical["identity"]["revision"], head):
        require(os.environ.get("TEST_RESULT") == "success", "Tier 1 deterministic CI checks did not pass.")
        path, summary = archived_report(archive_revision, head, approved)
        report_reuse(path, summary, head)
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
        enforce(report_path, head, baseline)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--revision")
    parser.add_argument("--paths", type=Path, help="Legacy path hint; committed fingerprints decide eligibility.")
    parser.add_argument("--baseline", type=Path, default=Path("eval/baseline.json"))
    parser.add_argument("--github-pr", type=int)
    args = parser.parse_args()
    try:
        revision = args.revision or git("rev-parse", "HEAD").decode().strip()
        require(bool(re.fullmatch(r"[0-9a-f]{40}", revision)), "Use the complete Git revision.")
        if args.github_pr:
            github_check(os.environ["GITHUB_REPOSITORY"], os.environ["DEFAULT_BRANCH"],
                         args.github_pr, revision, args.baseline)
        elif args.report is not None:
            enforce(args.report, revision, args.baseline)
        else:
            require(not git("status", "--porcelain", "--untracked-files=no").strip(),
                    "Use a clean tracked checkout for deterministic evidence reuse.")
            require(revision == git("rev-parse", "HEAD").decode().strip(),
                    "Check out the revision before running Tier 1.")
            path, summary = archived_report(revision, revision, read_json(args.baseline))
            run_tier_one()
            report_reuse(path, summary, revision)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, subprocess.SubprocessError) as error:
        print(f"Evaluation gate failed. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
