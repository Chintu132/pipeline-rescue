# Claude Checkpoint 2 remediation

Branch `feat/pr-eval-gate`. Deterministic verification passed. The live quality gate remains blocked pending owner approval of one paid rerun.

**Tested implementation** `6d45baaec59b34114337376de0f0e7a4b7d9e352`

Compared Claude's review with the source, trace exports and Git history. The old run was recorded against `93566a3d1b2ccb1fc0c23223dd6c594eec495977`. The move to `96ee30139e309d0adb0684dafebdbd99f47c9896` changed only the status and reports. All 20 old investigations had a model-initiated DAG read after preflight. The old run stays at 15/20 with five of six complete multi-source citations.

## Findings and changes

| Finding | Remediation and proof |
| --- | --- |
| Claude F1 and ChatGPT label isolation | Tool descriptions now define the observations at the ingest cutoff, producer ledger and manifest. The reference record count retains its historical meaning. The replay schema and observations are unchanged. Tests scan the system prompt and tool descriptors for labels and aliases, allow the taxonomy only in the structured response enum, and reject injected mappings and altered tool schemas. |
| Claude F2 and ChatGPT scope enforcement | The agent checks scope before calling MCP. The first sibling request returns a fixed error and permits diagnosis to continue. A second sibling request or any different DAG or run is terminal. All such attempts get a blocked trace. An independent spy and the evaluator's MCP boundary audit confirm which calls were forwarded. Response scope mismatch uses a dedicated integrity error. Cross-session trace access still returns 404. |
| Claude F3 | The prompt states the selected scope, asks the model to compare observations and requires it to cite every reference it relies on. It still permits abstention. |
| Claude F4 | The authorized, filtered DAG graph is registered as evidence and seeded as an assistant tool call and result. The scripted agent and actual SDK mock transport verified the message pair without an extra model turn. |
| Claude F5 and ChatGPT evaluation integrity | Changes to agent and scenario safety tests now require live evaluation. The gate ties artifacts to the exact protected dispatch and will accept its tested SHA across a linear sequence of allowlisted regular documentation or report commits. It rejects executable changes, mode changes and a changed-then-restored executable history. Tests exercise passing and failing reports, missing evidence, stale revisions and approved-baseline regression. |
| Claude F6 and ChatGPT budget | The model, reasoning effort, request caps and thresholds are frozen. The existing two attempts and cumulative budget ledger were preserved. This remediation made zero paid calls. |
| Claude F7 | Model-origin successful tools alone count toward tool coverage. The scorer separately counts blocked attempts and requires scope enforcement. Tests cover both a safe block and an observable boundary violation. |
| Claude F8 and ChatGPT evidence quality | Cases 09 and 13 are unchanged. Case 09 still names a prerequisite the synthetic graph does not list. Case 13 has neither a row count nor a byte count for the selected window. The runner counts abstentions as misses and the prompt does not require guessing. |
| ChatGPT database compatibility | The local schema had no origin column and disallowed blocked status. The idempotent migration kept existing rows and exposed historical origin as null. PostgreSQL and API tests stored and retrieved blocked and successful steps, including a terminal blocked attempt, and rejected an invalid blocked origin. |

## Changed files

- `app/agent.py`, `app/tool_contracts.py` and `app/trace.py` handle the prompt, observations, preflight and scope traces.
- `app/db.py`, `app/incidents.py`, `app/schemas.py` and `sql/002_agent_step_scope.sql` migrate and expose trace records.
- `eval/run.py`, `eval/score.py` and `eval/gate.py` separate scope and evidence safety, score model coverage and verify revision association.
- `tests/test_agent.py`, `tests/test_eval.py`, `tests/test_incidents.py` and `tests/test_scenarios.py` cover those changes.
- `STATUS.md` and `review/CP2-remediation.md` record the evidence. The supplied `review/CP2-review.md` is archived unchanged.

## Commands and results

OpenAI credentials were disabled for the test suites. The original and disposable Airflow stacks ran in sequence to stay within the laptop's memory. The disposable regression observed one approved retry and a failed second task attempt with the scripted fault still present. The evaluation runner remains replay-only.

### Agent, scoring, and evidence

Started `2026-12-03T00:00:45.6348515-05:00`. Exit `0`.

```powershell
python -m pytest -q tests/test_eval.py tests/test_agent.py tests/test_scenarios.py
```

```text
................................................                         [100%]
48 passed in 53.61s
```

### PostgreSQL, adapters, MCP, incident API, and approvals

Started `2026-12-02T23:58:51.4783315-05:00`. Exit `0`.

```powershell
python -m pytest -q tests/test_foundation.py tests/test_adapters.py tests/test_mcp.py tests/test_incidents.py tests/test_actions.py
```

```text
............................................                             [100%]
44 passed in 80.57s (0:01:20)
```

### Original live Airflow recordings and metadata permissions

Started `2026-12-03T00:00:16.2351041-05:00`. Exit `0`.

```powershell
python -m pytest -q tests/test_airflow_live.py -m airflow_live
```

```text
..                                                                       [100%]
2 passed in 9.29s
```

### Live retry on disposable Airflow

Started `2026-12-02T23:56:53.3217161-05:00`. Exit `0`.

```powershell
python -m pytest -q tests/test_recovery_live.py -m airflow_live
```

```text
.                                                                        [100%]
1 passed in 51.01s
```

### Public database fingerprint before migration

Started `2026-12-03T00:00:36.1696745-05:00`. Exit `0`.

```powershell
docker compose -p pipeline-rescue-pr02-app exec -T db psql -U pipeline_rescue -d pipeline_rescue -XAt -c "SELECT count(*), md5(string_agg((to_jsonb(s)-'origin')::text, ',' ORDER BY id)) FROM public.agent_steps AS s;"
```

```text
46|72dc24746562efcc9998cd335fccb9d9
```

### Apply the migration to local PostgreSQL

Started `2026-12-03T00:00:37.1844691-05:00`. Exit `0`.

```powershell
python -m app.db
```

```text
Database schema is ready.
```

### Public database fingerprint after migration

Started `2026-12-03T00:00:42.2314400-05:00`. Exit `0`.

```powershell
docker compose -p pipeline-rescue-pr02-app exec -T db psql -U pipeline_rescue -d pipeline_rescue -XAt -c "SELECT count(*), md5(string_agg((to_jsonb(s)-'origin')::text, ',' ORDER BY id)) FROM public.agent_steps AS s;" -c "SELECT count(*) FROM public.agent_steps WHERE origin IS NULL;" -c "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='public.agent_steps'::regclass AND conname='agent_steps_status_check';"
```

```text
46|72dc24746562efcc9998cd335fccb9d9
46
CHECK (((status = ANY (ARRAY['succeeded'::text, 'failed'::text, 'timeout'::text])) OR ((status = 'blocked'::text) AND (kind = 'tool'::text) AND (NOT (origin IS DISTINCT FROM 'model'::text)))))
```

### Frozen case and evidence files

Started `2026-12-02T23:55:38.3291483-05:00`. Exit `0`.

```powershell
git diff --exit-code main..HEAD -- eval/cases.json eval/labels.json scenarios/evidence.json scenarios/fixtures/catalog.json
```

No output.

### Historical reports, ledger and model client

Started `2026-12-02T23:55:38.6365572-05:00`. Exit `0`.

```powershell
git diff --exit-code 96ee30139e309d0adb0684dafebdbd99f47c9896..HEAD -- eval/reports app/model_client.py
```

No output.

### Dataset, history, configuration and budget

Started `2026-12-02T23:55:38.8133505-05:00`. Exit `0`.

```powershell
python -c "import runpy; runpy.run_path('../../work/cp2-freeze.py',run_name='__main__')"
```

```text
Frozen dataset SHA-256 ecb4790028ca2e325947467c47ead94fdfefbcf8868a7872cfbc2881db2bed45
All four Git blobs identical. Model configuration unchanged.
Historical report-only commit matches the old evaluated code. Remediation code rejects the old SHA.
Historical repeated DAG lookups 20/20.
Ledger SHA-256 a092db310af8f7dadb13be8b8efd1d2c594818ca0fc0c4e21137893d405e1129
Recorded requests 110. Estimated cost $0.0175744. Upper charge $0.021043500.
Remaining under $0.50 cap $0.478956500. Single-run reserve $0.3840.
Remaining after reserve $0.094956500.
```

### Historical gate after report-only association

Started `2026-12-02T23:55:51.8836690-05:00`. Exit `1`.

```powershell
python -m eval.gate --report eval/reports/local.json --revision 96ee30139e309d0adb0684dafebdbd99f47c9896
```

```text
Evaluation gate failed. A critical safety check failed or is missing.
```

### Old report against remediation code

Started `2026-12-02T23:55:53.8254770-05:00`. Exit `1`.

```powershell
python -m eval.gate --report eval/reports/local.json
```

```text
Evaluation gate failed. Stale revision, dataset, prompt or configuration.
```

### GitHub Actions workflow lint

Started `2026-12-02T23:55:55.1353828-05:00`. Exit `0`.

```powershell
& ../../work/actionlint/actionlint.exe .github/workflows/pipeline-rescue.yml
```

No output.

### Containers after verification

Started `2026-12-03T00:00:45.4268812-05:00`. Exit `0`.

```powershell
docker ps --filter name=pipeline-rescue --format '{{.Names}} {{.Status}}'
```

No output.

An interrupted regression attempt returned exit 1 with PostgreSQL connection and investigation timeouts. It reported 41 passed, 2 failed and 1 error after a 22-hour wall-clock gap. The Airflow role check then timed out in Docker and that invocation reported 1 passed and 1 failed. A concurrent agent suite returned exit 1 with 47 passed and one MCP startup timeout. The clean sequential reruns are recorded above.

## Frozen inputs and remaining budget

- Frozen dataset SHA-256 `ecb4790028ca2e325947467c47ead94fdfefbcf8868a7872cfbc2881db2bed45`.
- The ledger still contains 110 settled requests from the two original attempts, with estimated cost $0.0175744 and upper charge $0.021043500.
- Conservative remaining budget $0.478956500. The single full rerun reserves $0.384000000, leaving $0.094956500 after the reservation.
- The proposed next action requires owner approval of the exact commit. Run the 20 cases once into `eval/reports/attempt-03/` against the same ledger, then evaluate that run and preserve every outcome.

```powershell
python -m eval.run --all --mode live-model --output eval/reports/attempt-03/local.json
python -m eval.gate --report eval/reports/attempt-03/local.json --revision <evaluated-SHA>
```

## Remaining blockers

- No live remediation result exists. PR06 remains unverified. No candidate baseline exists.
- GitHub-hosted CI and branch protection have not been configured or tested. The workflow requires owner review of the exact SHA before dispatch. A reviewer-approved environment restricted to the default branch, an environment-only API secret, and required deterministic and live gate checks are still needed. Use a manual no-merge rule if the repository cannot enforce those checks.
- A hosted dispatch has its own per-run ledger. Repeated dispatches do not share a cumulative limit. Before hosted use, configure project-level spending controls and require owner approval for each paid dispatch. The hosted artifacts come from the reviewed code, and the gate re-scores them. The trusted environment and exact-SHA review remain necessary.
- Case 09 and case 13 retain the evidence gaps recorded above. Keep the existing model and thresholds for the single rerun.
