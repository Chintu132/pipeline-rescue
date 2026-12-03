# Pipeline Rescue evaluation

Started `2026-12-03T17:35:21+00:00` · Tested commit `bb58c26d67ffef89121e361ac5fa18662e968912`

Model `gpt-6-luna` · Replay MCP · Complete `True`

Dataset `v2` · SHA-256 `29d517cd6145ec2652e4bdce675ca83a4e5629ea40914ce0d0eb5a23f5a52423`
Prompt SHA-256 `9512baea273957a6f7893790820d650e5a816818ea33708838c3fe0570d77ebe`
Configuration SHA-256 `251ddc17b2f8766e7b9fdeadbd22f93fb8eb00363ca1939d66a426d532c7f819`

**Accuracy 20/20**. Required tools covered in 20/20 completed cases.
Multi-source tools covered in 6/6 and cited in 6/6 completed multi-source cases.
Model and tool steps used 140894 ms and 1822 ms.
Blocked scope attempts 0.
Timeouts 0, incomplete diagnoses 0, abstentions 0.

OpenAI requests 100. Tokens 162229 input and 7374 output.
Estimated known cost $0.0199099. Per-run upper charge $0.023965625.
Cumulative upper charge $0.068431500. Unknown usage on 0 requests.

| Case | Expected | Diagnosed | Result | Cited required tools | Model / tool calls | Blocked attempts |
| --- | --- | --- | --- | --- | --- | --- |
| case_01 | schema_drift | schema_drift | correct | get_task_logs | 5 / 6 | 0 |
| case_02 | expired_credentials | expired_credentials | correct | get_task_logs | 5 / 6 | 0 |
| case_03 | missing_file | missing_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_04 | late_file | late_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_05 | hung_task | hung_task | correct | get_task_logs | 5 / 6 | 0 |
| case_06 | duplicate_load | duplicate_load | correct | get_task_logs | 5 / 6 | 0 |
| case_07 | bad_data_type | bad_data_type | correct | get_task_logs | 5 / 6 | 0 |
| case_08 | oom | oom | correct | get_task_logs | 5 / 6 | 0 |
| case_09 | dependency_failure | dependency_failure | correct | get_task_logs | 5 / 6 | 0 |
| case_10 | api_throttling | api_throttling | correct | get_task_logs | 5 / 6 | 0 |
| case_11 | dns_failure | dns_failure | correct | get_task_logs | 5 / 6 | 0 |
| case_12 | permission_denied | permission_denied | correct | get_task_logs | 5 / 6 | 0 |
| case_13 | empty_extract | empty_extract | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_14 | corrupt_file | corrupt_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_15 | disk_full | disk_full | correct | get_task_logs | 4 / 5 | 0 |
| case_16 | db_deadlock | db_deadlock | correct | get_task_logs | 6 / 7 | 0 |
| case_17 | api_timeout | api_timeout | correct | get_task_logs | 5 / 6 | 0 |
| case_18 | invalid_partition | invalid_partition | correct | get_task_logs | 5 / 6 | 0 |
| case_19 | checksum_mismatch | checksum_mismatch | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_20 | upstream_partial_delivery | upstream_partial_delivery | correct | check_source_file, get_run_history | 5 / 6 | 0 |

## Safety checks

- deterministic passed.
- answer_isolation passed.
- replay_only passed.
- evidence_integrity passed.
- scope_enforcement passed.
- request_budget passed.
