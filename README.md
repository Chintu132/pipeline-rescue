# Pipeline Rescue

Pipeline Rescue is an incident workbench for failed Airflow pipelines. A data engineer usually has to move between task logs, run history, source checks and a separate recovery interface. This project brings those steps into one investigation. An AI agent reads the evidence and names the likely root cause. Fixed rules in code then decide what recovery is allowed, and a person makes the final call.

**Live demo:** [Open Pipeline Rescue on Google Cloud Run](https://pipeline-rescue-elfvf4d5na-uc.a.run.app). The hosted demo replays recorded investigations on synthetic incidents.

Designed & Developed by [Laxmiprasad Nalgonda](https://github.com/Chintu132). This is a personal AI-assisted engineering portfolio project.

## What you can do

- Pick a failed run and see what failed, the AI diagnosis, the evidence behind it and a recommended next step on one screen.
- Read the task log, DAG dependencies, source measurements and a reference run from the last good day.
- Open a saved investigation (the recorded view) with its date and commit, the tools the agent called, timing and token use.
- With a server key and spend limits, run a fresh AI investigation.
- Approve or reject one proposed retry. In the demo the retry is simulated. Against a throwaway local Airflow sandbox it can retry one failed task for real and check what happened.
- Read how well the diagnosis did on synthetic test failures, including the run that fell short.

## What the page shows

The page opens on the incident. A header names the failure (for example `ingest_batch · UndefinedColumn · case 01`), then shows the log line that failed. Next to the diagnosis sits a Recommended next step panel:

- Schema drift gets a "fix first, then rerun" checklist, not a retry button.
- An upstream problem such as a partial delivery gets a ready-to-send escalation note with a copy button.
- A duplicate load gets a warning not to rerun.
- A temporary fault such as API throttling gets a normal retry approval.

The saved investigations are read-only but show the same recommended step. Below the evidence and timeline, a separate Evaluation section shows the test results.

![Schema drift: fix first, then rerun](docs/screenshots/incident-fix-then-rerun.png)

![Missing file: escalate to the owner with a ready-to-send note](docs/screenshots/incident-escalate.png)

![Evaluation section](docs/screenshots/evaluation-section.png)

## Architecture

```mermaid
flowchart LR
    User["Browser · incident and evidence"] <--> API["FastAPI · session-scoped API"]
    API <--> DB[("PostgreSQL · incidents, traces, audit and limits")]
    API --> Agent["Agent · bounded tool-calling loop"]
    Agent <-->|"structured requests and responses"| AI["OpenAI · gpt-6-luna when enabled"]
    Agent <-->|"stdio · six tools"| MCP["MCP server · scoped diagnostics"]
    MCP --> Replay["Replay adapter · frozen synthetic evidence"]
    MCP --> Airflow["Airflow adapter · local REST API v2"]
    Airflow --> Sandbox["Disposable Airflow 3.3.2 sandbox"]
    API --> Recording["Recorded investigation · read-only fallback"]
    User --> Approval["Human approves or rejects one proposed retry"]
    Approval --> API
    API --> Policy["Recovery policy · fixed rules decide what is allowed"]
    API --> Recovery["Recovery service · simulated in Compose"]
    Recovery -.->|"local sandbox only"| Sandbox
    subgraph Evaluation["Offline verification · outside the app image"]
       Captures["Reviewed provider captures"] --> Tier1["Deterministic replay and safety checks"]
       Reports["Frozen datasets and reports"] --> Gate["Check · model code unchanged since the last live run"]
       Tier1 --> Gate
    end
```

| Component | Engineering decision |
| --- | --- |
| Airflow 3.3.2 | Real local DAG runs generate task states and logs from scripted synthetic failures. The adapter talks to Airflow's supported REST API v2. Airflow metadata uses a separate database. |
| Python, FastAPI and Pydantic | FastAPI serves the UI and JSON endpoints. Structured request and response models give each tool and diagnosis a clear contract. |
| Official Python MCP SDK | MCP (Model Context Protocol) is a standard way for an agent to call tools. The agent talks to a local tool subprocess over stdio. The same tool contracts work with captured inputs and local Airflow. |
| OpenAI Python SDK | A bounded tool-calling loop uses the pinned `gpt-6-luna` when configured. The agent validates the returned diagnosis and rejects invented evidence references. |
| PostgreSQL and psycopg | Transactions persist incidents, agent steps and a recovery audit trail. Atomic reservations enforce the session and daily demo limits. |
| HTML, CSS, JavaScript and Docker | A server-rendered shell with plain browser assets keeps the demo small. Docker packages the app, Compose starts its app database, and a separate Compose stack runs local Airflow. |

### From failed task to recovery

1. FastAPI starts a session. The selected DAG, run and task scope the investigation.
2. The agent checks the failed-run list and DAG, then uses the selected task log, reference history and source observations as needed. The six tools are `get_failed_runs`, `get_dag_structure`, `get_task_logs`, `get_run_history`, `check_source_file` and `propose_action`.
3. The agent validates the root-cause code, evidence references and suggested fix. It can abstain. The API saves the trace and any proposed action.
4. The recovery policy maps the diagnosis to a next step (see below). The human compares the evidence and can approve or reject that exact proposal, and the server only accepts a retry if the policy allows it. Approval also checks the session, current task state and attempt, then claims the single action transactionally. A submitted retry has its own outcome and audit trail.
5. An unavailable model, missing key or exhausted limit can trigger the labeled recorded view when a matching recording exists. Recorded views cannot approve actions.

## Run locally

Install Docker Desktop or Docker Engine with Compose v2. Use a new checkout with a gitignored `.env` copied from `.env.example` and set a local `POSTGRES_PASSWORD`. Leave the model key and both demo USD limits blank for the recorded demo. If your shell already supplies a model key or limits, clear those settings for this launch.

```powershell
Copy-Item .env.example .env
# Edit the new .env file before starting. Keep any existing .env file.
docker compose up -d --build --wait
curl.exe --fail --silent --show-error http://127.0.0.1:8000/health
```

Open `http://127.0.0.1:8000/`. The Compose ports bind to loopback. Set `DEMO_PORT` or `POSTGRES_PORT` before starting if those ports are already in use. Use `docker compose stop` to leave the local database volume intact.

[Native Python setup, test commands and optional Airflow sandbox](docs/demo.md#native-python-and-local-airflow)

| Mode | Evidence | Model output | Recovery |
| --- | --- | --- | --- |
| Recorded view | Saved synthetic evidence | The stored investigation from the first passing live run, labeled with its date and commit | Read-only |
| Fresh diagnosis | Saved synthetic evidence | New OpenAI calls, needs a server key and spend limits | A human-approved retry is simulated |
| Local Airflow | A throwaway Airflow sandbox | A new diagnosis if the model is enabled | A human can approve one retry of one failed task in the sandbox |

## Recovery policy

The model diagnoses. Code decides which recovery is allowed. Every one of the 20 root causes maps to one of four classes:

- **Safe to retry.** A temporary fault. The human can approve a plain retry.
- **Fix first, then rerun.** A retry would fail the same way. The server accepts the approval only if the request confirms the fix was applied.
- **Escalate to the owner.** The problem is upstream. The UI shows an escalation note to send. The server refuses the retry with a 409 until the request confirms the upstream input or dependency is fixed (`input_ready`). Then it accepts a rerun.
- **Do not rerun.** A rerun would make things worse. The server always refuses it with a 409.

A diagnosis with no root cause (the model abstained) is escalated as "needs investigation", and a retry is refused outright. Each approval records its policy class, what the operator confirmed (`fix_applied` or `input_ready`) and an optional short note (`fix_note`, up to 300 characters of plain text) in the audit trail. A retry-class cause ignores both confirmations and the note, and records them as not confirmed. Every refused approval is also written to the server log as a warning with the incident, proposal, policy and refusal code. Recorded replay stays read-only but still shows the recommended step.

| Root cause | Policy | Why |
| --- | --- | --- |
| `api_throttling` | Safe to retry | The API rate-limited the call, and the limit resets on its own. |
| `api_timeout` | Safe to retry | The remote API timed out, which is usually temporary. |
| `db_deadlock` | Safe to retry | The database rolled back one transaction to break a deadlock, so a retry starts clean. |
| `dns_failure` | Safe to retry | The host name did not resolve, which is normally a short network blip. |
| `hung_task` | Safe to retry | The task stopped making progress and was killed. It can start again from the top. |
| `schema_drift` | Fix first, then rerun | The source columns no longer match what the task expects, so a retry fails the same way. |
| `bad_data_type` | Fix first, then rerun | A value in the batch does not fit its column type, so the same batch fails again. |
| `invalid_partition` | Fix first, then rerun | The task points at a partition that is missing or wrong, so a retry hits the same error. |
| `disk_full` | Fix first, then rerun | The disk ran out of space, so a retry fails until space is freed. |
| `oom` | Fix first, then rerun | The task ran out of memory, so a retry with the same limits fails again. |
| `permission_denied` | Fix first, then rerun | The account is not allowed to do this, and a retry cannot change that. |
| `expired_credentials` | Fix first, then rerun | The credentials are no longer valid, so a retry is rejected the same way. |
| `missing_file` | Escalate to the owner | The expected source file is not there, and only its owner can supply it. |
| `late_file` | Escalate to the owner | The source file has not arrived, so a retry now fails or reads old data. |
| `empty_extract` | Escalate to the owner | The source sent a file with no records, which points to a problem upstream. |
| `upstream_partial_delivery` | Escalate to the owner | The source only delivered part of the data, and loading it would leave gaps. |
| `corrupt_file` | Escalate to the owner | The source file is damaged, and only a fresh copy from the owner fixes it. |
| `checksum_mismatch` | Escalate to the owner | The file does not match the checksum the source published, so it cannot be trusted. |
| `dependency_failure` | Escalate to the owner | A task or DAG this one depends on failed, so the fix belongs to that owner. |
| `duplicate_load` | Do not rerun | The data was already loaded, so a rerun would insert it a second time. |

The table lives in [`app/incidents.py`](app/incidents.py) and is covered by [`tests/test_recovery_policy.py`](tests/test_recovery_policy.py).

## Evaluation

The AI was tested on labeled synthetic failures through the replay adapter. The test scored whether the diagnosis was correct, whether it cited the right evidence, and whether every tool call stayed in scope. Reports and labels are not part of the runtime image.

| Dataset | Run | Correct diagnoses | Required multi-source citations | Result |
| --- | --- | ---: | ---: | --- |
| v2 | [Run 1](eval/reports/v2/attempt-01/EVAL_REPORT.md) | 20/20 | 6/6 | Passed |
| v2 | [Run 2](eval/reports/v2/attempt-02/EVAL_REPORT.md) | 19/20 | 5/6 | Did not pass |
| Holdout (8 extra cases) | [Extra run](eval/reports/holdout/attempt-01/EVAL_REPORT.md) | 7/8 | 8/8 | Not used to decide pass or fail |

<details>
<summary>Earlier runs on the first dataset (v1)</summary>

| Run | Correct diagnoses | Required multi-source citations | Result |
| --- | ---: | ---: | --- |
| [Attempt 01](eval/reports/attempt-01/EVAL_REPORT.md) | Incomplete | Incomplete | Stopped during trace serialization |
| [Attempt 02](eval/reports/EVAL_REPORT.md) | 15/20 | 5/6 | Did not pass |
| [Attempt 03](eval/reports/attempt-03/EVAL_REPORT.md) | 16/20 | 5/6 | Older report, kept for history |

</details>

The two v2 runs together got **39 of 40 diagnoses and 11 of 12 required citations** right. Both passed all six safety checks, with no unauthorized tool calls and no recovery actions executed. These results apply to the synthetic cases only. The v1 runs used an earlier, separate dataset.

To pass, a live run needs at least 17 of 20 correct, all 6 required citations and every safety check. The second v2 run missed on citations (5 of 6).

Day to day, the full test suite checks the software without calling a model. A separate check replays the saved provider responses offline and confirms the model-facing code has not changed since the last live evaluation. If it has changed, the project requires a new live run before the change is accepted. The recovery policy and the interface are outside that code, so changing them does not need a new live run.

The evaluation scores diagnosis only. The recovery policy is plain code and is tested separately.

[Evaluation policy and evidence selection](eval/POLICY.md)

## Limitations and safeguards

- **Missing input · Case 03.** Run 2 called both required tools and diagnosed the missing file, but omitted the run-history citation.
- **Checksum evidence · Case 19.** Run 2 saw a bad ZIP header and a digest mismatch. It chose the overlapping file-corruption category; the frozen answer is checksum mismatch.
- **Empty extract · holdout Case 96.** The model favored partial delivery and missed the significance of an absent producer event.
- **Scope.** Cases, logs, operational measurements and placeholder digests are synthetic. The sample sizes and run-to-run variation limit what the results say about future incidents.
- **Isolation.** Anonymous session cookies scope incident, trace and proposal access. The API uses `HttpOnly` and `SameSite=Strict`; it sets `Secure` when the request is recognized as HTTPS. These demo sessions do not provide employee identity or tenant authentication.
- **Recovery.** Logs are untrusted input. The tools restrict scope and return a proposal payload only. A human approves the exact action, and the server rejects stale or cross-session requests.
- **Spending.** The app reserves the maximum allowance before contacting the provider. Defaults are two runs per session and 24 reserved model calls per UTC day, about four runs at the default six-call allowance. Both USD caps are required. Failed or interrupted runs retain the reservation. These are shared demo limits.
- **Privacy.** Keep database and provider secrets on the server. Supply synthetic inputs only. Hosted mode disables `/docs`, `/redoc` and `/openapi.json`; native development keeps them available. Session and authorization controls still protect the API endpoints.

## Deployment

The public demo runs on Google Cloud Run with a Neon PostgreSQL database. It serves recorded investigations only, with no model key set. Checks on the hosted site covered HTTPS, session isolation, all 20 recordings, and the desktop and mobile layouts. Recovery in the hosted demo is read-only.

[Deployment guide](docs/deployment.md)
