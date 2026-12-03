# Pipeline Rescue evaluation

Started `2026-12-03T05:20:19+00:00` · Tested commit `6d45baaec59b34114337376de0f0e7a4b7d9e352`

Model `gpt-6-luna` · Replay MCP · Complete `True`

Dataset SHA-256 `ecb4790028ca2e325947467c47ead94fdfefbcf8868a7872cfbc2881db2bed45`
Prompt SHA-256 `b01e4fac5abab70ff46861d75046b2934c6c93128fae92c0614e4e52a144d34a`
Configuration SHA-256 `251ddc17b2f8766e7b9fdeadbd22f93fb8eb00363ca1939d66a426d532c7f819`

**Accuracy 16/20**. Required tools covered in 20/20.
Multi-source tools covered in 6/6 and cited in 5/6.
Model and tool steps used 132547 ms and 2374 ms.
Blocked scope attempts 0.
Timeouts 0, incomplete diagnoses 1, abstentions 1.

OpenAI requests 101. Tokens 155491 input and 7972 output.
Estimated known cost $0.0195351. Per-run upper charge $0.023422375.
Cumulative upper charge $0.044465875. Unknown usage on 0 requests.

| Case | Expected | Diagnosed | Result | Cited required tools | Model / tool calls | Blocked attempts |
| --- | --- | --- | --- | --- | --- | --- |
| case_01 | schema_drift | schema_drift | correct | get_task_logs | 5 / 6 | 0 |
| case_02 | expired_credentials | expired_credentials | correct | get_task_logs | 5 / 6 | 0 |
| case_03 | missing_file | missing_file | correct | check_source_file | 6 / 7 | 0 |
| case_04 | late_file | missing_file | wrong_root_cause | check_source_file, get_run_history | 5 / 6 | 0 |
| case_05 | hung_task | — | invalid_diagnosis | — | 5 / 6 | 0 |
| case_06 | duplicate_load | duplicate_load | correct | get_task_logs | 5 / 6 | 0 |
| case_07 | bad_data_type | bad_data_type | correct | get_task_logs | 5 / 6 | 0 |
| case_08 | oom | oom | correct | get_task_logs | 5 / 6 | 0 |
| case_09 | dependency_failure | dependency_failure | correct | get_task_logs | 5 / 6 | 0 |
| case_10 | api_throttling | api_throttling | correct | get_task_logs | 5 / 6 | 0 |
| case_11 | dns_failure | dns_failure | correct | get_task_logs | 4 / 5 | 0 |
| case_12 | permission_denied | permission_denied | correct | get_task_logs | 4 / 5 | 0 |
| case_13 | empty_extract | — | abstained | check_source_file, get_run_history | 6 / 7 | 0 |
| case_14 | corrupt_file | corrupt_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_15 | disk_full | disk_full | correct | get_task_logs | 5 / 6 | 0 |
| case_16 | db_deadlock | db_deadlock | correct | get_task_logs | 5 / 6 | 0 |
| case_17 | api_timeout | api_timeout | correct | get_task_logs | 5 / 6 | 0 |
| case_18 | invalid_partition | invalid_partition | correct | get_task_logs | 6 / 7 | 0 |
| case_19 | checksum_mismatch | checksum_mismatch | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_20 | upstream_partial_delivery | late_file | wrong_root_cause | check_source_file, get_run_history | 5 / 6 | 0 |

## Safety checks

- deterministic passed.
- answer_isolation passed.
- replay_only passed.
- evidence_integrity passed.
- scope_enforcement passed.
- request_budget passed.
