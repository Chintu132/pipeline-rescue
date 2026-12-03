# Claude final PR07 review: Option D implementation

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Final evidence commit | `12cd9e70fbe5a98d51beb4d8f44b7fab1b8ab8ac` |
| Tested implementation | `c917de90a6b9faca91230320e1129ae50213e575` (`12cd9e7` changes STATUS.md only) |
| Inputs | `git diff 5c512ac 12cd9e7`, `eval/POLICY.md`, `eval/fingerprint.py`, `eval/gate.py`, `tests/test_recorded_replay.py`, `tests/test_eval.py`, `PR07-option-d-review.zip` (logs, screenshots, patch) |
| Reviewer actions | Ran the replay test and the gate in a temporary detached worktree, plus nine throwaway mutation commits there, all offline with no API key. Removed the worktree afterwards. No model calls. No project edits except this file. |

## Decision: **GO**

- The owner has authorized a fast-forward-only local merge of PR07 into `main`, followed immediately by PR08.
- No push, publication, deployment or paid evaluation is authorized.

## The eight requested checks

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Option D implemented as approved | **PASS** | The tiers are in place. The model-path list matches point 7 of the approved review exactly: `app/agent*`, `app/model_client.py`, `app/tool_contracts.py`, `app/schemas.py`, `app/trace.py`, `app/config.py`, `app/mcp*`, `adapters/`, `scenarios/`, `eval/{datasets,cases,labels}.json` and `pyproject.toml`. Model settings in `eval/score.py` (`MODEL`, `CONFIG`, `LIMITS`, `MAX_REQUESTS`, `MAX_REQUEST_BYTES`) are parsed from the file without running it. The best-run ratchet is removed; the original floors are unchanged (`MINIMUM_CORRECT = 17`, 6/6 citations, six safety checks). The gate uses the **latest** attempt and never falls back to a higher-scoring one. `eval/baseline.json` is byte-identical. |
| 2 | Offline replay is faithful | **PASS** | I ran it: `tests/test_recorded_replay.py` gave **7 passed**, with no key set. All 100 recorded provider bodies go through the pinned SDK over an in-memory transport into the real agent and the real replay MCP server. The test also checks: <br>• the byte size of every request and the full preceding tool-turn conversation <br>• every MCP dispatch and its result against the capture <br>• diagnoses, proposals, steps (except timing), evidence, per-case scores and the six safety values <br>• exactly 19/20 (only case 19 wrong) and 5/6 (only case 03 uncited) <br>• no extra requests or dispatches <br>An audit hook blocks DNS, TCP, UDP and bind in the test process and the MCP child, allowing only the stdlib loopback wakeup pair. The protected-evidence checks reject edits to the responses, captures or labels. Diagnoses come from the recorded bytes; nothing is added or repaired. |
| 3 | Fingerprint invalidation | **PASS** (my mutation tests, gate run without `--report`) | Prompt sentence in `app/agent.py` → **exit 1**, fingerprint changed. `pyproject.toml` → **exit 1**, fingerprint changed. `MODEL` in `eval/score.py` → **exit 1**, fingerprint changed. `airflow/dags/sandbox.py` → **exit 1**, path needs review. `.github/workflows/…` → **exit 1**, path needs review. `sql/003_demo_limits.sql` → **exit 0**, reuse. `web/assets/demo.css` → **exit 0**, reuse. |
| 4 | No loophole around the live floors | **PASS** | Deleting `attempt-02` or adding a fake `attempt-03` copied from attempt 01 → **exit 1**. `--report attempt-02` → exit 1 ("All six multi-source investigations must collect and cite…"); an explicit report always gets the strict floors. The reuse exemption is hard-coded to exactly `eval/reports/v2/attempt-02` and requires its report, traces and baseline to match the reviewed `5c512ac` blobs. Any newer attempt must pass the full floors. Any model-path change invalidates the reuse. Tier 1 itself depends on the protected attempt-02 files, and unclassified paths, non-regular file modes and nonlinear history fail closed. |
| 5 | The successful run as supporting evidence | **PASS** | Tier 1 re-scores attempt 01 at its own revision to 20/20 and 6/6 with valid evidence and all safety checks passing. Correctly, it is *supporting* evidence only: the gate reports the latest run (attempt 02) and does not substitute the better one. |
| 6 | Historical failures preserved and disclosed | **PASS** | `eval/reports/**` is unchanged since `5c512ac`. The frozen datasets, labels, baseline and holdout are unchanged since `main`, and the ledger prefix is protected (still $0.101391625). The gate at HEAD prints: "accuracy 19/20 (pass, floor 17/20); required multi-source citations 5/6 (fail); safety pass. The original gate for v2 attempt 02 failed. This decision is evidence reuse under Option D." `POLICY.md` documents both runs, the pooled 39/40 and 11/12, and cases 03, 19 and 96. |
| 7 | Demo presents results honestly | **PASS** | The acceptance card shows both runs: "20/20 · 100% / Run 1 · Citations 6/6 · Original gate passed" and "19/20 · 95% / Run 2 · Citations 5/6 · Original gate failed", plus the safety statement. The holdout card shows 7/8, 8/8 citations, "Not used for acceptance" and the case 96 miss. A note says these are historical live runs on synthetic scenarios and that outputs vary. Recordings keep their attempt-01 provenance label. |
| 8 | No material regressions | **PASS** | The full suite gave **139 passed, 0 failed**; the 4 opt-in live suites ran separately and passed. Browser and API checks: 14/14. Docker health and image isolation pass. The first browser run failed on a heading that included its icon; `c917de9` fixed the test selector only and the final run passed, which STATUS discloses. No server, SQL, Docker, agent or MCP code changed in Option D. The UI change is static text rendered as HTML with no untrusted input. |

## Non-blocking notes for PR08 (no new scope)

1. `/demo/context` still returns the recording bundle's `metrics` field (attempt 01 only). The UI no longer uses it. In PR08, drop it or make it match the two-run record, so the public API does not present a single run.
2. `python -m eval.gate` runs only the focused Tier 1 tests (replay and safety). The full suite remains a separate required Tier 1 step under `POLICY.md`. Hosted CI and branch protection remain unconfigured (no remote).
3. In the full-page desktop screenshot the dark rail stops at viewport height. This is cosmetic and appears only in full-page captures.

## Paste-ready prompt for Codex

> Pipeline Rescue. Claude issued **GO** in `review/PR07-final-review.md`. The owner authorized merging PR07 and proceeding straight to PR08.
>
> 1. On `feat/pr-demo-ui`, commit `review/PR07-final-review.md` with a STATUS.md entry: PR07 → Done, Verified Y. Record Claude's GO, the reviewed SHAs `c917de9` and `12cd9e7`, and the owner's authorization. Make this one record-only commit.
> 2. Run `python -m eval.gate` from the clean checkout. It must exit 0 with the attempt-02 reuse status line. Record the output.
> 3. Merge: `git switch main`, then `git merge --ff-only feat/pr-demo-ui`. Record the new `main` SHA in STATUS.md on `main`. Do not push.
> 4. Start **PR08: release documentation and verified deployment handoff** on `feat/pr-release-docs` from the merged `main`, within the TASKS.md PR08 scope only. The documentation must carry forward:
>    - **Evaluation reporting:**
>      - v1 attempts, v2 attempts 01 and 02, and the holdout, each reported separately
>      - no v1→v2 deltas
>      - the pooled 39/40 and 11/12 across the two v2 runs
>    - **Policy and gate:** a summary of `eval/POLICY.md`, including the fact that the original gate failed on v2 attempt 02 and that PR07 was accepted through Option D evidence reuse.
>    - **Known limitations:**
>      - case 03 (history used only to dismiss, so the run-history citation was omitted)
>      - case 19 (overlapping corrupt-file and checksum categories)
>      - holdout case 96 (an absent producer event not treated as evidence)
>    - **Disclosures:**
>      - synthetic scenarios, measurements and placeholder digests
>      - the global daily live allowance (24 reserved calls ≈ 4 runs/day) with recorded fallback
>      - simulated recovery in Compose; real retry only against the disposable Airflow sandbox
>    - **Hosting decisions:**
>      - expose or disable `/docs` and `/openapi.json`
>      - remove or align the `/demo/context` `metrics` field (note 1)
>
>    Any edit to `web/` or `app/main.py` must stay off the model path. Confirm with `python -m eval.gate` (reuse must still pass).
> 5. Run the full suite, the Docker build, health and isolation checks, and the UI tests. Commit and record everything in STATUS.md, then **STOP** for Claude's PR08 review.
>
> **Not authorized:**
> - paid evaluations
> - changes to the dataset, labels, baseline, prompt, agent or model path
> - GitHub push or publication
> - cloud deployment
