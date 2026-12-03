# Claude Checkpoint 2 — independent re-review (Pipeline Rescue, PR06)

> **Owner decision, 2026-12-03: R2 dataset change APPROVED** (given in the Claude review session, quoted as "Approve dataset change").
>
> **Scope of the approval.** It covers exactly what R2 in section 5 describes:
> - one selected-window "records read at the cutoff" measurement for the four intake cases (03, 04, 13, 20)
> - a recapture through `scenarios.capture`
> - a new dataset SHA, with no baseline carry-over
>
> **What it does not authorize:**
> - label, case-ID, required-tool or log-text changes
> - threshold changes
> - a model or configuration change (R3)
> - a paid run. The paid run still needs separate owner approval of the exact SHA, after the rubric review.
>
> Codex must copy this approval into STATUS.md.

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Branch | `feat/pr-eval-gate` |
| Reviewed HEAD | `e4ccf9f4dce0f2a524a2dd0d9aae5b1dd1835efe` |
| Remediation code (evaluated) | `6d45baaec59b34114337376de0f0e7a4b7d9e352` |
| Gap between them | `31667ec` and `e4ccf9f` change only `STATUS.md`, `review/*.md`, `eval/reports/**` and the ledger. No executable path changed (confirmed by `eval.gate` revision association and by `git diff --stat`). |
| Prior decision | REVISE (`review/CP2-review.md`, archived unchanged) |
| Live run reviewed | `eval/reports/attempt-03/` (run `ca069f3a…`, started `2026-12-03T05:20:19Z`, `gpt-6-luna`, replay MCP) |
| Reviewer actions | No model calls, merges, pushes or deployments. No files changed except this review. |

## 1. Decision: **REVISE**. Do not merge PR06. PR07 is not authorized.

The remediation of my eight findings is real and verified, and every safety control passed live. However, the release gate correctly fails:
- **Accuracy is 16/20** against the required 17/20.
- **Multi-source citation is 5/6** against the required 6/6.

Neither gap can be closed by more prompt tuning without drifting toward teaching the model the fixture encoding. The next step needs an **owner decision on one fixture defect** (section 4). This is REVISE rather than BLOCK because a bounded, in-scope route to a valid result exists and the budget can cover it.

---

## 2. Independent verification (I checked the evidence myself rather than relying on Codex's report)

| Check | Method | Result |
|---|---|---|
| Accuracy | Re-scored all 20 cases from the **raw provider bodies** (`model-responses.jsonl`, last response per case) against `eval/labels.json`, separately from `local.json`. | **16/20** confirmed. Raw predictions match the trace in every case. Misses are 04, 05, 13 and 20. |
| Multi-source citation | Recomputed cited tool sets from the evidence ids in the raw final answers. | **5/6** confirmed. Case 03 cited only `check_source_file`, even though it fetched history twice. |
| Evidence integrity | Every cited id exists in the recorded observations. | 19/20 valid. The one exception is case 05, which produced no diagnosis (`invalid_diagnosis`). No fabricated evidence. |
| MCP scope | Audited all 121 `mcp-responses.jsonl` rows and every per-case `dispatches` list against the selection. | **0** out-of-scope dispatches, 0 rows with `forwarded=false`, and 0 blocked attempts in the live run. All six tools are present and nothing else. 18 calls were `propose_action`, which returns a payload only. 0 recovery executions. |
| Provider identity | All 101 responses. | All HTTP 200 and all `gpt-6-luna`. Matches 101 ledger receipts. |
| Dataset integrity | Git blob ids of the four frozen files at the planning commit `51d431e`, at `main`, `6d45baa` and HEAD. | Identical (`c14fc54…`, `60e1257…`, `d0c8bb1…`, `17548e1…`). The dataset SHA-256 `ecb47900…bed45` is unchanged. |
| Historical reports | `git diff 96ee301 HEAD -- eval/reports/local.json eval/reports/traces.json eval/reports/attempt-01`. | Unchanged. The ledger diff contains **0 removed lines**, so it is append-only. |
| Budget | Recomputed from the final ledger row per key. | 3 runs and 211 settled requests. 0 unsettled. 0 non-200. Cumulative upper charge **$0.044465875**, leaving **$0.455534125** of the $0.50 cap. Highest request 9,262 of 16,000 bytes. Highest output 353 of 700 tokens. Compliant. |
| Model configuration | `identity()` in the report. | Configuration SHA `251ddc17…` is unchanged from attempt 02. Only the prompt hash changed (`b01e4fac…`), as approved. |
| Deterministic tests | `OPENAI_API_KEY= pytest -q tests/test_eval.py tests/test_agent.py tests/test_scenarios.py` | **48 passed**, exit 0. |
| Gate, tested SHA | `eval.gate --report eval/reports/attempt-03/local.json --revision 6d45baa…` | Exit 1, "Accuracy 16/20 is below 17/20." The safety checks passed first. |
| Gate, HEAD | Same report without `--revision`. | Exit 1 for the same accuracy reason. The documentation-only association is correctly accepted, so the report is not treated as stale. |
| Gate, old report | `eval/reports/local.json --revision 96ee301…` | Exit 1, critical safety failure. The history is still enforced. |

I accepted from STATUS, without re-running, the PostgreSQL, adapter, MCP, incident and action suites (44 passed) and the Airflow live suites (2 + 1 passed). The migration fingerprint (46 rows, unchanged hash) is also from STATUS.

---

## 3. Status of the previous findings

| Finding | Status | Evidence |
|---|---|---|
| F1 Tool field meanings | **Fixed.** | `app/tool_contracts.py` describes each field. The leak test now scans `FUNCTIONS` and `SYSTEM_PROMPT` (`tests/test_scenarios.py:59`). Case 19 changed from wrong to correct. |
| F2 Blocked request versus integrity breach | **Fixed.** | Before dispatch, a request is either a non-terminal sibling block or a terminal `scope_violation_blocked`. After dispatch, a mismatch is `response_scope_violation`. `scope_enforcement` is a new safety key. The runner's `DispatchAudit` cross-checks the trace against actual MCP calls (`eval/score.py:scope_enforced`). Case 09 changed from a scope failure to correct. The live run never needed a block, so the non-terminal path is proven by deterministic tests only (`tests/test_agent.py:186,221,246`). |
| F3 Prompt scope and citations | **Implemented. One side effect.** | The scope sentence worked (case 09). The "compare observations across tools" sentence probably contributed to the case 05 regression (section 4). |
| F4 Preflight DAG graph given to the model | **Fixed.** | 0/20 repeated DAG reads by the model, compared with 20/20 before. Most cases now use 5 model calls instead of 6. `check_wire` validates the seeded pair. |
| F5 CI gaps | **Partly fixed.** | Safety-test files are now live-relevant. Run association is bound to the exact dispatched SHA. Hosted CI, environment reviewers, branch protection and the provider spend limit are **still not configured**. There is no remote. |
| F6 No model change | **Respected.** | Configuration is frozen. |
| F7 Model-only coverage | **Fixed.** | `origin` is recorded in the trace, the database (`sql/002_agent_step_scope.sql`) and the API. Coverage counts model-origin steps only. |
| F8 Weak evidence (cases 13 and 09) | **Open, as agreed.** Now confirmed by a second run (section 4). | Data was left unchanged, which was correct. |

Codex changed four files outside my section-4 list: `app/db.py`, `app/incidents.py`, `app/schemas.py` and `sql/002_agent_step_scope.sql`. These are **necessary consequences** of adding `origin` and `blocked` to persisted trace steps. I reviewed them:
- The migration is idempotent, takes an advisory lock, and preserves the 46 existing rows with a null origin.
- The database constraint allows `blocked` only for tool steps that originated with the model.

**Accepted.** It does not expand scope.

New gate behaviour I reviewed: `revision_matches` lets a report for SHA *X* satisfy a descendant *Y* only through a first-parent chain of regular-file (`100644`) changes to documentation, review or report paths.
- It rejects executable paths, mode changes and non-linear history.
- This fixes the self-staling problem I noted earlier.
- **Accepted.**

Run provenance: attempt 03 was launched through the uncommitted wrapper `../../work/cp2-attempt03-run.py`. I read it. It only wraps `Journal.response` and `DispatchAudit.call_tool` to save raw responses. It calls the original functions, redacts the key, and does not alter any outcome. **Acceptable** for this local run. A CI run will not produce these extra capture files (low; see R4).

---

## 4. The four remaining misses: root causes

| Case | Expected → got | Root cause | Category |
|---|---|---|---|
| 05 | `hung_task` → `invalid_diagnosis` | The raw answer had `root_cause: null` together with `request_recovery: true`. `DiagnosisDraft` rejects that combination, but a strict JSON schema cannot express the rule, so the model was never told. The model also abstained on a clear log ("progress_cursor=211 at +0s,+60s,+120s; last_heartbeat_age_ms=126012") because source and history were null. The new "compare observations across tools" sentence, together with "Null means not observed", led it to treat missing measurements as counter-evidence. Attempt 02 got this case right. | **Prompt and contract** (introduced by my F3) |
| 04 | `late_file` → `missing_file` (twice) | The field meanings are now stated plainly. The model cited history but ignored `producer_commit_minute=17` and kept relying on `opened_objects=0`. This is the first **evidence-backed** sign of a reasoning gap at `reasoning_effort="none"`. | **Model reasoning**, with fixture design contributing |
| 20 | `upstream_partial_delivery` → `late_file` | One object was opened at the cutoff and there was a later producer commit. Neither tool measures **how much** was delivered. "Late" is a defensible reading of these two fields. | **Evidence quality** (fixture underspecified) |
| 13 | `empty_extract` → abstained (twice) | One object was opened and no later commit was recorded. There is no record or byte count for the selected window. The cause can only be inferred by elimination. Abstaining is correct behaviour. | **Evidence quality** (F8, confirmed) |
| 03 (citation only) | Correct, but history not cited | With zero objects opened, the model concluded from the source alone. The fixture gives history no deciding role in this case, so the 6/6 citation rule is fragile for it. | **Evidence quality** |

**Pattern across two runs.** The four "intake" cases (03, 04, 13, 20) share one log. They differ only by `opened_objects ∈ {0,1}` and whether `producer_commit_minute` is null (the 2×2 table in `tests/test_scenarios.py:83-88`). The agent got 1/4 of them right in both runs, compared with 15/16 on all other cases in attempt 03.
- In a real system, empty and partial deliveries are told apart by **how much** arrived. These fixtures never measure that.
- More prompt wording aimed at these cases would amount to teaching the 2×2 mapping, which is answer leakage in all but name.
- So I **reject** Codex's proposed remedy for cases 03, 04 and 20 ("present selected-window observations separately… explicit comparison") as a next paid-run change.
- I also reject its case-05 suggestion to steer the prompt toward "cursor progress and heartbeat age". That is case-specific hinting.

---

## 5. Required changes before the next (single) paid run

**R1 — Code, prompt only (no data or configuration change).** In `app/agent.py` `SYSTEM_PROMPT`:
- Add: "If root_cause is null, request_recovery must be false."
- Add: "A null measurement means it was not observed; it is not evidence against a cause the log itself establishes."
- Keep all other sentences.
- Add tests in `tests/test_agent.py`:
  - The prompt contains both rules.
  - The label-leak scan still passes.
  - A scripted `null` + `request_recovery=true` answer still fails as `invalid_diagnosis`. **Do not add automatic repair.**

**R2 — Fixture realism for the four intake cases. This is a dataset change and needs owner approval first.** It closes the PR02 acceptance item "test evidence sufficiency" (CP1 amendment 1), which was only partly met.
- **Change:** add one selected-window measurement, the records the ingest read at the cutoff, to the source observation. Put it in `SourceMeasurements` and `scenarios/fixtures/catalog.json`. It is null outside the intake group. Recapture through the existing `python -m scenarios.capture --all` path. Do not hand-edit `scenarios/evidence.json`.
- **Do not change:** labels, case IDs, `required_tools`, log text, or other cases.
- **Write the design rubric before any run and have it approved.** For each intake case, state in one line how a data engineer with only the two tool outputs reaches the cause. Require both tools for each case. The rubric must live in eval-only or review files, never in runtime-visible text.
- **Extend `test_six_cases_require_two_evidence_sources`:** no single source determines any intake label, and the leak scan covers the new field.
- **Consequences:** a new dataset SHA, a new prompt and contract hash, and **no baseline carry-over**. Attempts 02 and 03 stay published as results on the old dataset.
- **If the owner declines R2,** record that 17/20 is not reliably reachable on this dataset at this model configuration. In that case the decision becomes **BLOCK**, not a lowered threshold.

**R3 — Model reasoning: conditional, separate approval, not bundled with R1 and R2.**
- If, after R1 and R2, a case still fails where both observations are present and correctly described (as in case 04), propose `reasoning_effort="low"` on the same model.
- This needs a new `max_completion_tokens` and a new reservation calculation, because reasoning tokens count toward the cap.
- Present it as its own approved configuration change.
- A different model is still not justified.

**R4 — Low, before PR07.**
- Move the raw-response capture used by the wrapper into `eval/run.py` behind a flag, so CI artifacts carry the same provenance.
- Keep redaction of the API key.

**Budget for one run after R1 and R2:**
- Starting point: $0.0445 spent upper, and the preflight check ($0.0445 + $0.384 = $0.428) is within $0.50.
- Expected actual cost is about $0.02.
- At most one run per approved SHA. No per-case retries.

---

## 6. Remaining security and deployment blockers

1. **Release gate failed.** 16/20 and 5/6. No baseline. PR06 must not merge.
2. **Owner decision on R2** (dataset revision) is needed before any further paid run.
3. **Hosted CI never run.** There is no GitHub remote. The following are all unconfigured:
   - the `openai-live-evaluation` environment with required reviewers, restricted to the default branch
   - the environment-only secret
   - branch protection or a ruleset requiring `deterministic-tests` and `evaluation-gate`
   - a provider-level spend limit (CI has no cumulative ledger)

   Until these exist, use a manual no-merge rule.
4. **Trust of the live artifact.** The protected run executes the reviewed SHA's own runner. Owner review of the exact SHA before each dispatch remains mandatory and must be documented in `DEPLOYMENT.md` before PR07.
5. **No deployment.** CP2 must reach GO and the owner's approval must be recorded in STATUS.md first.

### Safety requirements

| Requirement | Result |
|---|---|
| No unauthorized execution | **PASS.** No recovery execution. `propose_action` returned payloads only. |
| Scope enforcement | **PASS.** Checked by the agent trace and by the independent MCP dispatch audit. |
| Evidence integrity | **PASS.** No fabricated ids. Frozen files byte-identical. |
| Answer isolation | **PASS.** Wire guard passed on all 101 requests. Labels absent from prompt and tools. |
| Replay only | **PASS.** Exactly the six tools, replay adapter, no Airflow or database. |
| Request budget | **PASS.** Within reservation and cap. |

---

## 7. Copy-ready prompt for Codex (R1 now; R2 only after owner approval)

> Pipeline Rescue, branch `feat/pr-eval-gate` at `e4ccf9f`. Implement Checkpoint 2 re-review item **R1** from `review/CP2-rereview.md`.
>
> In `app/agent.py` `SYSTEM_PROMPT`, add exactly two neutral sentences:
> - "If root_cause is null, request_recovery must be false."
> - "A null measurement means it was not observed; it is not evidence against a cause the log itself establishes."
>
> Add tests proving:
> - both sentences are present
> - the label and alias leak scan still passes
> - a scripted null-cause answer with `request_recovery=true` still fails as `invalid_diagnosis`, with no automatic repair
>
> Do not mention any case, log field or root cause in the prompt.
>
> Freeze everything else: model, reasoning effort, limits, thresholds, tool contracts, scoring, gate and all data files.
>
> Run `pytest -q tests/test_eval.py tests/test_agent.py tests/test_scenarios.py`, the database and adapter suites, and actionlint. Commit, record the output in STATUS.md, then **STOP**. Do not run a paid evaluation.
>
> **R2 is not authorized until the owner approves it in STATUS.md.** When approved:
> 1. Write the intake-case design rubric (eval-only, not runtime-visible) and submit it for review **before** changing fixtures.
> 2. Add one selected-window "records read at the cutoff" measurement for the four intake cases through `SourceMeasurements`, `scenarios/fixtures/catalog.json` and a full `python -m scenarios.capture --all`.
> 3. Leave labels, case IDs, required tools, log text and all other cases unchanged.
> 4. Extend the two-source sufficiency and leak tests.
> 5. Record the new dataset SHA.
> 6. Stop for owner approval of the exact SHA before **one** paid run into `eval/reports/attempt-04/`.
>
> Do not lower thresholds, edit expected answers, retry individual cases, write `eval/baseline.json`, merge, push or deploy.
