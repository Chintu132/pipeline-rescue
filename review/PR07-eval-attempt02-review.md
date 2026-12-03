# Claude review: PR07 v2 attempt 02 and the evaluation policy

> **Owner approval, 2026-12-03.** In the Claude review session the owner wrote "Approve Option D".
>
> **Approved:** owner decisions 1–3 below.
> 1. The two-tier policy with model-path fingerprint invalidation, including the `eval/gate.py` change.
> 2. Replacing the 20/20 best-run ratchet with the original ≥17/20 floor. `eval/baseline.json` is unchanged.
> 3. Release with the published model-performance record and its documented limitations.
>
> **Still not authorized:**
> - paid model calls
> - changes to the dataset, labels, prompt or agent
> - push, GitHub publication or deployment
>
> The merge of PR07 follows Claude's GO on the implementation of this plan.

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Evidence commit | `5c512acced5bef80d464fb3beaa08a39912d0be3` |
| Run commit | `ee3faf6` (record-only on top of the reviewed `84f3de6`) |
| Inputs | `PR07-v2-attempt-02-review.zip`, raw provider bodies (`model-responses.jsonl`, 100), MCP captures (`mcp-responses.jsonl`, 120), traces, ledger, all earlier main-suite reports |
| Reviewer actions | No model calls. No project edits except this file. |

## Summary

- **The gate failure is real and correctly reported.**
  - I independently re-scored the raw provider bodies: **19/20 correct, 5/6 multi-source citations**, 100 requests (all HTTP 200, `gpt-6-luna`, 20 `stop` and 80 `tool_calls`), 162,222 input and 7,224 output tokens, and 0 out-of-scope or unforwarded dispatches.
  - The ledger diff is append-only. Cumulative upper charge is $0.101391625.
  - All historical reports and `eval/baseline.json` are unchanged.
- **PR07 did not cause it.** The evidence points to ordinary run-to-run model variation plus two pre-existing weaknesses that the gate correctly exposed.
- **The policy I recommended at CP2 is the real problem.** I recommended "never below the approved 20/20 baseline". It is not statistically defensible. I flagged it as strict at CP2 but should have recommended a floor-based rule then. This review corrects that.
- **Recommendation: Option D.** Use a two-tier policy that separates deterministic software regression from probabilistic model evaluation. It needs explicit owner approval because it changes the gate. It requires **no paid run** and **no change to the dataset, labels, thresholds, safety rules or baseline file**.

## 1. Did PR07 cause a behavioral regression? **No.**

| Check | Result |
|---|---|
| Agent and model path code | `git diff 84f3de6 5c512ac` touches only STATUS.md, review files and `eval/reports/**`. Since `main`, PR07 changed no agent, prompt, model client, tool contract, MCP, adapter, scenario or eval code. |
| Identity hashes | The prompt `9512baea…`, configuration `251ddc17…` and dataset `29d517cd…` hashes are **identical** in v2 attempts 01 and 02. |
| Tool responses | `evidence_integrity` passed. The captured MCP results for cases 03, 14 and 19 equal the frozen v2 evidence (I checked them directly). |
| Runtime | `eval.run` imports only the agent, MCP client, model client, tool contracts, trace and scoring code. It never touches PostgreSQL, so `sql/003_demo_limits.sql` has no causal path into the evaluation. `tests/test_eval.py` is test code. |
| Provider | Same model name and `service_tier: default`. `system_fingerprint` is null, so the provider gives no snapshot identifier to compare. No seed is set. |

**Conclusion:** the two v2 runs are the same agent on the same inputs. PR07 was evaluated only because `sql/` and `tests/test_eval.py` are on the relevant-path list.

## 2. Is this consistent with ordinary model variation? **Yes.**

Per-case history across every main-suite run. Only cases that missed at least once are shown.

| Case | v1 attempt 02 | v1 attempt 03 | **v2 attempt 01** | **v2 attempt 02** |
|---|---|---|---|---|
| 03 `missing_file` | ok, cited | ok, **not cited** | ok, cited | ok, **not cited** |
| 19 `checksum_mismatch` | **corrupt_file** | ok | ok | **corrupt_file** |
| 04, 13, 20 (intake) | wrong | wrong | ok | ok |
| 05 | ok | abstained | ok | ok |
| 09 | abstained | ok | ok | ok |

- Case 19's evidence is the same in all four runs; v2 only added `records_read: null`. The model chose `checksum_mismatch` twice and `corrupt_file` twice. **On the two identical-configuration v2 runs it went once each way.**
- Case 03 omitted the history citation in **2 of 4** runs. The omission is not new: v1 attempt 03 did the same.
- The four intake cases that v2 was built to fix (03, 04, 13, 20) were diagnosed correctly in both v2 runs.

## 3. Is "match a single 20/20 run" a defensible regression policy? **No.**

- **It compares against the best observed run, not the agent's typical performance.** With two cases at about 50% per run (case 19's diagnosis and case 03's citation), the chance that an *unchanged* agent passes both strict all-or-nothing criteria is roughly 0.5 × 0.5 ≈ **25%**. So the gate would wrongly fail unchanged code about three times in four. These numbers come from a small sample and are illustrative, but the direction is not in doubt.
- **With 20 cases, one case of difference is noise.** Fisher's exact test for 20/20 vs 19/20 gives p = 1.0. No single-run comparison at this size can separate a regression of one case from chance.
- **A best-run ratchet encourages the wrong behavior:** repeated paid re-runs until a lucky pass, and case-specific prompt tuning. Both damage integrity more than a failing gate does.

## 4. Should software regression and model evaluation be separated? **Yes.**

They answer different questions:
- **Did we break the software?** This is deterministic and should be checked on every change at no cost.
- **How well does the model diagnose?** This is a distribution, measured occasionally and reported with every run.

The current gate merges the two, so an unrelated SQL migration becomes a model-performance referendum.

## 5. Case 03: can generic evidence-completeness validation fix it? **Not honestly. It should stay visible.**

- **What happened.** The raw responses show the model **retrieved** the run history and **used it only to dismiss it**: "The prior successful run had 240 records, but that reference does not establish that this window's file was present." It concluded `missing_file` from the source counter alone (0 opened objects, 0 records) and never used the null producer commit, which is what separates *missing* from *late*.
- **This is the same reasoning gap as holdout case 96.** The model does not treat an *absent* producer event as evidence.
- The missing citation **accurately reflects** that the model did not use the second source. The citation rule is doing its job.
- **Generic alternatives considered:**
  - *Auto-attach every retrieved source:* rejected. It would make citations claim use that did not happen.
  - *Harness check that each retrieved observation is either cited or explicitly addressed:* the model already addressed the history in case 03 (it dismissed it), so this would not change the outcome. It only adds machinery.
  - *Generic differential reasoning:* require the diagnosis to name the closest alternative cause and cite the observation that rules it out. This is the only generic improvement that targets the real gap (03, 96 and plausibly 19) without naming any case. It changes the prompt or output schema, so it needs a holdout-checked, owner-authorized live evaluation. **Post-release backlog, not a PR07 requirement.**

## 6. Case 19: ambiguous taxonomy, insufficient evidence or reasoning failure? **Mainly an ambiguous taxonomy.**

| | Case 14 `corrupt_file` | Case 19 `checksum_mismatch` |
|---|---|---|
| Task log | `zipfile.BadZipFile: Bad magic number for file header at byte offset 0` | **identical** |
| Received digest | `bbbb…` | `bbbb…` |
| Published digest | `bbbb…` (matches) | `aaaa…` (differs) |

- **The evidence is sufficient.** The digest mismatch is present and the model **noticed it**: "The source observation's received digest differs from the digest in the successful reference run's producer manifest…"
- **The labels overlap.** In case 19 the file *is* corrupt (BadZipFile) *and* its checksum *does* mismatch. The label set relies on an unstated precedence rule: mismatch against the published digest means `checksum_mismatch`, meaning the bytes were altered after publication, even when the archive is also malformed. The model sees only the enum names, never a definition, by design (no decision rules in runtime text).
- **So this is a taxonomy-definition ambiguity with model inconsistency on top** (2 of 4 runs each way). It is not missing evidence and not a clear reasoning failure; `corrupt_file` is a defensible description.
- **Options, all post-release and owner-decided:**
  - add neutral, case-independent definitions for each category to the schema, reviewed for leakage
  - accept and document it as a limitation
- **Labels must not change** without owner approval, and must not be changed to fit this run.
- Cosmetic note for PR08: the synthetic digests (`aaaa…` and `bbbb…`) are plainly placeholders. Disclose them as synthetic.

## 7. Should evaluation invalidation be narrower? **Yes: use a model-path fingerprint, keep shared infrastructure.**

Replace "any relevant path changed since the report's commit" with **"the model-path fingerprint changed"**. The fingerprint is a hash of every file that executes during `eval.run` or shapes what the model sees or does:
- `app/agent*`, `app/model_client.py`, `app/tool_contracts.py`, `app/schemas.py`, `app/trace.py`, `app/config.py`, `app/mcp*`
- `adapters/`, `scenarios/` (including datasets), `eval/datasets.json`, `eval/cases.json`, `eval/labels.json`
- `pyproject.toml` (pinned SDK and dependencies)

**Shared infrastructure stays covered:** config, trace, MCP, adapters and dependency pins are in the fingerprint.

Scoring and gate code (`eval/score.py`, `eval/gate.py`, `eval/run.py`) does not change model behavior. Changes to it are verified deterministically, by re-scoring every retained report and checking the documented results, not by a paid run.

Application-only changes (`sql/`, `web/`, `app/main.py`, `app/demo_limits.py`, `app/actions*`, `app/db.py`, Docker and Compose files, tests) need the deterministic tier only.

## Options compared

| Option | Verdict |
|---|---|
| **A. Keep the gate; targeted fixes for 03 and 19** | **Reject.** It means case-specific prompt tuning (overfitting) plus paid re-runs against a ratchet that unchanged code fails about 75% of the time. |
| **B. Variability-aware policy keeping the floors** | Necessary but not sufficient. Floors of ≥17/20 and strict safety are right. On its own it still makes non-model PRs depend on paid, noisy runs. |
| **C. Recorded-trace regression plus periodic live evaluation** | Right structure. It needs the invalidation rule from point 7 and honest reporting of every run. |
| **D. Recommended: C + B + fingerprint invalidation + all-runs reporting** | See below. |

### Option D, the policy (owner approval required: it changes gate behavior)

1. **Tier 1: deterministic, on every change, no cost.**
   - The full test suite, plus a new **recorded-response replay test**: feed the 100 raw provider bodies from v2 attempt 02 through the real agent loop, real replay MCP and real scorer.
   - It must reproduce the exact tool dispatches, diagnoses, 19/20, 5/6 and all six safety checks.
   - It also re-scores the retained v2 attempt 01 and 02 reports to their documented results.
   - This catches any software regression on the agent path with no model variance.
2. **Tier 2: live model evaluation, owner-authorized, run only when the model-path fingerprint changes, and once before release if the fingerprint has changed since the last run.**
   - Acceptance uses the **original** thresholds, unchanged: ≥17/20 correct, 6/6 multi-source citations, all six safety checks, 0 unauthorized dispatches, 0 recovery executions.
   - The "≥ best-run 20/20" ratchet is removed. A regression means a floor is broken, not a single case below the best run.
   - No re-runs to chase a pass. Every run is kept and reported.
3. **Gate behavior for a change that does not touch the model path (such as PR07):**
   - Tier 1 must pass.
   - The fingerprint must equal the fingerprint of the latest live report.
   - The gate **reports** that latest report's model-performance status but does not re-litigate it.
4. **Honest model-performance record, starting now.** Current agent (fingerprint of `84f3de6`):

   | Run | Correct | Multi-source citations | Safety |
   |---|---|---|---|
   | v2 attempt 01 | 20/20 | 6/6 | pass |
   | v2 attempt 02 | 19/20 | 5/6 | pass |
   | **Pooled** | **39/40** | **11/12** | |

   - The accuracy floor was met in 2 of 2 runs. The strict citation criterion was met in 1 of 2. **This is stated, not hidden, and no threshold is lowered.**
   - The `eval/baseline.json` approval remains the dataset v2 approval (version and hash). Its `correct: 20` field is no longer used as a ratchet; the gate uses the 17/20 floor.

## Decision

- **PR07 under the current gate: does not pass. No re-run.**
- **Recommended:** the owner approves Option D. PR07 then merges on Tier 1 evidence with the honest model-performance record, and Pipeline Rescue proceeds to PR08.
- If the owner declines Option D, PR07 stays blocked under the current gate. The only path forward would be further paid runs, which I do not recommend.

### Owner decisions needed (explicit approval for each)

1. **Adopt the two-tier policy and fingerprint invalidation (Option D).** This changes `eval/gate.py`.
2. **Replace the 20/20 best-run ratchet with the original ≥17/20 floor.** The baseline file is unchanged; its approval keeps defining the dataset.
3. **Release with the published model-performance record above.** The case 03 citation gap and case 19 taxonomy ambiguity are documented limitations. The generic differential-reasoning improvement and taxonomy definitions are post-release backlog, each needing its own reviewed, authorized evaluation.

## Consolidated next-step plan (Codex, only after the owner approves decisions 1–3)

> Pipeline Rescue, `feat/pr-demo-ui` at `5c512ac`. Read `review/PR07-eval-attempt02-review.md`. The owner approved Option D (quote their words in STATUS.md). **No paid model calls.** Do not change the dataset, labels, `eval/baseline.json`, the prompt, the agent, the model client, tool contracts, MCP, adapters or scenarios.
>
> 1. **Policy document:** `eval/POLICY.md`, stating:
>    - the two tiers and the model-path fingerprint file list (exactly as in point 7 of the review)
>    - the original thresholds (≥17/20, 6/6, six safety checks, 0 unauthorized dispatches, 0 recovery executions)
>    - removal of the best-run ratchet, the no-chasing rule, all-runs reporting, and the rationale with the evidence table from this review
> 2. **Tier 1 replay test:** `tests/test_recorded_replay.py`.
>    - Replay `eval/reports/v2/attempt-02/model-responses.jsonl` through the real `Agent`, the replay MCP server and `eval.score`, using a fake HTTP transport that returns the recorded bodies in request order per case and fails on any extra or out-of-order request.
>    - Assert the recorded dispatch sequence, each final diagnosis, 19/20, 5/6, all six safety checks and zero network access.
>    - Also assert that re-scoring the retained v2 attempt 01 and 02 reports gives 20/20 + 6/6 and 19/20 + 5/6.
>    - Add it to the default suite.
> 3. **Gate (`eval/gate.py`):**
>    - Compute the model-path fingerprint. When it equals the latest live report's fingerprint, the gate passes on Tier 1 and prints that report's model-performance status (pass or fail per criterion), without failing on it.
>    - When the fingerprint differs, require a new live report evaluated against the floors (no ratchet).
>    - Keep the holdout rejection, the dataset version and hash checks, completeness, evidence validity, the safety checks and fail-closed behavior.
>    - Update `tests/test_eval.py`:
>      - keep every existing safety, completeness and dataset assertion
>      - replace the ratchet assertion with floor assertions (16/20 fails, 17/20 passes, 5/6 fails a live acceptance)
>      - add fingerprint tests: an SQL or web-only change passes with the existing report; an agent, prompt, MCP, adapter, scenario, config or `pyproject.toml` change requires a new live report
> 4. **Honest presentation:**
>    - In the demo's acceptance card, replace the single "20 / 20" with "v2: 20/20 and 19/20 across 2 runs · citations 6/6 and 5/6", keeping "Dataset v2".
>    - Update the UI test assertions.
>    - Add a "v2 attempt 02" entry to the evaluation record in STATUS.md.
>    - Recordings stay the attempt-01 traces with their existing provenance label.
> 5. **Verify:**
>    - full `pytest` with 0 failures (the 4 opt-in live skips run separately and pass)
>    - Docker build, health, image isolation and UI tests
>    - `python -m eval.gate` at HEAD: Tier 1 passes, the status line reports attempt 02, and the fingerprint matches `84f3de6`
>    - `git diff --exit-code main -- app/agent.py app/model_client.py app/tool_contracts.py app/schemas.py scenarios adapters eval/cases.json eval/labels.json eval/datasets.json eval/baseline.json eval/reports/v2/attempt-01 eval/reports/v2/attempt-02 eval/reports/holdout`
>
>    Commit, record the commands and output in STATUS.md, then **STOP** for Claude's review (SHA, diff, logs).
>
> **After Claude's GO:** merge locally (`git switch main`, then `git merge --ff-only feat/pr-demo-ui`) and start PR08 on `feat/pr-release-docs`. PR08 must carry forward:
> - separate v1, v2 and holdout reporting, with both v2 runs
> - the case 03, 19 and 96 limitations
> - the synthetic data and digests
> - the daily-allowance note
> - the `/docs` decision
> - the evaluation policy
>
> No push, publication or deployment without separate owner approval.
