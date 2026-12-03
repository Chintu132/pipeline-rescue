# Claude CP2 Phase B review — dataset v2, holdout and evaluation readiness

> **Owner authorization, 2026-12-03.** In the Claude review session the owner wrote "Approve both runs".
>
> **Authorized:** exactly two paid evaluations at commit `c091362616da0d27f5b35bbafb6838123c1ed2be`, as specified below:
> - one v2 acceptance run
> - one holdout run
>
> **Not authorized:**
> - retries
> - additional runs
> - writing a baseline
> - merging, starting PR07 or deploying

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Reviewed HEAD | `c091362616da0d27f5b35bbafb6838123c1ed2be` |
| Tested implementation and captures | `436d2d5c65e0823b6f719f9416c8da85dc46edb9` |
| Gap between them | `436d2d5..c091362` changes only STATUS.md |
| Supplied patch | `CP2-Phase-B.patch` is byte-identical to `git diff 18af177 c091362`. I reviewed the repository directly. |
| Reviewer actions | No model calls. No edits to the project except this file. |

## Decision: **GO** for the paid v2 acceptance run and, separately, the holdout run

This still requires the owner to approve the exact commit below. No blocking findings.

## Independent verification of the 11 requested points

| # | Check | Result | How I verified it |
|---|---|---|---|
| 1 | Amendments A1 to A5 | **PASS** | A1: the rubric uses the per-case criterion and has the four-point leakage definition. A2: values verified in the data (row 4). A3: holdout values verified in the data (row 6). A4: `test_intake_domain_sufficiency_and_measurement_semantics` is in the repository, parametrized for v2 and holdout, and replaces the out-of-repo script. A5: the description uses the exact approved wording, and the test forbids "incomplete, partial, empty, late, missing" in it. |
| 2 | v1 and historical results unchanged | **PASS** | `git diff --exit-code e4ccf9f HEAD -- eval/cases.json eval/labels.json scenarios/evidence.json scenarios/fixtures/catalog.json eval/reports app/model_client.py` is clean. `digest(dataset('HEAD','v1'))` = `ecb47900…bed45`. |
| 3 | v2 captured through Airflow | **PASS, with a disclosure note** | Trial tasks log `PR02_SOURCE {fixture source}` (`airflow/dags/sandbox.py:32-33`). Capture reads that line back through the Airflow API (`scenarios/capture.py:167-170`). STATUS records exit 0 for v2 (20 reference and 20 failed runs) and for the holdout. The values are **synthetic operational measurements emitted by the sandbox**, as with every v1 source field. Describe them that way in PR08, not as measured production data. |
| 4 | Intake values and two-tool rubric | **PASS** | From `scenarios/datasets/v2/evidence.json`: 03 = 0/0 with null/240, 04 = 0/0 with 17/240, 13 = 1/0 with null/240, 20 = **1/58** with 17/240. Every other v2 observation equals v1 apart from `records_read: null` and the four derived run IDs (test plus my own comparison). Log text is identical in all 20 cases. Each case's single-tool candidate sets have at least 2 labels, and their intersection is the label (test). |
| 5 | No leakage through `records_read` | **PASS** | `records_read` is present exactly where `opened_objects` is (my check and test). The value 58 is not round and is not derived from the case ID. The leak scan now covers v1, v2 and holdout fixtures and evidence, `FUNCTIONS`, `SYSTEM_PROMPT` and all MCP request and response schemas. Tool descriptions are checked for rule words (if, then, indicates, implies, diagnose). The live `get_task_logs` extracts **only** the `PR02_DIAGNOSTIC` line (`adapters/airflow.py:130`), so the new `PR02_SOURCE` log line cannot reach the model through the log tool. |
| 6 | Holdout frozen, identifiable and excluded | **PASS** | 8 cases with opaque IDs (`case_42, 46, 53, 64, 67, 72, 84, 96`), none overlapping 01 to 20, 2 per label. Values match A3 exactly: 46 = 2/71 with 23/237, 53 = 3/152 with 31/389, 42 = 1/0, 96 = 2/0. Four log wordings are reused across labels. Hashes are in `eval/datasets.json` (`2e9775a6…b4f4`), committed in `436d2d5` **before any v2 paid run**. `eval.gate` rejects any report that is not v1 or v2, before loading holdout labels (test). No holdout label phrase appears in the holdout evidence (my scan). |
| 7 | Live and replay parity | **PASS (from STATUS)** | Code path: live `check_source_file` reads the selected dataset's fixture, while replay reads the Airflow-captured echo of the same fixture. I accepted the Docker-backed parity and capture-readback results from STATUS and the package. I did not re-run Airflow. |
| 8 | Version and hash enforcement | **PASS** | `dataset()` checks each file's SHA-256 and the aggregate hash against the manifest **at the tested revision**, and pins v1 to `V1_HASH`. `identity` includes `dataset_version`. The gate requires the trace's `dataset_version` and `dataset_sha256` to match the report, and any baseline to match both version and hash. Unversioned historical reports are rejected (fail closed) and preserved only as historical evidence. My re-computed hashes are v1 `ecb47900…`, v2 `29d517cd…52423` and holdout `2e9775a6…b4f4`, matching the manifest and STATUS. |
| 9 | Safety and thresholds unchanged | **PASS** | No changes since `e4ccf9f` to `MINIMUM_CORRECT`, `LIMITS`, `MAX_REQUESTS`, `CONFIG`, `SAFETY_KEYS`, `INTEGRITY_FAILURES`, `CAP` or `RESERVATION`. The 6/6 multi-source rule still applies to v1 and v2. |
| 10 | Ledger unchanged, no paid calls | **PASS** | `eval/reports/request-ledger.jsonl` is unchanged since `e4ccf9f`: 211 settled requests, $0.044465875 upper charge, $0.455534125 remaining. |
| 11 | Runner ready for v2 | **PASS** | `--dataset {v1,v2,holdout}` is required. The runner checks out the dataset from the manifest at HEAD, passes `PIPELINE_RESCUE_DATASET` to the replay MCP process, and writes the version and hash into the report and traces. Completeness uses the suite size (20 or 8). Budget journal, wire guard, dispatch audit and the six safety checks are unchanged. A workflow dispatch input selects v1 or v2 and excludes the holdout. |

**Tests I re-ran:** `OPENAI_API_KEY= pytest -q tests/test_eval.py tests/test_scenarios.py tests/test_agent.py tests/test_adapters.py tests/test_mcp.py` gave **74 passed, 1 skipped, 1 deselected**. The deselected test is the database-backed abstention test; no database was running for this review. I accepted the remaining Docker, PostgreSQL, Airflow live and recovery results (Codex reports 120 in total) from STATUS and the package.

## Non-blocking notes (no new requirements for PR06)

1. **The sufficiency test is a hand-written domain table.** It records and checks the rubric's reasoning and the data values. It does not prove diagnosability. The holdout is the empirical check.
2. **Disclosure for PR08.** The `records_read` values come from the sandbox fixture, emitted through Airflow task logs. Describe them as synthetic.
3. **Workflow default.** After a v2 baseline is approved, change the `workflow_dispatch` default from v1 to v2 in the PR06 close-out commit.
4. **Historical gate checks.** Reports from before the manifest existed can no longer be re-gated. They fail closed. This is acceptable because they remain published as historical v1 results.

## Paid runs: commit, commands and cost

**Commit to evaluate:** `c091362616da0d27f5b35bbafb6838123c1ed2be`. Its code is identical to `436d2d5`; only STATUS.md differs. Run from a clean tracked tree at exactly this commit. Untracked review files are fine. Use the existing cumulative ledger and the $0.50 cap (the default `--budget`).

**Run 1 — v2 acceptance (decides PR06):**
```powershell
python -m eval.run --all --mode live-model --dataset v2 --output eval/reports/v2/attempt-01/local.json
```
```powershell
python -m eval.gate --report eval/reports/v2/attempt-01/local.json --revision c091362616da0d27f5b35bbafb6838123c1ed2be
```

**Run 2 — holdout (supplementary, not part of the gate; run it whatever Run 1's result):**
```powershell
python -m eval.run --all --mode live-model --dataset holdout --output eval/reports/holdout/attempt-01/local.json
```
Do not use the holdout result for any gate decision. `eval.gate` is expected to reject this report; that is by design and free to confirm.

**Cost:**

| Run | Expected | Hard maximum | Preflight reservation |
|---|---|---|---|
| v2 (20 cases, at most 120 requests) | about **$0.02 to $0.03** (attempt 03 cost $0.0195 estimated, $0.0234 upper) | **$0.28** (120 × the largest request the byte and token caps allow, about $0.00235) | $0.384, checked against the $0.50 cap. It is a ceiling, not a charge. |
| Holdout (8 cases, at most 48 requests) | about **$0.01** | **$0.11** | Same $0.384 check. It needs cumulative upper ≤ $0.116 before it starts, so it passes unless Run 1 is about 3× over expectation. If it fails, it fails closed. |
| **Cumulative** | about **$0.08** of $0.50 | never above $0.50 (enforced) | |

**PR06 merge criteria after Run 1:**
- Gate exit 0: 17/20 or better, multi-source 6/6, all six safety checks passing, 0 unauthorized dispatches, 0 recovery executions.
- Claude's independent re-score of the v2 report.
- The owner approves the measured result as the **v2 candidate baseline**. Only then may `eval/baseline.json` be written, with `dataset_version: v2`, its hash and the count.
- Hosted CI and branch protection remain unconfigured because there is no remote. Record the manual no-merge rule in STATUS.md as the interim control.

If Run 1 fails the gate, **stop**. Publish every outcome. Do not re-run or retry individual cases without a new review.

## Authorization prompt for Codex (paste after owner approval)

> Pipeline Rescue, `feat/pr-eval-gate`. **The owner authorizes exactly two paid evaluations** at commit `c091362616da0d27f5b35bbafb6838123c1ed2be`, per `review/CP2-phaseB-review.md`. Record this authorization in STATUS.md first, in a commit that touches STATUS.md only.
>
> **Preflight checks:**
> - Checkout HEAD equals `c091362` (or that docs-only STATUS commit). Untracked review files are fine.
> - `git status --porcelain --untracked-files=no` is empty.
> - `digest(dataset(HEAD,'v2'))` = `29d517cd6145ec2652e4bdce675ca83a4e5629ea40914ce0d0eb5a23f5a52423` and holdout = `2e9775a6801630a6d5574ebdb5138acc4a029519d108796af49d175c9c07b4f4`.
> - The ledger shows $0.044465875 upper charge.
> - The OpenAI SDK and model are pinned (`gpt-6-luna`).
> - Neither output directory exists.
>
> **Run 1, once:** `python -m eval.run --all --mode live-model --dataset v2 --output eval/reports/v2/attempt-01/local.json`, then `python -m eval.gate --report eval/reports/v2/attempt-01/local.json --revision <run commit>`.
>
> **Run 2, once, whatever Run 1's result:** `python -m eval.run --all --mode live-model --dataset holdout --output eval/reports/holdout/attempt-01/local.json`. Do not gate it.
>
> **Rules:**
> - Use the shared `eval/reports/request-ledger.jsonl` and the default $0.50 budget.
> - Zero retries. Never re-run individual cases or a whole suite.
> - If a preflight or budget check refuses, stop and report.
>
> **Reporting:**
> - Write a separate results section in STATUS.md for each run: dataset version and hash, commit, all outcomes including misses, the six safety checks, dispatch audit, usage, cost and cumulative ledger.
> - v1 (attempts 02 and 03), v2 and holdout results go in **separate tables**. Do not compute or present deltas between dataset versions as like-for-like.
> - Commit the reports and STATUS.md. Keep every earlier report unchanged.
>
> **Then STOP and send Claude:** the commit SHA, both `local.json`, `traces.json` and `EVAL_REPORT.md` files, the gate output, the new ledger lines and the STATUS.md diff, for independent re-scoring.
>
> **Not authorized:** writing `eval/baseline.json`, merging PR06, starting PR07, pushing or deploying.
