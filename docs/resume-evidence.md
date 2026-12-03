# Portfolio claims and their evidence

Pipeline Rescue is a synthetic Airflow incident demo with testable diagnosis, recovery and spending controls. Use the claims below as project descriptions. Say **Not deployed** until a hosted URL has been verified for the exact release and approved for sharing.

| Example resume bullet | Evidence |
| --- | --- |
| Built an Airflow failure workbench using FastAPI, PostgreSQL and six scoped MCP tools. Integrated OpenAI tool calling and persisted validated diagnoses, citations and investigation traces. | [Architecture and investigation flow](../README.md#architecture), [agent and MCP implementation](../app/agent.py), [trace schema](../sql/001_schema.sql) |
| Implemented approval-controlled retries with session isolation, stale-state checks and an audit trail. Verified one real task retry in a disposable Airflow sandbox and exercised simulated recovery in Compose. | [Recovery service](../app/actions.py), [local retry test](../tests/test_recovery_live.py), [actual verification results](../STATUS.md) |
| Added atomic per-session and daily model-budget reservations with read-only recorded fallback. Built an offline regression replay that reproduced 100 provider responses and 120 MCP calls. | [Budget implementation](../app/demo_limits.py), [browser and API regression tests](../tests/test_hosted_mode.py), [recorded-response replay](../tests/test_recorded_replay.py) |

## Evaluation claims

Two retained v2 live runs on the synthetic benchmark scored **20/20 and 19/20 diagnoses** and **6/6 and 5/6 required multi-source citations**. The second run failed its original gate. Both recorded all six safety checks passing, zero unauthorized MCP dispatches and zero recovery executions. The separate holdout scored **7/8** with **8/8** citations. Keep the sample sizes, dataset labels and failed citation visible.

[Evaluation policy and original outcomes](../eval/POLICY.md) · [Latest v2 attempt](../eval/reports/v2/attempt-02/EVAL_REPORT.md)

## Recruiter summary

“I built a workbench for investigating failed data pipelines. It combines Airflow evidence, a tool-using AI agent, and a separate approval step for recovery. I can show a repeatable recorded investigation and explain where the model missed evidence. Everything shown uses synthetic incidents and has been verified locally.”
