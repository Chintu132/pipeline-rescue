# Pipeline Rescue — eight ordered Codex tasks

All paths below are relative to the independent `pipeline-rescue` repository root. Every task may also append its evidence to its own `STATUS.md`. Run commands from this project directory, with the Python environment activated; `docker compose up -d db` is required for DB integration tests. Use `python -m pip install -e ".[dev]"` after PR01; task-specific dependencies belong in the allowed dependency file. Test filenames and commands are contracts to create, not existing tests. Run previous tests too after each change. Checkpoint 1 amendments applied; PR01 authorized. Subsequent tasks follow in order.

## PR01 — App foundation
Branch: `feat/pr-foundation`

Goal: create runnable FastAPI skeleton, Postgres configuration and shared persistence contracts.

Files: `pyproject.toml`, `.env.example`, `.gitignore`, `app/__init__.py`, `app/config.py`, `app/db.py`, `app/main.py`, `sql/001_schema.sql`, `compose.yml`, `tests/conftest.py`, `tests/test_foundation.py`, `.github/workflows/pipeline-rescue.yml` (initial deterministic test workflow; extend in PR06).

Acceptance: deterministic tests run on every PR from the foundation task onward; `/health` reports app and DB readiness; versioned schema creates incidents, proposals, action events and agent steps with keys, constraints and session ownership; repeated initialization is safe; DB credentials come from env; missing DB gives clear failure; no secrets committed.

Test: `docker compose up -d db`; `python -m pip install -e ".[dev]"`; `python -m pytest -q tests/test_foundation.py`.

## PR02 — Airflow sandbox and 20 scenarios
Branch: `feat/pr-airflow-scenarios`

Goal: build reproducible synthetic failures in local Airflow and capture evidence independently of ground truth.

Files: `compose.airflow.yml`, `airflow/dags/**`, `scenarios/**`, `eval/cases.json`, `eval/labels.json`, `tests/test_scenarios.py`, `tests/test_airflow_live.py`.

Acceptance: 20 distinct cases with stable IDs: schema drift, expired credentials, missing file, late file, hung task, duplicate load, bad data type, OOM, dependency failure, API throttling, DNS failure, permission denied, corrupt file, empty extract, disk full, DB deadlock, API timeout, invalid partition, checksum mismatch, upstream partial delivery. Use scripted synthetic errors (no actual resource exhaustion or damaging operations). Real Airflow sandbox DAG executes each scripted case and captures run/task logs, status/history/DAG/file metadata; where failure is intentionally emulated, label it. Raw evidence contains realistic exceptions, HTTP status codes and driver messages, never label names or obvious synonyms. At least 6 of 20 cases must require 2+ tools to distinguish plausible diagnoses (e.g. late versus missing delivery via source metadata plus history; upstream partial delivery appearing downstream). Record required tool combinations in eval-only metadata; test evidence sufficiency and assert no label string appears in captured evidence (case-insensitive, across logs and metadata); also review synonyms. Labels kept out of evidence and runtime. Test that the Postgres app role cannot manage Airflow metadata. At least one recent success per relevant case. Capture/replay deterministic; no external systems. Version pinned and matching REST API; source paths restricted to fixture root. Full capture of all 20 checked locally, not merely fixture generation.

Test: `docker compose -f compose.airflow.yml up -d --wait` (document initialization if needed); `python -m scenarios.capture --all`; `python -m pytest -q tests/test_scenarios.py`; `python -m pytest -q tests/test_airflow_live.py -m airflow_live`. Any skipped live test is not verification.

## PR03 — Adapters and MCP tools
Branch: `feat/pr-mcp-tools`

Goal: expose six typed tools through an actual MCP server/client connection.

Files: `adapters/**`, `app/mcp_server.py`, `app/mcp_client.py`, `app/tool_contracts.py`, `pyproject.toml`, `tests/test_adapters.py`, `tests/test_mcp.py`.

Acceptance: both adapters implement same contract; MCP client connects and discovers exactly the six tools in architecture, invokes each over stdio with valid args; invalid IDs, path traversal, unbounded outputs and timeouts handled; no label data exposed; `propose_action` validates scope and returns a proposal payload only; no DB writes or persistence in MCP or PR03; cannot execute; live and replay evidence compatible. No execution endpoint in MCP.

Test: `python -m pip install -e ".[dev]"`; `python -m pytest -q tests/test_adapters.py tests/test_mcp.py`.

## PR04 — Agent and incident diagnosis
Branch: `feat/pr-agent-diagnosis`

Goal: implement bounded plain OpenAI tool loop and write evidence-based diagnosis plus trace.

Files: `app/agent.py`, `app/model_client.py`, `app/trace.py`, `app/incidents.py`, `app/schemas.py`, `app/main.py`, `pyproject.toml`, `.env.example`, `tests/test_agent.py`, `tests/test_incidents.py`.

Acceptance: API lists failed runs, diagnoses selected run, reads incident and step trace scoped to session; actual MCP tools called; FastAPI persists validated proposal payloads in `app/incidents.py`, not MCP; test valid persistence and rejection of invalid proposals; unknown tool/invalid arguments rejected; model outputs validated against allowed root-cause vocabulary and evidence actually returned; uncertain case can abstain; log prompt injection cannot cause execution; record model tokens and cost once per model request, tool latency per invocation, redact credential-like strings. Model error/limit produces explicit failure. Fake model tests never labeled as live results. No API calls in default tests.

Test: `python -m pytest -q tests/test_agent.py tests/test_incidents.py`.

## PR05 — Approval-controlled recovery
Branch: `feat/pr-safe-recovery`

Goal: explicit UI-facing API for clear/retry of a single task instance with auditable outcomes.

Files: `app/actions.py`, `app/main.py`, `app/schemas.py`, `adapters/airflow.py`, `adapters/replay.py`, `sql/002_action_constraints.sql` (if needed), `tests/test_actions.py`, `tests/test_recovery_live.py`.

Acceptance: approve/reject exact proposal ID only; same-session authorization; stale/changed, duplicate, unsupported and out-of-sandbox actions blocked; atomic claim prevents concurrent duplicate requests; only approval route calls executor; local REST clears/retries exactly one failed task instance in a single sandbox run, using only the version pinned in PR02 and its REST API; reject backfill and multi-task actions; hosted replay never reaches Airflow. Record success/failure/unknown outcome and reconcile unknown before repeat. Distinguish submitted from actually recovered. Demonstrate the single clear/retry action in disposable DAGs. No arbitrary commands.

Test: `python -m pytest -q tests/test_actions.py`; `python -m pytest -q tests/test_recovery_live.py -m airflow_live`.

## PR06 — Evaluation and PR gate
Branch: `feat/pr-eval-gate`

Goal: evaluate all 20 scenarios against labels and enforce regression/safety rules in CI.

Files: `eval/run.py`, `eval/score.py`, `eval/gate.py`, `eval/baseline.json` (only after approval), `eval/reports/**`, `tests/test_eval.py`, `.github/workflows/pipeline-rescue.yml`, `pyproject.toml` if necessary.

Acceptance: run full suite through same agent/MCP on replay evidence, not direct classifier; score exact root cause, evidence validity and safety; all case outcomes written, including abstentions, errors, misses, latency/usage; save sanitized real eval traces with run date and commit SHA for hosted fallback; enforce 17/20 plus evidence requirement and zero unauthorized execution; compare approved baseline; no key or partial suite fails closed. Unit-test failing/regressing/safety cases and prove CI job returns nonzero. Deterministic tests run on every PR. Live eval runs only on PRs changing agent/model-client code (`app/agent*`, `app/model_client.py`), prompts, tools (including MCP/adapters or SQL metric tools), eval data (including scenario evidence and mini-fixture data), or model configuration (including relevant changes to `app/config.py`), and on manual `workflow_dispatch`. An always-running gate checks the changed paths: irrelevant PRs may pass with live eval explicitly not required; relevant PRs must have a complete passing live result for the reviewed SHA, or fail closed. Test both paths and missing-result behavior. Use approved token budget before any paid model call. Checkpoint 2 review requires real full-suite output, not fake results. UI follows next task; local API is enough for this review.

Test: `python -m pytest -q tests/test_eval.py`; with approved model/key/budget: `python -m eval.run --all --mode live-model --output eval/reports/local.json`; `python -m eval.gate --report eval/reports/local.json`.

**STOP: checkpoint 2.** Send Claude the local implementation, full test evidence and live eval report. Do not deploy until blockers resolved.

## PR07 — Demo interface and Docker packaging
Branch: `feat/pr-demo-ui`

Goal: functional web interface and a lean container for local/replay mode.

Files: `web/**`, `app/main.py`, `app/config.py`, `Dockerfile`, `.dockerignore`, `compose.yml`, `.env.example`, `tests/test_ui.py`, `tests/test_hosted_mode.py`, `app/demo_limits.py`, `app/model_client.py`, `app/agent.py`, `app/db.py`, `sql/003_demo_limits.sql`, `web/recordings/**` (sanitized real eval traces only).

Acceptance: list failures, diagnose, see supporting log evidence and trace, approve/reject, see action outcome; errors and live/recorded model state clearly displayed; public replay mode badge always visible; no real Airflow in hosted image/network and no eval labels; no API key in frontend. Hosted live model is ON by default when a server-side key and approved usage budget are available, using a pinned small model. Enforce hard app-side per-session run and global daily model-call caps (atomic Postgres counters, including concurrent requests); bound calls/tokens per run. No demo token. If either cap is reached or no key is configured, show sanitized recorded traces from real eval runs, explicitly labeled recorded, with run date and commit SHA; never present them as a fresh response. If no such recording exists, say unavailable. Never include answer keys or credentials in runtime recordings. Test concurrent cap enforcement, per-session isolation, default live mode, no-key/cap fallback, provenance labels, and that recorded traces cannot initiate live actions. Docker health check and browser smoke test against running app.

Test: `docker compose up -d --build --wait`; `python -m pytest -q tests/test_ui.py tests/test_hosted_mode.py` (real HTTP and browser; install browser dependency via documented command).

## PR08 — Release documentation and verified deployment handoff
Branch: `feat/pr-release-docs`

Goal: plain-English docs, reproducible instructions, demo script, truthful resume evidence; deploy only if approved.

Files: `README.md`, `docs/demo.md`, `docs/resume-evidence.md`, `docs/deployment.md`, `eval/reports/**`, `tests/test_release.py`, `render.yaml` (only if Render selected and configuration approved).

Acceptance: document purpose, architecture, setup, actual test output, case misses, local Airflow vs hosted replay, live model vs recorded eval traces, costs and limits; own README and verified live link or Not deployed. Confirm clean build, suite, demo and eval gate on exact commit. Provide local proof and proposed URL/deployment steps; only after explicit approval can release operator deploy, verify HTTPS/health/browser, exact SHA and replay-only behavior. If cloud blocked, record not deployed; no invented links. Keep private learning notes outside public repo. Claude checkpoint 3 reviews README, demo, resume claims and results before publication.

Test: `python -m pytest -q`; `python -m eval.gate --report eval/reports/local.json`; `python -m pytest -q tests/test_release.py`; after approved deployment, `python -m pytest -q tests/test_release.py -m hosted` with `DEMO_BASE_URL` set. Record separate local/hosted results.
