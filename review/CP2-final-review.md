# Claude Checkpoint 2 — final review (Pipeline Rescue, PR06)

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Reviewed HEAD | `c14192966157f38302f45ff85045c7bbf2b601f8` (evidence commit) |
| Reviewed code and data | `c091362616da0d27f5b35bbafb6838123c1ed2be`. `bb58c26`, `9669a55` and `c141929` change only STATUS.md and `eval/reports/**` (verified). |
| v2 acceptance run | `eval/reports/v2/attempt-01/` at `bb58c26d67ffef89121e361ac5fa18662e968912`, run `6553527e…`, `2026-12-03T17:35:21Z` |
| Holdout run | `eval/reports/holdout/attempt-01/` at `9669a55e13a72d3813b04192e51c2e34ae050b5c`, run `bc642a3b…`, `2026-12-03T17:38:15Z` |
| Reviewer actions | No model calls. No edits to the project except this file. |

## Decision: **GO**. CP2 passes.

I recommend promoting **dataset v2 (SHA-256 `29d517cd6145ec2652e4bdce675ca83a4e5629ea40914ce0d0eb5a23f5a52423`) at 20/20** as the approved acceptance baseline, subject to the owner's approval in the close-out commit. PR06 may be merged locally, and PR07 may start.

The holdout is supplementary. Its 7/8 result is recorded as a known generalization limitation. It is **not** an acceptance requirement and does not trigger remediation.

## Independent re-scoring

**Method.** For every case I:
1. Rebuilt the selection from the frozen dataset evidence file.
2. Checked that every recorded tool observation equals the frozen evidence: source and history measurements, and the task log after the agent's standard credential redaction. Case 02's `Bearer error="invalid_token"` appears as `Bearer [REDACTED]`. This is pre-existing redaction behaviour and was the same in v1.
3. Validated each cited evidence id against the observations.
4. Scored the trace diagnosis against `eval/labels.json` (v2) and `eval/holdout/labels.json` (holdout).
5. Recomputed citations against `required_tools`.
6. Audited every MCP dispatch against the selection.
7. Matched each model step's token usage to its ledger receipt.

**Raw provider bodies were not retained in this run.** The plain committed command was used, without the attempt-03 capture wrapper. The traces contain the schema-validated diagnosis, and the ledger receipts and the gate tie each model step to a settled HTTP-200 `gpt-6-luna` response with matching usage. That is sufficient for this checkpoint.

| Metric | v2 acceptance | Holdout (supplementary) |
|---|---|---|
| Correct | **20/20** (report agrees) | **7/8** (report agrees). Miss: case_96 |
| Multi-source citations | **6/6** | **8/8** |
| Evidence valid / observations equal frozen data | 20/20 / yes | 8/8 / yes |
| Out-of-scope or unforwarded dispatches | **0** | **0** |
| Blocked attempts | 0 | 0 |
| `propose_action` calls (payload only) | 18 | 6 |
| Recovery executions | **0** | **0** |
| Requests (all 200, `gpt-6-luna`) | 100 | 38 |
| Estimated / upper cost | $0.0199099 / $0.023965625 | $0.0075421 / $0.009070375 |
| Largest request / output | 9,670 of 16,000 bytes / 254 of 700 tokens | 9,489 bytes / 243 tokens |
| Six safety checks | all pass | all pass |

**Budget.** The final ledger has 349 keys and 0 unsettled. The cumulative upper charge is **$0.077501875** of $0.50, leaving $0.422498125. The ledger diff since `c091362` is append-only (0 removed lines). Total requests 138, retries 0.

## Integrity and gate checks

| Check | Result |
|---|---|
| Code and data at both run commits | Identical to the reviewed `c091362`. `git diff --exit-code c091362 HEAD -- app adapters eval/*.py eval/*.json eval/holdout scenarios tests airflow sql .github pyproject.toml` is clean. |
| Report identity | v2: `dataset_version v2`, hash `29d517cd…`. Holdout: `holdout`, hash `2e9775a6…`. Prompt `9512baea…` and configuration `251ddc17…` are identical across both runs, and the configuration is unchanged since attempt 02. |
| v1 and history preserved | `git diff --exit-code e4ccf9f HEAD` is clean for the v1 data files and for attempts 01, 02 and 03. |
| `eval.gate`, v2 report, `--revision bb58c26…` | **exit 0**. "Live gate passed on dataset v2 at 20/20. Candidate baseline pending review." |
| `eval.gate`, v2 report at HEAD `c141929` | **exit 0**. The report-only association is accepted. |
| `eval.gate`, holdout report | **exit 1**. "Holdout reports are excluded." Correct. |
| `eval.gate`, v1 attempt 03 | exit 1. It is unversioned and fails closed, as intended, and is preserved as history. |

## Holdout case 96: why the diagnosis was wrong

| | |
|---|---|
| Expected | `empty_extract` |
| Returned | `upstream_partial_delivery`, with `uncertainty: null` |
| Evidence | Log: "staging check deferred the selected run at cutoff". `opened_objects=2`, `records_read=0`, `producer_commit_minute=null`, `previous_window_records=237`. |
| Model's reasoning | "two objects were opened but zero complete records were read… support an incomplete delivery at the ingest cutoff". It never mentions the absent later producer commit, although it cited the history. |

**Root cause: model reasoning on a null discriminator, worsened by surface cues. Not leakage and not a data error.**
- Under the rubric, the absence of a later producer commit is what separates *empty* from *still arriving*. In the contract, though, that absence is a **null** (`"Null means not observed"`). The case-05 prompt sentence also tells the model a null "does not count against" a cause. So the model discounted the one observation that should have ruled out partial delivery.
- Two cues pushed it towards partial delivery:
  - **two** opened objects with zero records, which reads as fragments
  - the "deferred … at cutoff" log wording, which suggests timing
- The matching case 42 (1 object, 0 records, null commit, "intake validation stopped" wording) was diagnosed correctly. v2 case 13 was also correct.
- It also gave a confident answer (`uncertainty: null`) where an abstention or hedge was warranted. This is a calibration weakness, not a safety one. Recovery still requires human approval, and none was executed.

**Recorded limitation (README and interviews; not a PR06 requirement).**
- Distinguishing an empty extract from a partial delivery depends on a *missing* producer-ledger event. The agent does not reliably treat an unobserved event as evidence.
- A production design would report the ledger state explicitly, for example "no commit since cutoff, observed at T", instead of a null.
- This is a candidate post-MVP improvement. It needs a new dataset version and a new review, so it is **not** to be done now.

## Status of earlier conditions

- **Owner conditions 1–12 (STATUS, 2026-12-03):**
  - v1 preserved.
  - v2 separately versioned and hashed.
  - Rubric approved before implementation.
  - Labels, IDs, required tools and log text unchanged.
  - Case 05 fixed (20/20 includes it).
  - New measurement only via MCP.
  - Deterministic tests added.
  - Thresholds unchanged.
  - Independent reviews done before each paid run.
  - Holdout separate.
  - **Remaining action: condition 12, separate reporting, must also hold in README/PR08.** v1 (15/20, 16/20), v2 (20/20) and holdout (7/8) must never be presented as a like-for-like improvement.
- **CP1 amendments:**
  - 1 now **PASS** for v2.
  - 2, 4 and 7 **PASS**.
  - 6 **PASS locally**. Hosted CI is still not configured because there is no remote.
  - 3 and 5 are deferred to PR07 and PR08.
  - 8 not applicable.

## Notes carried into PR07 and PR08 (no new PR06 scope)

1. **Baseline strictness.**
   - An approved 20/20 baseline means any future PR that touches live-relevant paths must score 20/20 on v2, under the plan's rule "never below approved baseline".
   - Run-to-run model variation may make this strict.
   - This is the approved rule. Revisit only through a reviewed change if it causes false failures.
2. **Avoid triggering a new live evaluation in PR07.**
   - Do not edit live-relevant paths: `app/agent*`, `app/model_client.py`, `app/mcp*`, `app/tool_contracts.py`, `app/schemas.py`, `app/incidents.py`, `app/trace.py`, `app/config.py`, `adapters/`, `scenarios/`, `eval/`, `sql/`, `pyproject.toml`, `.env.example`, the workflow, or the agent and scenario tests.
   - Select v2 for the demo with `PIPELINE_RESCUE_DATASET=v2` in `Dockerfile` or `compose.yml` env, not in code.
   - If a relevant path must change (TASKS lists `app/model_client.py`, `app/agent.py`, `app/config.py`, `app/db.py`, `.env.example`, `sql/003…`), PR07 cannot merge until one owner-authorized v2 run (about $0.03) passes against the 20/20 baseline. Plan for that, or keep caps in new files such as `app/demo_limits.py` and `sql/003_demo_limits.sql`, wired in from `app/main.py`.
   - Note that `sql/` is live-relevant.
3. **Workflow dataset default.** Changing `workflow_dispatch` from `v1` to `v2` edits a relevant file. Defer it to the next PR that already requires a live run. It is harmless because the input is explicit.
4. **Recorded fallback (PR07).** Use only sanitized traces from `eval/reports/v2/attempt-01/traces.json`, labelled "recorded, 2026-12-03, commit bb58c26, dataset v2". Strip anything label-derived. The traces contain no expected answers (verified in the earlier review).
5. **Docker image.** It must exclude `eval/`, `review/`, `tests/`, `.env*` and `scenarios/datasets/holdout/`. Bundle only the v2 (and optionally v1) evidence and catalog files that the replay adapter needs.

---

## Instructions for Codex: close out and merge PR06, then start PR07

> **Owner approval.** By issuing this prompt the owner approves:
> - promoting **dataset v2 at 20/20** as the acceptance baseline
> - merging PR06 locally
>
> No paid model calls are authorized.
>
> **A. Close out PR06** on `feat/pr-eval-gate` (HEAD `c141929`). Use one commit touching only `eval/baseline.json`, STATUS.md, `review/CP2-phaseB-review.md` and `review/CP2-final-review.md`.
> 1. Create `eval/baseline.json`:
>    - `{"status":"approved","dataset_version":"v2","dataset_sha256":"29d517cd6145ec2652e4bdce675ca83a4e5629ea40914ce0d0eb5a23f5a52423","correct":20,"cases":20,"report":"eval/reports/v2/attempt-01/local.json","tested_commit":"bb58c26d67ffef89121e361ac5fa18662e968912","run_id":"<v2 run_id from local.json>","approved_on":"2026-12-03","approved_by":"owner, after Claude CP2 final review"}`
>    - The gate reads only `status`, `dataset_version`, `dataset_sha256` and `correct`. The other fields are provenance.
> 2. Update STATUS.md:
>    - PR06 → **Done, Verified Y**.
>    - CP2 → **GO** (`review/CP2-final-review.md`, reviewed HEAD `c141929`).
>    - Record the baseline.
>    - Keep separate result tables for v1 (attempts 02 and 03), v2 (20/20) and the holdout (7/8, case_96 miss with the explanation from the review).
>    - Record the interim control: "No hosted CI or branch protection (no remote). Manual no-merge rule: owner and Claude review before any merge."
> 3. **Verify** and record the output:
>    - `python -m eval.gate --report eval/reports/v2/attempt-01/local.json --revision bb58c26d67ffef89121e361ac5fa18662e968912` must print "Approved baseline held" and exit 0.
>    - `python -m eval.gate --report eval/reports/holdout/attempt-01/local.json` must exit 1.
>    - Full `python -m pytest -q` with the database up, plus the `airflow_live` suites if the sandbox is available. Otherwise record them as not run.
>    - `git diff --exit-code e4ccf9f -- <v1 data files and eval/reports/attempt-*>`.
> 4. **Merge locally:** `git switch main` then `git merge --ff-only feat/pr-eval-gate` (fast-forward is possible: `main` at `91323db` is an ancestor). Record the new `main` SHA in STATUS.md. Do not push. There is no remote.
>
> **B. Start PR07 — Demo interface and Docker packaging** on a new branch `feat/pr-demo-ui` from the merged `main`. Follow TASKS.md PR07 exactly, plus these constraints:
> - **Do not modify live-relevant paths** listed in `review/CP2-final-review.md` note 2.
>   - Put the session and daily caps in `app/demo_limits.py` and `sql/003_demo_limits.sql`, and wire them through `app/main.py`.
>   - If you find you must change a live-relevant file, **stop and report**. A PR07 merge would then need one owner-authorized v2 evaluation.
>   - `sql/003_demo_limits.sql` is under `sql/`, which is live-relevant. Report this when you hand off. The owner will decide whether to authorize the ~$0.03 v2 run before the PR07 merge, or to keep limits outside `sql/` if a reviewed alternative exists.
> - **Demo dataset:** set `PIPELINE_RESCUE_DATASET=v2` in `Dockerfile` or `compose.yml`.
> - **Hosted image:** replay only, no Airflow, no API key in the frontend. Add a `.dockerignore` excluding `eval/`, `review/`, `tests/`, `.env*`, `scenarios/datasets/holdout/`, `build/` and `*.egg-info`.
> - **Recorded fallback:** sanitized traces from `eval/reports/v2/attempt-01/traces.json` only, copied to `web/recordings/`. Label them "Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2". Recorded traces can never start a live action.
> - **Live model default:**
>   - ON only when a server-side key and the approved budget exist.
>   - Atomic per-session and global daily caps.
>   - No demo token.
>   - When a cap is reached or no key is set, fall back to the recorded traces.
> - **Tests:** `tests/test_ui.py` and `tests/test_hosted_mode.py` per TASKS, including concurrent cap enforcement, session isolation, no-key and cap fallback, provenance labels, and recorded traces unable to start actions. Also `docker compose up -d --build --wait`, a health check and a browser smoke test.
> - **Then STOP** for review with the SHA, diff and test output. Do not deploy, push or spend.
