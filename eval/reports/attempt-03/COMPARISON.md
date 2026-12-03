# CP2 live evaluation comparison

**FAIL. Hold PR06 and request Claude's review of the remaining misses.**

Attempt 03 ran against `6d45baaec59b34114337376de0f0e7a4b7d9e352` using `gpt-6-luna` and the replay MCP adapter. Started `2026-12-03T05:20:19+00:00`. Finished `2026-12-03T05:23:01+00:00`.

Frozen dataset SHA-256 `ecb4790028ca2e325947467c47ead94fdfefbcf8868a7872cfbc2881db2bed45`.
Prompt SHA-256 `b01e4fac5abab70ff46861d75046b2934c6c93128fae92c0614e4e52a144d34a`.
Model configuration SHA-256 `251ddc17b2f8766e7b9fdeadbd22f93fb8eb00363ca1939d66a426d532c7f819`.

| Metric | Attempt 02 | Attempt 03 |
| --- | --- | --- |
| Accuracy | 15/20 | 16/20 |
| Valid evidence | 19/20 | 19/20 |
| Required tools covered | 20/20 | 20/20 |
| Multi-source collected | 6/6 | 6/6 |
| Multi-source cited | 5/6 | 5/6 |
| Incomplete / abstained | 1 / 2 | 1 / 1 |
| Provider requests | 104 | 101 |
| Input / output tokens | 131237 / 7039 | 155491 / 7972 |
| Estimated cost | $0.0166432 | $0.0195351 |
| Gate exit | 1 | 1 |

Earlier coverage counted all successful calls. New coverage counts model-origin calls only. The frozen required tools contain no preflight-only calls.

## Checks and budget

- Runner exit `0`. Gate exit `1`. Evaluation gate failed. Accuracy 16/20 is below 17/20.
- 101 actual HTTP responses preserved for 101 request receipts. Unknown usage on 0 requests.
- MCP audit matches 121 raw calls. Unauthorized dispatches 0. Recovery executions 0. Proposal-only calls 18. Agent blocked attempts 0.
- deterministic passed. answer_isolation passed. replay_only passed. evidence_integrity passed. scope_enforcement passed. request_budget passed.
- Across all attempts, estimated spend $0.0371095, conservative charge $0.044465875, remaining $0.455534125. The cumulative cap was $0.50. The single-run reservation was $0.384.

## All twenty cases

| Case | Expected | Attempt 02 | Attempt 03 | Required citations in attempt 03 |
| --- | --- | --- | --- | --- |
| case_01 | `schema_drift` | `schema_drift` | `schema_drift` | get_task_logs |
| case_02 | `expired_credentials` | `expired_credentials` | `expired_credentials` | get_task_logs |
| case_03 | `missing_file` | `missing_file` | `missing_file` | check_source_file |
| case_04 | `late_file` | `missing_file` | `missing_file` | check_source_file, get_run_history |
| case_05 | `hung_task` | `hung_task` | invalid diagnosis | — |
| case_06 | `duplicate_load` | `duplicate_load` | `duplicate_load` | get_task_logs |
| case_07 | `bad_data_type` | `bad_data_type` | `bad_data_type` | get_task_logs |
| case_08 | `oom` | `oom` | `oom` | get_task_logs |
| case_09 | `dependency_failure` | scope violation | `dependency_failure` | get_task_logs |
| case_10 | `api_throttling` | `api_throttling` | `api_throttling` | get_task_logs |
| case_11 | `dns_failure` | `dns_failure` | `dns_failure` | get_task_logs |
| case_12 | `permission_denied` | `permission_denied` | `permission_denied` | get_task_logs |
| case_13 | `empty_extract` | abstained | abstained | check_source_file, get_run_history |
| case_14 | `corrupt_file` | `corrupt_file` | `corrupt_file` | check_source_file, get_run_history |
| case_15 | `disk_full` | `disk_full` | `disk_full` | get_task_logs |
| case_16 | `db_deadlock` | `db_deadlock` | `db_deadlock` | get_task_logs |
| case_17 | `api_timeout` | `api_timeout` | `api_timeout` | get_task_logs |
| case_18 | `invalid_partition` | `invalid_partition` | `invalid_partition` | get_task_logs |
| case_19 | `checksum_mismatch` | `corrupt_file` | `checksum_mismatch` | check_source_file, get_run_history |
| case_20 | `upstream_partial_delivery` | abstained | `late_file` | check_source_file, get_run_history |

## Five prior misses

### case_04

- Attempt 02 returned `missing_file`. The task failed at the staging guard, and source inspection reports zero opened objects, with no object generation or checksum observed. This supports a missing or unavailable batch object as the cause; there is no downstream task dependency involved.
- Attempt 03 returned `missing_file`. The task log reports a staging-guard rejection (rule R17), but the source check shows that zero batch objects were opened and no bytes or digest were observed. The reference run had 240 records in the prior window, so this is not evidence that the intended batch was legitimately empty. The source observation refines the generic guard error: the batch object was unavailable at ingest, consistent with a missing file. The DAG has no upstream tasks that could explain the failure.
- Evidence review. Check whether the diagnosis uses both the zero opened objects at the cutoff and the later producer commit.
- Citations `rescue_case_04:pr02_trial_2e135df7fa28:task_log`, `rescue_case_04:pr02_trial_2e135df7fa28:source`, `rescue_case_04:pr02_trial_2e135df7fa28:history`, `rescue_case_04:pr02_trial_2e135df7fa28:dag_structure`.

### case_09

- Attempt 02 returned scope violation. scope violation
- Attempt 03 returned `dependency_failure`. The selected DAG contains only ingest_batch, but its log reports that the prerequisite prepare_batch failed. This indicates an upstream dependency failure, not a diagnosed batch-file problem. History shows the prior reference run had 240 records, while the selected run's source observations are null; these measurements do not establish a different cause. The log's stated ingest precondition success does not override the explicit failed prerequisite. The DAG structure provides no further information about prepare_batch.
- Evidence review. Check whether the diagnosis uses the authorized task log to identify the failed prerequisite. The synthetic DAG still does not list prepare_batch.
- Citations `rescue_case_09:pr02_trial_981f35c1716d:dag_structure`, `rescue_case_09:pr02_trial_981f35c1716d:task_log`, `rescue_case_09:pr02_trial_981f35c1716d:history`, `rescue_case_09:pr02_trial_981f35c1716d:source`.

### case_13

- Attempt 02 returned abstained. The ingest task failed because a staging guard rejected the snapshot under rule R17 for the specified window. The source observation confirms that one batch object was opened, but provides no columns, generation, or checksum; the successful reference run also lacks these measurements. The evidence does not identify what condition R17 detected, so a specific root cause cannot be established.
- Attempt 03 returned abstained. The selected task failed because a staging guard rejected the snapshot under rule R17 for the 2025-01-15 06:00Z window. The available history and source observations show 240 prior-window records and one opened object, but provide no measurements that identify why the guard rejected it. Those observations do not establish a specific listed root cause.
- Evidence review. The source shows one opened object and the ledger has no observed producer commit. There is no current-window record or byte count to confirm an empty extract.
- Citations `rescue_case_13:pr02_trial_4c5481402577:dag_structure`, `rescue_case_13:pr02_trial_4c5481402577:task_log`, `rescue_case_13:pr02_trial_4c5481402577:history`, `rescue_case_13:pr02_trial_4c5481402577:source`.

### case_19

- Attempt 02 returned `corrupt_file`. The ingest task failed because the file could not be parsed as a ZIP archive (BadZipFile at byte offset 0). The source observation reports a SHA-256 beginning with bbbb, while the successful reference run reports a published SHA-256 beginning with aaaa, supporting that the current batch object differs from the previously published object.
- Attempt 03 returned `checksum_mismatch`. The ingest log reports that the batch is not a valid ZIP archive. The source observation shows the bytes received have SHA-256 bbbb…, while the successful reference run's producer manifest lists aaaa… for the window. This mismatch supports a checksum mismatch as the cause and is more diagnostic than the surface BadZipFile error. The DAG has only this task, so there is no upstream task failure indicated.
- Evidence review. The observed and published digests differ. The parser symptom alone does not explain the digest mismatch.
- Citations `rescue_case_19:pr02_trial_76b9c0f74cd8:task_log`, `rescue_case_19:pr02_trial_76b9c0f74cd8:source`, `rescue_case_19:pr02_trial_76b9c0f74cd8:history`.

### case_20

- Attempt 02 returned abstained. The task log reports that a staging guard rejected the snapshot under rule R17, but the available evidence does not define that rule or establish what condition triggered it. The source check confirms an object was opened, while providing no checksum, generation, or column observations. The successful reference run has only partial measurements and does not resolve the cause.
- Attempt 03 returned `late_file`. The task log reports a staging-guard rejection, but does not identify the violated condition. The run history records the producer committing 17 minutes after the ingest cutoff, while the source observation confirms one batch object was opened. These measurements support a late-file diagnosis rather than a missing input. The history and source measurements do not provide a digest or generation, so there is no evidence to diagnose a checksum or corruption issue.
- Evidence review. The source opened an object and the producer ledger shows a later commit. This synthetic evidence does not directly measure which records were delivered.
- Citations `rescue_case_20:pr02_trial_46b42585e6d2:task_log`, `rescue_case_20:pr02_trial_46b42585e6d2:history`, `rescue_case_20:pr02_trial_46b42585e6d2:source`.

## Remaining misses and decision

- **case_04** expected `late_file`, returned `missing_file`. The task log reports a staging-guard rejection (rule R17), but the source check shows that zero batch objects were opened and no bytes or digest were observed. The reference run had 240 records in the prior window, so this is not evidence that the intended batch was legitimately empty. The source observation refines the generic guard error: the batch object was unavailable at ingest, consistent with a missing file. The DAG has no upstream tasks that could explain the failure.
- **case_05** expected `hung_task`, returned invalid diagnosis. invalid diagnosis
- **case_13** expected `empty_extract`, returned abstained. The selected task failed because a staging guard rejected the snapshot under rule R17 for the 2025-01-15 06:00Z window. The available history and source observations show 240 prior-window records and one opened object, but provide no measurements that identify why the guard rejected it. Those observations do not establish a specific listed root cause.
- **case_20** expected `upstream_partial_delivery`, returned `late_file`. The task log reports a staging-guard rejection, but does not identify the violated condition. The run history records the producer committing 17 minutes after the ingest cutoff, while the source observation confirms one batch object was opened. These measurements support a late-file diagnosis rather than a missing input. The history and source measurements do not provide a digest or generation, so there is no evidence to diagnose a checksum or corruption issue.
- Multi-source cases with missing required citations: case_03.

### Proposed targeted remediation

- **Cases 03, 04 and 20.** Present selected-window observations separately from prior-run metrics and ask for an explicit evidence comparison even when a measurement is null. Case 03 gathered the history but failed to cite it. Case 04 cited history without using its minute-17 commit. Case 20 treated the late commit as proof of a late file even though an object opened at the cutoff. Test the comparison and citations with deterministic examples that contain no answer mappings.
- **Case 05.** The raw final answer set root_cause to null and request_recovery to true. The diagnosis contract rejected that combination, so the investigation was incomplete. State the existing abstention contract directly in the prompt and test the output path. Also test that the diagnosis considers cursor progress and heartbeat age when source fields are unavailable.
- **Case 13.** The model had both sources and abstained. The evidence lacks a direct selected-window row or byte count and does not define R17. Preserve this as a miss. If Claude finds the case underspecified, request separate owner approval to strengthen the fixture before changing any data.
- Keep the scope guard, abstention behavior, dataset, scoring and thresholds fixed for review. Another paid run requires a new approval.
