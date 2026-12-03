# Claude PR07 remediation review (R1–R4)

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Branch HEAD | `a77ec58c6aac7b316f23021d7825efd977c75fc9` |
| Tested implementation | `84f3de64862cfd4a9973802cf5cfdd57e140a7f3` (`a77ec58` changes STATUS.md only) |
| Inputs | `git diff 03ccb96 a77ec58`, `PR07-remediation-review.zip` (patch, STATUS, `EVALUATION-APPROVAL.md`, command logs, recovery outcome, screenshots), running app at 375 px |
| Reviewer actions | No model calls. No project edits except this file. |

## Decision: **GO.** One v2 evaluation is now authorized under the owner's conditional approval

## R1–R4 verification

| Fix | Result | Evidence |
|---|---|---|
| R1: gate CLI test isolation | **PASS** | The existing test keeps both assertions (complete → 0, partial → 1) and now passes an explicit absent `--baseline`. A new parametrized `test_cli_enforces_approved_v2_baseline` writes a temporary approved v2 baseline with the real v2 digest and checks: v2 20/20 → exit 0 with "Approved baseline held"; v1 → exit 1 with "Dataset version differs"; v2 19/20 → exit 1 with "Accuracy regressed against the approved 20/20 baseline". `eval/gate.py` and `eval/baseline.json` are unchanged. Coverage increased; nothing was weakened. |
| R2: mobile run list | **PASS** | On the running app at 375 px the list is 325 px tall and shows **5** runs fully, with no horizontal overflow. Choosing a run on a narrow screen scrolls the incident heading into view. The browser test asserts at least 3 visible runs, the heading in the viewport and `scrollWidth` 390. Desktop is unchanged (asserts `scrollWidth` 1440). |
| R3: provider and network fallback | **PASS** | `api()` maps fetch failures to `network_unavailable` and parses error bodies safely. `investigate()` falls back on any 502, 503 or 504, on cap codes and on network failure. A new parametrized browser test covers two cases. **Provider fails (503 `model_unavailable`):** the recording is shown with its provenance, no approve button appears, exactly one run is counted and 6 × $0.0032 stays reserved. **Network aborted:** the recording is shown and nothing is reserved. |
| R4: evaluation wording | **PASS** | Live page: "Dataset v2 · 6/6 required multi-source citations" and "Not used for acceptance · 1 miss: empty extract diagnosed as partial delivery". No v1 figures or deltas. |

## Regression check

- **Changes are scoped.** Since `03ccb96` the remediation touches only `tests/test_eval.py`, `tests/test_ui.py`, `web/assets/demo.{css,js}`, `web/index.html`, STATUS.md and the review file. `git diff --exit-code main` is clean for `app/agent.py`, `app/model_client.py`, `scenarios`, `eval/*.py`, `eval/*.json` and `eval/reports`. No server code, SQL, Docker or recordings changed.
- **Full suite:** 127 passed, 0 failed. The 4 skips are only the opt-in live suites, run separately:
  - `airflow_live`: 2 passed
  - `PR03_LIVE` `test_mcp.py`: 9 passed, including live and replay parity
  - `test_recovery_live`: 1 passed. A real Airflow retry ran once after human approval, and the actual failed outcome was recorded.
- **Browser and hosted:** 14 passed. The image-isolation check and `/health` pass.
- **Gate:** the old v2 report is stale for this code, as expected. The relevant paths are `sql/003_demo_limits.sql` and `tests/test_eval.py`. A fresh run is required.
- **Ledger and frozen data:**
  - ledger upper $0.077501875, unchanged
  - v2 hash `29d517cd…52423`
  - `attempt-02` absent
  - with the $0.384 reservation, headroom under $0.50 is $0.038498125

## Authorized v2 evaluation (owner conditional approval, activated by this GO)

**Code under evaluation:** `84f3de64862cfd4a9973802cf5cfdd57e140a7f3`.
- Run from `feat/pr-demo-ui` at `a77ec58` or at a later commit that adds only `review/*.md` or STATUS.md (for example, committing this review).
- Preflight must show `git diff --exit-code 84f3de6 HEAD -- . ':(exclude)STATUS.md' ':(exclude)review'` empty and `git status --porcelain --untracked-files=no` empty.

**Budget:**
- Runner preflight reservation is **$0.384** against the enforced **$0.50** cumulative cap. Current cumulative upper charge is $0.077501875, so headroom after the reservation is $0.038498125.
- Expected cost is $0.02–$0.03. The hard maximum is about $0.28.
- Afterwards roughly $0.40 remains, which is enough for at most one further run if ever separately authorized.

## Paste-ready prompt for Codex

> Pipeline Rescue, `feat/pr-demo-ui`. Claude issued **GO** in `review/PR07-remediation-review.md`. The owner's conditional authorization for **exactly one** v2 acceptance evaluation is now active.
>
> 1. Commit `review/PR07-remediation-review.md` plus a STATUS.md authorization entry, quoting the owner's words, in one record-only commit.
> 2. **Preflight, then stop on any failure:**
>    - `git diff --exit-code 84f3de64862cfd4a9973802cf5cfdd57e140a7f3 HEAD -- . ':(exclude)STATUS.md' ':(exclude)review'` is empty and the tracked tree is clean.
>    - v2 digest `29d517cd6145ec2652e4bdce675ca83a4e5629ea40914ce0d0eb5a23f5a52423`.
>    - `gpt-6-luna`, `reasoning_effort="none"`, SDK and pricing as pinned.
>    - Ledger upper $0.077501875.
>    - `eval/reports/v2/attempt-02/` absent.
> 3. **Run once,** through the attempt-03 capture wrapper so raw provider bodies and MCP results are retained:
>    `python -m eval.run --all --mode live-model --dataset v2 --output eval/reports/v2/attempt-02/local.json`
>    then `python -m eval.gate --report eval/reports/v2/attempt-02/local.json --revision <run HEAD>`.
>    Use the shared ledger and default $0.50 budget. Zero retries, no per-case re-runs, no holdout.
> 4. **Pass:** gate exit 0 with "Approved baseline held". That means 20/20, valid evidence, 6/6 multi-source citations, all six safety checks, 0 unauthorized dispatches and 0 recovery executions.
> 5. **Whatever the result:**
>    - Commit the report, traces, captures and ledger lines.
>    - Record a separate "v2 attempt-02 (PR07)" results section in STATUS.md: misses, usage, cost, cumulative ledger and gate output.
>    - **STOP** and send Claude the SHA, `local.json`, `traces.json`, `EVAL_REPORT.md`, raw captures, gate output and new ledger lines for re-scoring.
> 6. **If the gate fails** (including 19/20) or any preflight or budget check refuses: stop and report. **Do not re-run.**
>
> **Not authorized yet:** merging (it follows Claude's re-score), PR08, push, GitHub publication or deployment.

## After Claude's re-score confirms a pass (owner pre-approved this step)

> Merge PR07 locally: `git switch main`, then `git merge --ff-only feat/pr-demo-ui`. Record the new `main` SHA in STATUS.md. Then start PR08 on `feat/pr-release-docs` from the merged `main`, following the TASKS.md PR08 scope. PR08 must carry forward:
> - separate v1, v2 and holdout reporting
> - the case 96 limitation
> - the synthetic-data disclosure
> - the global daily-allowance note
> - the `/docs` hosting decision
>
> Do not push, publish or deploy without separate owner approval.
