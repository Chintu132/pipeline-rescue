# Claude CP2 Phase A review — intake rubric, holdout design and the case 05 prompt fix

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Reviewed HEAD | `18af1770befadd63852ba2faa08ab4d43b64ff08` (Phase A evidence commit) |
| Tested implementation | `93fb1ac4c218cd2a4b16af8028ad559383bc432c` |
| Inputs | `review/CP2-intake-rubric.md`, `eval/holdout/DESIGN.md`, `git diff e4ccf9f 18af177`, STATUS.md from line 3606 |
| Reviewer actions | No model calls and no edits to the project except this file. |

## Decision: **GO for Phase B, after amendments A1 to A5 are applied first**

- The case 05 fix and the v1 safeguards are correct.
- The rubric's measurement definitions are realistic and well sourced.
- However, the proposed v2 values **do not fix the case 13 / case 20 defect**. In the candidate design `records_read` is 0 in all four intake cases, so it adds no information. v2 would be v1 plus a constant column.
- Codex identified the cause correctly and stopped instead of guessing. That was the right call.
- The fix is small and fully specified below.
- Codex may apply A1 to A5 and continue straight into Phase B with **no extra rubric stop**. I will review the rubric amendments together with the Phase B implementation.
- **No paid evaluation is authorized** until Phase B has passed independent review and the owner has approved the exact commit.

## Verified (independently)

| Check | Result |
|---|---|
| Phase A diff | Only `app/agent.py` (+2 prompt sentences, exactly as authorized), `tests/test_agent.py` (+3 tests), the two design docs, review files and STATUS.md. |
| v1 immutability | `git diff --exit-code e4ccf9f HEAD -- eval/cases.json eval/labels.json scenarios eval/reports eval/{gate,score,run}.py app/model_client.py app/tool_contracts.py adapters` is clean. `digest(dataset('HEAD'))` = `ecb4790028ca2e325947467c47ead94fdfefbcf8868a7872cfbc2881db2bed45`. |
| Deterministic tests | `OPENAI_API_KEY= pytest -q tests/test_eval.py tests/test_scenarios.py tests/test_agent.py`: **50 passed**, with the database-backed abstention test deselected because Docker was stopped on the review machine. I accepted that test's pass, and the 43 database, adapter and MCP results, from STATUS. |
| Case 05 tests | They assert that an abstention requesting recovery fails as `invalid_diagnosis` with exactly one model request and no repair. They also assert that a clean abstention persists with no proposal and no action rows. Correct. |
| Budget | No paid calls. Cumulative upper charge is unchanged at $0.044465875. |

## Resolving cases 13 and 20

**Root cause of the impasse.** Codex read "neither tool alone is sufficient" as a property of the **four-row matrix**: no single-tool projection of the table may map to one label. Under that reading, any value unique to one row counts as a "shortcut". That forces the intake cases back into a 2×2 encoding, which is exactly the defect we are trying to remove.

**The correct reading.** This follows PR02's acceptance text: "require 2+ tools to distinguish plausible diagnoses".
- Sufficiency is a **per-case, domain-reasoning** property. For each case, the output of each tool on its own must leave **at least two plausible taxonomy causes** open. Both outputs together must leave exactly one.
- The model diagnoses each case independently and never sees the matrix. A value being unique within the suite is therefore not leakage.
- Leakage means:
  - label words or synonyms
  - identifiers or values derived from the case or the label
  - instructions or rules that map observations to causes
  - presence patterns that work as hidden flags
- A below-reference positive record count is not a shortcut. It is **the** operational signal a data engineer uses for a partial delivery.

**The simplest realistic evidence.** No new field beyond the already-approved `records_read`, only realistic values:

| Case (label unchanged) | `check_source_file` opened / records read at cutoff | `get_run_history` later commit / reference records | Source alone leaves open | History alone leaves open | Together |
|---|---|---|---|---|---|
| 03 `missing_file` | 0 / 0 | null / 240 | missing or late | missing or empty | nothing arrived and no producer commit was observed |
| 04 `late_file` | 0 / 0 | 17 / 240 | missing or late | late or partial | nothing at cutoff, and the producer committed the window afterwards |
| 13 `empty_extract` | 1 / **0** | null / 240 | empty, or partial still being staged (object created, no records yet) | missing or empty | an object was present with a valid count of zero records, and no further producer delivery |
| 20 `upstream_partial_delivery` | 1 / **58** | 17 / 240 | partial, or late (the batch was still being written at cutoff), or a normal low-volume window | late or partial | about 24% of reference volume at cutoff, and the producer was still committing the window afterwards |

- **Case 13.** A directly measured `records_read = 0` turns "empty" from an inference by elimination into an observation. The remaining alternative from the source alone ("still being staged") is closed by history: no later commit was observed. Residual uncertainty about how complete the ledger is gets documented, and it is the same for case 03. It is not a blocker.
- **Case 20.** 58 is non-round and clearly below the reference of 240. It is not derived from the case ID or label. The source alone cannot tell partial from late or from a natural low-volume window. Both the reference volume and the later commit come from history. Both required tools must be cited, so the 6/6 citation rule still means something.
- **Field placement.** `records_read` stays present exactly where `opened_objects` is present, so there is no new presence flag. Other cases stay null.

## Holdout design

- The structure, isolation and gate rejection are sound, and the overfitting caveat is honest.
- It has the same flaw as the main design: partial variations use 0 records.
- It also repeats one fixed 2×2 pattern per cohort. Amendment A3 fixes both with minimal change: still 8 cases, 2 per label.

## Amendments for Codex (apply in this order, then continue into Phase B)

**A1 — Rubric sufficiency criterion.** In `review/CP2-intake-rubric.md`:
- Replace the matrix-projection framing (the "Anti-shortcut review" bullets and the "Review limit" paragraph) with the per-case definition above.
- Keep the measurement table and the conflict examples unchanged.
- Add a "Leakage definition" list with the four bullets from the "correct reading" paragraph above.
- Record that this criterion was set by the Claude Phase A review.

**A2 — Intake values for v2.**
- Use the table above. Set `records_read` to 0 in cases 03, 04 and 13, and to **58** in case 20.
- Every other v1 measurement stays as recorded.
- For each case, add the per-case "source alone / history alone / together" lines, worded as above.

**A3 — Holdout values** in `eval/holdout/DESIGN.md`. Keep the 8 rows and their windows, keys and commit minutes. Change only these cells:
- A3 (empty): 2 objects / 0 records.
- A4 (partial): 2 objects / **71** records (reference 237).
- B3 (empty): 1 object / 0 records.
- B4 (partial): 3 objects / **152** records (reference 389).

Then:
- Delete the paragraph about "inheriting the rubric's open question".
- State that holdout sufficiency uses the same per-case domain criterion.

**A4 — Sufficiency test (in the repository, evaluation-only).**
- Replace the out-of-repository `../../work/cp2a-design-check.py` with a test in `tests/test_scenarios.py`.
- The test holds, for each v2 intake case and each holdout case, the rubric's "source alone" and "history alone" candidate sets. It asserts that each set has at least 2 taxonomy labels, that their intersection is exactly the existing label, and that the label is in both sets.
- It also asserts that:
  - `records_read` is present exactly where `opened_objects` is present
  - `records_read = 0` whenever `opened_objects = 0`
  - positive `records_read` is non-round and below the reference count
  - no value equals or contains the case number
- Labels may appear only in this test and in eval-only files, never in runtime code or data.

**A5 — Tool description wording.**
- The `records_read` sentence in the `check_source_file` description must use the rubric's definition, and must avoid "incomplete", "partial", "empty", "late" and "missing".
- Suggested wording: "records_read counts complete data records the ingest reader decoded from the selected window's objects by the cutoff."
- The leak scan must cover the updated description.

Then carry out Phase B as specified in `review/CP2-codex-prompt-v2.md`, items 5 to 9, with these clarifications:
- **v2 changes only the four intake rows' `records_read`.** Every other v2 observation must equal v1 apart from `records_read: null`. Recapture through Airflow. Because `case_identity` hashes the fixture, intake run IDs may change. Record the old and new IDs.
- **Keep it minimal.** Use the `PIPELINE_RESCUE_DATASET` selector and the manifest exactly as specified. Do not refactor the adapters beyond the file selection.
- **Stop after Phase B.** Send the SHA, diff, test output, the v2 and holdout evidence, and their hashes for my review. **No paid run.**

## Paste-ready prompt for Codex

> Pipeline Rescue, `feat/pr-eval-gate` at `18af177`. Read `review/CP2-phaseA-review.md`.
>
> Apply amendments **A1 to A5** exactly. Then implement **Phase B** items 5 to 9 of `review/CP2-codex-prompt-v2.md` with the clarifications in the Phase A review. You do not need to stop for a rubric review in between.
>
> **Frozen:** v1 files and hash `ecb47900…bed45`, labels, case IDs, required tools, v1 log text, thresholds, model and configuration, budget cap, gate rules, and historical reports and ledger.
>
> Capture v2 and holdout evidence through the real Airflow sandbox. Never hand-edit evidence. Run every deterministic, database, MCP, adapter and `airflow_live` suite, plus actionlint and the v1 immutability diff.
>
> Commit, record exact commands and unedited output in STATUS.md, then **STOP** and send Claude the SHA, diff, test output, v2 and holdout evidence, and manifest hashes.
>
> **Not authorized:** any paid model call, baseline, merge, push, PR07 or deployment.
