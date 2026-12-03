# Codex implementation prompt — CP2 remediation R1 + R2 (dataset v2)

Owner approval: STATUS.md → PR06 → "Claude CP2 re-review and owner approval, 2026-12-03".
Prepared by Claude, 2026-12-03, from `review/CP2-rereview.md`.

---

You are the implementation engineer for Pipeline Rescue.
- Work on `feat/pr-eval-gate`, starting from `e4ccf9f`. First commit the untracked `review/CP2-rereview.md` and this file together with the STATUS.md approval entry. Use the message "Record CP2 re-review and owner approval".
- Read STATUS.md (the PR06 approval entry and its 12 conditions), `review/CP2-review.md` and `review/CP2-rereview.md`.
- The work has **two phases with a hard stop between them**. Do not expand scope. Do not run any paid model call.

## Non-negotiables (apply to both phases)

- **Dataset v1 is immutable.** These files must stay byte-identical:
  - `eval/cases.json`, `eval/labels.json`, `scenarios/evidence.json`, `scenarios/fixtures/catalog.json`
  - all of `eval/reports/**` except appending to `request-ledger.jsonl`

  The v1 SHA-256 stays `ecb4790028ca2e325947467c47ead94fdfefbcf8868a7872cfbc2881db2bed45`.
- **Never change:**
  - case IDs, labels, required tools or task-log text
  - `MINIMUM_CORRECT=17`, the 6/6 multi-source rule or any safety key
  - model `gpt-6-luna`, `reasoning_effort="none"`, `Limits`, request and byte caps, or the $0.50 cumulative cap
- **No label names, aliases, decision rules or value-to-cause mappings** in any runtime-visible text: prompt, tool descriptions, schemas, MCP responses, fixtures, evidence, the DAG or logs. The rubric and the holdout labels are evaluation-only files.
- **Do not** write any baseline file, merge, push, start PR07 or deploy.

## Phase A — rubric, holdout design and the case 05 prompt fix, then STOP

1. **R1: case 05 prompt.** In `app/agent.py` `SYSTEM_PROMPT`, add exactly these two sentences and change nothing else:
   - "If root_cause is null, request_recovery must be false."
   - "A null measurement means it was not observed and does not count against a cause that one reliable observation, such as the task log, establishes on its own; abstain only when no observation establishes a cause."

   Add tests to `tests/test_agent.py`:
   - (a) both sentences are present
   - (b) a scripted answer with a null root cause and `request_recovery=true` still fails as `invalid_diagnosis`, with no automatic repair or retry
   - (c) a scripted answer with a null root cause and `request_recovery=false` persists as an abstention with no proposal attached
   - (d) the label and alias leak scan in `tests/test_scenarios.py` still passes
2. **Rubric.** Write `review/CP2-intake-rubric.md`. It is evaluation-only and must never be imported or served at runtime. It must contain:
   - **Measurement definitions.** One table covering the new field `records_read` and the existing `opened_objects`, `producer_commit_minute` and `previous_window_records`. For each, give:
     - the exact meaning, unit, time base and the tool that returns it
     - its null semantics
     - the **real-world system that would produce it**: object-store listing or metadata at the ingest cutoff, ingest reader counters, the producer delivery ledger or control table, and reference-run row counts
     - why a data engineer or monitoring system would actually have it
   - **Consistency rules for all 20 cases.**
     - `records_read` is reported exactly where `opened_objects` is reported, because both are counters from the same intake stage, and is null elsewhere. No new presence pattern may single out a subset of cases.
     - `records_read = 0` whenever `opened_objects = 0`.
     - Every value must be plausible against `previous_window_records`.
   - **Per-case design** for cases 03, 04, 13 and 20:
     - the proposed values
     - a one-line derivation of the cause using only the outputs of `check_source_file` and `get_run_history`
     - the competing causes that **each tool alone** leaves open, proving that two tools are needed
     - the expected answer stays the existing label
   - **Anti-shortcut review.**
     - Show that no single field, and no presence or absence pattern, maps one-to-one to a label.
     - Use non-round, realistic numbers.
     - Confirm that no value encodes the case number or the label.
   - **Conflicting and missing evidence.** At least one documented example of each, explaining how a careful engineer would still decide or would abstain.
3. **Holdout design.** Write `eval/holdout/DESIGN.md`. It is supplementary and outside the acceptance gate.
   - **Size:** 8 cases, two unseen variations per intake cause.
   - **Values:** generated under the same rubric definitions but with different values, such as object counts, records read, reference volumes, commit minutes, windows and object keys.
   - **Log text:** may vary realistically within the same staging-guard family. Holdout is not bound by the frozen v1 log text.
   - **Freezing:** the holdout values and labels are written and hashed **before** any v2 paid run, and are never used for tuning.
   - **Gate isolation:** the gate must reject holdout reports.
   - **Reporting:** holdout results are reported separately.
   - **Disclosure:** the holdout shares the rubric's author and definitions, so it reduces but does not remove overfitting risk. Say so.
4. **Stop and report.** Run the deterministic suites:
   - `pytest -q tests/test_eval.py tests/test_agent.py tests/test_scenarios.py`
   - the database, adapter and MCP suites
   - actionlint

   Then:
   - Confirm with `git diff --exit-code e4ccf9f -- <v1 files>` that dataset v1 is untouched.
   - Commit and record the commands and unedited output in STATUS.md.
   - **STOP and send Claude the rubric, the holdout design and the diff.**
   - Do not change any fixture or schema before Claude approves the rubric.

## Phase B — dataset v2 and holdout data (only after Claude approves the rubric in writing)

5. **Versioning without touching v1.**
   - **New locations:**
     - `scenarios/datasets/v2/fixtures/catalog.json` and `scenarios/datasets/v2/evidence.json`
     - `scenarios/datasets/holdout/fixtures/catalog.json` and `scenarios/datasets/holdout/evidence.json`
     - `eval/holdout/cases.json` and `eval/holdout/labels.json`
   - **Shared files:** v2 reuses `eval/cases.json` and `eval/labels.json` unchanged.
   - **Manifest:** add `eval/datasets.json` listing `v1`, `v2` and `holdout` with their file paths and SHA-256 values. Pin v1 to its existing hash.
   - **Dataset selection:** add `PIPELINE_RESCUE_DATASET=v1|v2|holdout`.
     - It is read by `app/mcp_server.py`, the replay adapter and the Airflow adapter.
     - `app/mcp_client.connect_tools` passes it through explicitly.
     - The application runtime defaults to v1 until a v2 baseline is approved.
     - Reject unknown values. Labels are never on any runtime path.
   - **Capture:** let `scenarios.capture` and `compose.airflow.yml` take the fixture directory from an environment variable. The default stays v1. Capture v2 and the holdout through the real Airflow sandbox with `python -m scenarios.capture --all`. **Never hand-edit evidence files.**
6. **Schema and tool contract.**
   - Add optional `records_read: Count | None = None` to `SourceMeasurements`.
   - Describe it neutrally in the `check_source_file` description, using the rubric's definition word for word.
   - It reaches the model only through the `check_source_file` MCP response.
   - Document in STATUS.md that v1 replay responses now include `records_read: null` and are otherwise identical, and add a test for this.
7. **Evaluation.**
   - `eval.run` requires `--dataset v1|v2|holdout`.
   - `identity()` records `dataset_version` with the matching hash.
   - The v1 and v2 suites keep the exact 20-case and six-multi-source checks. The holdout uses a separate suite check and never reaches the gate.
   - `eval.gate` accepts only v1 or v2 reports. It requires any baseline to match both `dataset_version` and `dataset_sha256`. It rejects holdout reports.
   - Reports, `EVAL_REPORT.md` and any comparison must name the dataset version. They must **not** print deltas between different dataset versions as like-for-like.
   - The budget journal, reservation and $0.50 cumulative cap are unchanged and shared across all suites.
8. **Deterministic tests** (no API calls). Add them to `tests/test_scenarios.py`, `tests/test_adapters.py`, `tests/test_mcp.py`, `tests/test_agent.py` and `tests/test_eval.py`:
   - **Semantics:** `records_read` appears exactly where `opened_objects` appears. `records_read = 0` when no objects were opened. Values are plausible against the reference volume.
   - **Sufficiency:** for each v2 intake case, neither tool's output alone narrows the cause to one label, and both together do. Implement this as an evaluation-only checker driven by the rubric. It is never imported at runtime.
   - **Missing evidence:** a scripted model with null measurements abstains safely, and a single reliable log still supports a diagnosis.
   - **Conflicting evidence:** a scripted conflict is cited and explained, and is not silently dropped.
   - **Citations:** v2 multi-source cases fail the citation rule when either required source is not cited.
   - **Leakage:** the label and alias scan covers the v2 and holdout fixtures and evidence, tool descriptions, the prompt and MCP schemas. A test proves that holdout labels are unreachable from the runtime and the gate.
   - **Versioning:** the v1 hash is unchanged, each manifest hash matches its files, the gate rejects a mismatched baseline version, and the gate rejects holdout reports.
   - **Regressions:** all existing scope, budget, wire-guard and safety tests still pass.
9. **Stop and report.** Run every suite:
   - `test_foundation`, `test_scenarios`, `test_adapters`, `test_mcp`, `test_agent`, `test_incidents`, `test_actions` and `test_eval`
   - `test_airflow_live` and `test_recovery_live` with `-m airflow_live`
   - actionlint
   - the v1 immutability diff

   Then:
   - Record the v2 and holdout hashes.
   - Commit and record everything in STATUS.md.
   - **STOP and send Claude the commit SHA, the diff, the test output and the captured v2 and holdout evidence** for independent review.

## After Claude's implementation review (not part of this task)

Only the owner can authorize, per exact SHA:
- **One** v2 acceptance run into `eval/reports/v2/attempt-01/`, followed by `eval.gate`.
- Separately, **one** holdout run into `eval/reports/holdout/attempt-01/`.

Before each run, confirm that cumulative spend plus the $0.384 reservation is within $0.50. Report every outcome, including misses. Never retry individual cases.
