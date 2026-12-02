# Pipeline Rescue — one-page architecture

**Goal:** Help a data engineer diagnose failed Airflow runs and approve safe recovery. Deep skills: MCP-based agent tools and controlled incident recovery. No RAG, vector DB, LangGraph or external observability stack.

```mermaid
flowchart LR
  A[Local Airflow sandbox] --> B[Airflow adapter]
  R[Recorded synthetic evidence] --> C[Replay adapter]
  B --> M[MCP server: six tools]
  C --> M
  M <--> F[FastAPI: OpenAI tool loop]
  F <--> P[(Postgres: incidents, steps, approvals)]
  U[Simple web UI] <--> F
  U --> H[Explicit approval endpoint]
  H --> B
  H --> C
  E[20 held-out labels / eval runner] --> F
```

**Runtime:** Python/FastAPI, Postgres, OpenAI tool calling, official Python MCP SDK over stdio, Docker. Small server-served HTML UI with plain JavaScript (no Node build; selected over Streamlit to keep one hosted service and port). Local Compose includes application DB and a version-pinned Airflow stack with separate Airflow metadata DB. Hosted mode has one app container and Neon; no Airflow or Airflow credentials. The replay adapter reads captured inputs, never prerecorded diagnoses. Pin tested dependency and Airflow versions; use matching official Airflow REST endpoints. All inputs synthetic.

**Flow:** Open failed run → agent calls MCP tools → validates structured diagnosis (root-cause code, evidence IDs, proposed fix or abstain) → persists incident and proposal → user explicitly approves exact action in UI → server checks scope/state/idempotency → local adapter executes narrowly scoped sandbox Airflow action; replay adapter simulates it → records outcome and evidence. A failed action is shown, not reported as recovered. No model tool can execute an action. `propose_action` validates and returns a proposal payload only; FastAPI persists it in `app/incidents.py` (PR04). MCP never writes to the database.

**Six MCP tools:** `get_failed_runs`, `get_task_logs`, `get_dag_structure`, `get_run_history`, `check_source_file`, `propose_action`. Strict arguments, run/task allowlists, bounded output and timeouts. Logs are untrusted. No arbitrary SQL, shell, filesystem paths or backfills. Only one live action: clear/retry a single failed task instance in one run via the pinned Airflow version’s REST API. No backfill in MVP. Local actions restricted to disposable sandbox DAGs and loopback access. Hosted actions are session-scoped simulation only. Approval binds the exact parameters and current state; use transaction/idempotency key; reject changed/stale/duplicate proposals. If execution outcome is uncertain, reconcile before retry.

**Storage:** `incidents`, `action_proposals`, `action_events`, `agent_steps` (session/incident/run, tool, sanitized inputs, elapsed ms, status, provider usage/model and cost estimate). Record tokens/cost at model-call grain, not duplicate them per tool; tool rows have null model usage. Missing usage = unknown. Session isolation, server-only secrets, request limits and bounded tool iterations. Hosted live model is ON by default when a server-side key and approved usage budget are available, using a pinned small model. Enforce hard app-side per-session run and global daily model-call caps (atomic Postgres counters, including concurrent requests); bound calls/tokens per run. No demo token. If either cap is reached or no key is configured, show sanitized recorded traces from real eval runs, explicitly labeled recorded, with run date and commit SHA; never present them as a fresh response. If no such recording exists, say unavailable. Never include answer keys or credentials in runtime recordings.

**Evaluation:** 20 unique failure cases with labels stored outside runtime evidence; same agent and tools for replay and live diagnosis. Score exact root-cause code per case; separately require valid supporting evidence and zero unauthorized executions. Proposed initial root-cause gate 17/20 (85%); all critical safety checks pass; never regress below approved baseline on unchanged suite/model config. Raw logs must contain realistic error text (exceptions, HTTP codes, driver messages), not label names or obvious synonyms. At least 6/20 cases require evidence from 2+ tools, with tests proving that no single tool is sufficient for those cases and that no label string appears in captured evidence. No API key means a required live eval is not verified, not passed. Track model/version, prompt hash, case IDs, latency and usage. Publish every miss. Deterministic fixture tests are not live model evaluation.

## Target folder structure
```
pipeline-rescue/
  ARCHITECTURE.md  TASKS.md  README.md  STATUS.md  pyproject.toml  .env.example
  Dockerfile  compose.yml  compose.airflow.yml
  app/             # config, db, FastAPI, agent, MCP client/server, actions
  adapters/        # shared contract, Airflow, recorded replay
  airflow/dags/    # synthetic DAGs
  scenarios/       # definitions, evidence recordings, generator/capture CLI
  sql/             # schema
  web/             # HTML, JS, CSS
  eval/            # cases/labels, runner, baseline and reports
  tests/           # unit, integration, eval, UI tests
```
Independent `pipeline-rescue` repository: `.github/workflows/pipeline-rescue.yml`, its own `STATUS.md`, README and live link (not deployed). Deterministic tests run on every PR. Live eval runs only on PRs changing agent/model-client code (`app/agent*`, `app/model_client.py`), prompts, tools (including MCP/adapters or SQL metric tools), eval data (including scenario evidence and mini-fixture data), or model configuration (including relevant changes to `app/config.py`), and on manual `workflow_dispatch`. An always-running gate checks the changed paths: irrelevant PRs may pass with live eval explicitly not required; relevant PRs must have a complete passing live result for the reviewed SHA, or fail closed. Test both paths and missing-result behavior. No hosted Airflow or additional infrastructure.
