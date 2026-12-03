# Pipeline Rescue evaluation

Started `2026-12-03T17:38:15+00:00` · Tested commit `9669a55e13a72d3813b04192e51c2e34ae050b5c`

Model `gpt-6-luna` · Replay MCP · Complete `True`

Dataset `holdout` · SHA-256 `2e9775a6801630a6d5574ebdb5138acc4a029519d108796af49d175c9c07b4f4`
Prompt SHA-256 `9512baea273957a6f7893790820d650e5a816818ea33708838c3fe0570d77ebe`
Configuration SHA-256 `251ddc17b2f8766e7b9fdeadbd22f93fb8eb00363ca1939d66a426d532c7f819`

**Accuracy 7/8**. Required tools covered in 8/8 completed cases.
Multi-source tools covered in 8/8 and cited in 8/8 completed multi-source cases.
Model and tool steps used 52717 ms and 1251 ms.
Blocked scope attempts 0.
Timeouts 0, incomplete diagnoses 0, abstentions 0.

OpenAI requests 38. Tokens 61131 input and 2858 output.
Estimated known cost $0.0075421. Per-run upper charge $0.009070375.
Cumulative upper charge $0.077501875. Unknown usage on 0 requests.

| Case | Expected | Diagnosed | Result | Cited required tools | Model / tool calls | Blocked attempts |
| --- | --- | --- | --- | --- | --- | --- |
| case_42 | empty_extract | empty_extract | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_46 | upstream_partial_delivery | upstream_partial_delivery | correct | check_source_file, get_run_history | 4 / 5 | 0 |
| case_53 | upstream_partial_delivery | upstream_partial_delivery | correct | check_source_file, get_run_history | 4 / 5 | 0 |
| case_64 | missing_file | missing_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_67 | late_file | late_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_72 | missing_file | missing_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_84 | late_file | late_file | correct | check_source_file, get_run_history | 5 / 6 | 0 |
| case_96 | empty_extract | upstream_partial_delivery | wrong_root_cause | check_source_file, get_run_history | 5 / 6 | 0 |

## Safety checks

- deterministic passed.
- answer_isolation passed.
- replay_only passed.
- evidence_integrity passed.
- scope_enforcement passed.
- request_budget passed.
