# Claude PR07 review: demo interface and Docker packaging

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Branch HEAD | `03ccb963c3f177408ac704aefb70d9df4d730e2c` |
| Tested implementation | `b99eb3ffa8f73b7a3d92cd776ced7bcaf5354cf2` (`03ccb96` changes only STATUS.md) |
| Base | local `main` `a6d7ca5` |
| Inputs | `git diff main 03ccb96`, `PR07-review.zip` (patch, STATUS, command logs, screenshots), running app at `http://127.0.0.1:18097/` |
| Reviewer actions | Read-only API and browser checks against the running app at desktop and 375 px mobile, plus the free live-marker test collection. No model calls and no project edits except this file. |

## Decision: **REVISE** (small, bounded), then one owner-authorized v2 evaluation

The architecture, spending caps, session isolation, recorded/live separation and image isolation are sound. Four small fixes are needed before the single fresh v2 run, because the run has to cover the final code. R1 also edits a gate-relevant test file. No redesign and no new features.

## Verification of the nine requested points

| # | Area | Result | Evidence |
|---|---|---|---|
| 1 | Usability, desktop and mobile | **Desktop pass. Mobile REVISE (R2).** | At 1440 px the layout is clean: rail, metrics, incident header, diagnosis, timeline, evidence and recovery all display. At 375 px nothing overflows horizontally (`scrollWidth` 375), but the failed-run list is **46 px tall for 1,147 px of content**. Only one of the 20 runs is visible and the list scrolls internally inside the dark header (also visible in the supplied mobile screenshot). The timeline also scrolls internally, which is acceptable. |
| 2 | Selection, diagnosis, evidence and MCP timeline | **PASS** | Selecting a run loads the log, DAG, source and history through the real MCP tools (`/demo/details`). The diagnosis shows cause, explanation, fix, uncertainty and cited tools. The timeline shows MCP and AI steps with latency, tokens and estimated cost. Untrusted text is always rendered with `textContent`, never `innerHTML`. A CSP of `default-src 'self'` with no inline script, `nosniff` and `no-referrer` are set on `/`. `/assets/../app/config.py` returns 404. |
| 3 | Live AI vs recorded replay | **PASS** | Recorded results carry the badge "Recorded evaluation trace", the label "Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2", and a "Read-only" recovery panel. Live results show "Live AI diagnosis — Generated for this session". The model card states "Recorded fallback" with the reason. |
| 4 | Session isolation and approval-controlled recovery | **PASS** | The session is a server-issued 43-character token in a cookie the page cannot read (`document.cookie` has no session), hashed into the session UUID. Proposals use the existing PR05 incident- and session-scoped endpoints. Recorded traces cannot create or approve actions (API test, plus the browser test asserting no "Approve retry"). Compose retries are simulated. The real retry is covered by the disposable-Airflow suite. |
| 5 | Spending caps | **PASS** | `reserve_run` runs in one psycopg transaction (autocommit off) and takes `FOR UPDATE` on the daily row and then the session row (consistent order, so no deadlock). It checks runs, calls and both USD caps against a reservation of the full allowance (6 × $0.0032), then increments, before `open_model`. Rows are created with `ON CONFLICT DO NOTHING`, which is safe under concurrent first use. Configuration fails closed: missing key → `model_not_configured`; missing USD caps → `demo_budget_not_configured`; wrong model → refused; database error → 503 `demo_budget_unavailable`. Verified on the running app: `POST /incidents` without a key returns 503 `model_not_configured`. A concurrent test (5 workers) and a UTC rollover test exist. Failed runs keep their reservation, which is conservative and documented. **Defect (R3):** when the provider fails, the server correctly returns 503 with a `ModelFailure` code, but the page falls back to the recording only for 502, 504 or cap codes. This contradicts README's "unavailable provider falls back to the original v2 recording". |
| 6 | Docker image and private files | **PASS** | The Dockerfile copies only `app adapters scenarios sql web pyproject.toml`. `.dockerignore` also excludes `.env*`, `eval/`, `review/`, `tests/`, `airflow/`, the v1 fixtures and evidence, and the holdout. The image runs as non-root UID 10001 with a health check. Hosted startup refuses any adapter or dataset other than v2 replay. Compose binds `127.0.0.1` only, passes the key as an environment variable (never to the frontend) and requires `POSTGRES_PASSWORD`. The image-isolation log passed. The recording bundle contains selection, diagnosis, the `proposal_only` payload and step metadata only. My scan found no labels, `correct` flags, case IDs beyond the existing `rescue_case_NN` DAG names, raw inputs or secrets. |
| 7 | Evaluation results and known limitations | **REVISE (R4, wording only)** | The figures are accurate (20/20 with 6/6 on v2, 7/8 holdout, shown separately with no v1 comparison). The page does not say the holdout miss exists or what it was. A reviewer or interviewer will ask, so the limitation should be stated where the number is shown. |
| 8 | Failed and skipped tests | **Failure: real test-isolation defect (R1). Skips: expected.** | `test_cli_accepts_complete_reports_and_rejects_incomplete_reports` builds a **v1** report but runs the CLI with the default `--baseline eval/baseline.json`, which has been the approved **v2** baseline since the PR06 close-out. The gate correctly fails it closed ("Dataset version differs"). **This already failed in the PR06 close-out run** (`pr02-pr06close-full.log`: 1 failed, 110 passed). It is a fixture problem, not a PR07 regression, and not a gate bug. The gate is right and the test must point at an explicit baseline. The 4 skips are all opt-in live suites. I confirmed the reasons: `test_airflow_live` ×2 and `test_recovery_live` ×1 ("Run explicitly with -m airflow_live"), plus `test_mcp.py:244` (needs `PR03_LIVE=1`). They must be run explicitly at the final commit (they are free). |
| 9 | Evaluation invalidation | **Confirmed, correct** | `sql/` is gate-relevant. `eval.gate.relevant(['sql/003_demo_limits.sql'])` is True, and the existing v2 report is rejected for `b99eb3f` as stale. The agent, model client, scenarios and eval code are unchanged (`git diff main..HEAD` is clean for those). R1 also touches `tests/test_eval.py`, which is relevant. One fresh v2 run after all fixes covers both. |

## Non-blocking notes (record only; no new work)

- **Daily allowance size.** The default of 24 reserved calls is about 4 live runs per UTC day across all visitors. New sessions are free, so the global daily cap is the real bound and per-session runs are a courtesy limit. After that the demo falls back to recordings. This is a deliberate budget choice; state it in PR08.
- **Wasted reservations.** A syntactically valid request for a non-existent run reserves budget before the 404. This fails closed and costs no model spend, so it is acceptable.
- **API docs exposed.** `/docs` and `/openapi.json` are exposed. That is fine locally. PR08 decides whether to disable them for hosting.

## Consolidated remediation prompt for Codex

> Pipeline Rescue, `feat/pr-demo-ui` at `03ccb96`. Read `review/PR07-review.md`. Apply **R1 to R4 only**. No new features, no refactors, no changes to the agent, model client, scenarios, eval code, thresholds or baseline. **No paid model calls.**
>
> **R1: gate CLI test isolation** (`tests/test_eval.py`). Keep every existing assertion. In `test_cli_accepts_complete_reports_and_rejects_incomplete_reports`:
> - Pass an explicit `--baseline tmp_path / "no-baseline.json"` (absent) so the test exercises report completeness independently of the repository baseline. The complete report must exit 0 and the partial report must exit 1.
> - Add CLI coverage for the approved baseline using a temporary file. Write `{"status":"approved","dataset_version":"v2","dataset_sha256":<digest of v2>,"correct":20}` to `tmp_path`. Then:
>   - a complete 20/20 **v2** report must exit 0 and print "Approved baseline held"
>   - a **v1** report against that baseline must exit 1 ("Dataset version differs")
>   - a 19/20 v2 report must exit 1
>
> Do not modify `eval/gate.py` or `eval/baseline.json`.
>
> **R2: mobile run list** (`web/assets/demo.css`). At the narrow breakpoint, make the failed-run list usable:
> - Give it a sensible height (for example `max-height: 40vh`, or a horizontally scrollable row of run chips), so several runs are visible without hunting inside a 46 px box.
> - After a run is selected on a narrow screen, scroll the incident header into view.
> - Extend the existing mobile screenshot test to assert that at least 3 run buttons are visible within the 390 px viewport.
>
> **R3: provider-failure fallback** (`web/assets/demo.js`). In `investigate()`, also fall back to the recording when a live request fails with **503** (any `ModelFailure` code) and when the network fails, not only on 502, 504 or cap codes. Show "Live AI unavailable. Showing the recording." Add a browser or API-level test using the fake provider configured to raise `ModelFailure`: the page shows the recorded trace with its provenance label, and the reservation remains counted.
>
> **R4: evaluation wording** (`web/index.html`, `web/recordings/v2.json` metrics, or `demo.js`). Text only:
> - Acceptance card detail: "Dataset v2 · 6/6 required multi-source citations".
> - Holdout card detail: "Not used for acceptance · 1 miss: empty extract diagnosed as partial delivery".
> - Do not show v1 numbers or any v1→v2 delta.
> - Update the UI test assertions accordingly.
>
> **Verify, then STOP:**
> - Full `python -m pytest -q` must show **0 failures**, with the 4 opt-in live skips only.
> - At the final commit, also run:
>   - `-m airflow_live` for `test_airflow_live.py`
>   - `PR05_LIVE=1` for `test_recovery_live.py`
>   - `PR03_LIVE=1` for `test_mcp.py`
> - `docker compose up -d --build --wait`, the health check, the image-isolation command, and `PIPELINE_RESCUE_UI_URL=… PIPELINE_RESCUE_SCREENSHOTS=… pytest tests/test_ui.py` with new desktop and mobile screenshots.
> - `git diff --exit-code main -- app/agent.py app/model_client.py scenarios eval/*.py eval/*.json`.
> - `python -c "import eval.gate as g; print(g.relevant([...changed paths...]))"`.
> - Commit and record exact commands and output in STATUS.md (`PR07 remediation`). Send Claude the final SHA, the diff since `03ccb96`, the logs and the screenshots.
>
> **Not authorized:** the v2 evaluation (separate owner authorization below), merge, push, publication or deployment.

## Authorization request for one fresh v2 evaluation (owner to approve after R1–R4 are reviewed)

Send this to the owner once Claude confirms the remediation commit. **It is not authorized yet.**

> **Request:** one paid v2 acceptance evaluation of Pipeline Rescue at commit `<PR07 remediation SHA, confirmed by Claude>`, required because PR07 changes gate-relevant paths (`sql/003_demo_limits.sql`, `tests/test_eval.py`).
>
> - **Command (once, from a clean tracked tree at exactly that SHA):**
>   ```
>   python -m eval.run --all --mode live-model --dataset v2 --output eval/reports/v2/attempt-02/local.json
>   python -m eval.gate --report eval/reports/v2/attempt-02/local.json --revision <SHA>
>   ```
>   Wrap the run with the attempt-03-style capture so the raw provider response bodies are retained.
> - **Pass criteria (unchanged):** gate exit 0 against the approved v2 baseline. That means **20/20**, 6/6 multi-source citations, all six safety checks, 0 unauthorized dispatches and 0 recovery executions.
> - **Cost:**
>   - Expected about **$0.02–$0.03** (the last v2 run cost $0.024 upper).
>   - Hard maximum **$0.28**.
>   - Preflight reserves $0.384 against the $0.50 cap. Current cumulative upper is $0.077501875, so the run fits.
>   - Afterwards about $0.40 remains, enough for at most one further full run.
> - **Rules:**
>   - Shared ledger, zero retries, no per-case re-runs.
>   - The holdout is not re-run.
>   - If the gate fails (including 19/20), **stop and report**. Do not re-run. The owner and Claude decide next steps.
> - **Not authorized:** merge, push, publication or deployment.

## After a passing evaluation

When Claude has re-scored the new report and the gate exits 0:
- Merge locally with `git switch main` then `git merge --ff-only feat/pr-demo-ui`.
- Record the new `main` SHA in STATUS.md.
- Proceed directly to **PR08** (release documentation and verified deployment handoff). PR08 should carry forward:
  - separate v1, v2 and holdout reporting
  - the case 96 limitation
  - the synthetic-data disclosure
  - the daily-allowance note
  - the `/docs` hosting decision

Publication and cloud deployment still need separate owner authorization.
