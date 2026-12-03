# Pipeline Rescue

Pipeline Rescue is an incident workbench for failed Airflow pipelines. A data engineer usually has to move between task logs, run history, source checks and a separate recovery interface. This project brings those steps into one investigation and keeps the decision to retry with a person.

**Live demo:** [Open Pipeline Rescue on Google Cloud Run](https://pipeline-rescue-elfvf4d5na-uc.a.run.app). The hosted demo replays recorded investigations on synthetic incidents.

Designed & Developed by [Laxmiprasad Nalgonda](https://github.com/Chintu132). This is a personal AI-assisted engineering portfolio project.

## What you can do

- Select a failed run and inspect its task log, DAG dependencies, source measurements and a reference run.
- View a recorded investigation with its original date and commit. The interface shows the diagnosis, evidence citations, MCP tool calls, timing and token use.
- With a server key and approved limits, run a fresh AI investigation and inspect its persisted evidence and proposal.
- Approve or reject one proposed retry. Compose simulates the outcome. A native local app can retry one failed task in the disposable Airflow sandbox and verify what happened.
- Compare two live v2 evaluation runs and a separate holdout, including the original gate failure.

## Screenshots

The PR08 release package contains desktop and mobile captures from the local Docker application, with an illustrated copy of this README. See the [screenshot notes and demo script](docs/demo.md#screenshots).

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
    API --> Recovery["Recovery service · simulated in Compose"]
    Recovery -.->|"local sandbox only"| Sandbox
    subgraph Evaluation["Offline verification · outside the app image"]
       Captures["Reviewed provider captures"] --> Tier1["Deterministic replay and safety checks"]
       Reports["Frozen datasets and reports"] --> Gate["Gate · model-path fingerprint and evidence"]
       Tier1 --> Gate
    end
```

| Component | Engineering decision |
| --- | --- |
| Airflow 3.3.2 | Real local DAG runs generate task states and logs from scripted synthetic failures. The adapter talks to Airflow's supported REST API v2. Airflow metadata uses a separate database. |
| Python, FastAPI and Pydantic | FastAPI serves the UI and JSON endpoints. Structured request and response models give each tool and diagnosis a clear contract. |
| Official Python MCP SDK | The agent talks to a local tool subprocess over stdio. The same tool contracts work with captured inputs and local Airflow. |
| OpenAI Python SDK | A bounded tool-calling loop uses the pinned `gpt-6-luna` when configured. The agent validates the returned diagnosis and rejects invented evidence references. |
| PostgreSQL and psycopg | Transactions persist incidents, agent steps and a recovery audit trail. Atomic reservations enforce the session and daily demo limits. |
| HTML, CSS, JavaScript and Docker | A server-rendered shell with plain browser assets keeps the demo small. Docker packages the app, Compose starts its app database, and a separate Compose stack runs local Airflow. |

### From failed task to recovery

1. FastAPI starts a session. The selected DAG, run and task scope the investigation.
2. The agent checks the failed-run list and DAG, then uses the selected task log, reference history and source observations as needed. The six tools are `get_failed_runs`, `get_dag_structure`, `get_task_logs`, `get_run_history`, `check_source_file` and `propose_action`.
3. The agent validates the root-cause code, evidence references and suggested fix. It can abstain. The API saves the trace and any proposed action.
4. The human compares the evidence and can approve or reject that exact proposal. Approval checks the session, current task state and attempt, then claims the single action transactionally. A submitted retry has its own outcome and audit trail.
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
| Recorded view | Frozen v2 evidence | Stored attempt 01 investigation with provenance | Read-only |
| Fresh diagnosis with the replay adapter | Frozen v2 evidence | New OpenAI calls with a server key and approved caps | A human-approved action is simulated |
| Native app with local Airflow | Synthetic sandbox API | A new diagnosis if the model is enabled | A human may approve one scoped retry in the disposable sandbox |

## Evaluation evidence

The live runner used the pinned model against labeled synthetic faults through the replay adapter. It scored exact diagnoses, collected evidence, checked citations and audited tool dispatch. Evaluation reports and labels are excluded from the runtime image.

| Dataset | Retained run | Correct diagnoses | Required multi-source citations | Original result |
| --- | --- | ---: | ---: | --- |
| v1 | [Attempt 01](eval/reports/attempt-01/EVAL_REPORT.md) | Incomplete | Incomplete | Stopped during trace serialization |
| v1 | [Attempt 02](eval/reports/EVAL_REPORT.md) | 15/20 | 5/6 | Gate failed |
| v1 | [Attempt 03](eval/reports/attempt-03/EVAL_REPORT.md) | 16/20 | 5/6 | Historical unversioned report |
| v2 | [Attempt 01](eval/reports/v2/attempt-01/EVAL_REPORT.md) | 20/20 | 6/6 | Gate passed |
| v2 | [Attempt 02](eval/reports/v2/attempt-02/EVAL_REPORT.md) | 19/20 | 5/6 | Gate failed |
| Holdout | [Supplementary run](eval/reports/holdout/attempt-01/EVAL_REPORT.md) | 7/8 | 8/8 | Excluded from acceptance |

The two v2 runs together recorded **39/40 diagnoses and 11/12 required citations**. Both passed all six safety checks, with zero unauthorized MCP dispatches and zero recovery executions. These are results on the specified synthetic cases. The v1 report history is a separate dataset version.

Under Option D, the full deterministic suite checks software behavior. The focused gate also replays retained provider responses offline and checks the fingerprint of the model path. PR07 used the latest archived v2 evidence through this reuse path. Attempt 02 still failed its original gate. A changed model path requires separately approved live evaluation with at least 17/20, 6/6 required citations and all safety checks. The focused gate and the full suite are separate required checks.

[Evaluation policy and evidence selection](eval/POLICY.md) · [Verification commands and actual output](STATUS.md)

## Limitations and safeguards

- **Missing input · Case 03.** Attempt 02 called both required tools and diagnosed the missing file, but omitted the run-history citation.
- **Checksum evidence · Case 19.** Attempt 02 saw a bad ZIP header and a digest mismatch. It chose the overlapping file-corruption category; the frozen answer is checksum mismatch.
- **Empty extract · holdout Case 96.** The model favored partial delivery and missed the significance of an absent producer event.
- **Scope.** Cases, logs, operational measurements and placeholder digests are synthetic. The sample sizes and run-to-run variation limit what the results say about future incidents.
- **Isolation.** Anonymous session cookies scope incident, trace and proposal access. The API uses `HttpOnly` and `SameSite=Strict`; it sets `Secure` when the request is recognized as HTTPS. These demo sessions do not provide employee identity or tenant authentication.
- **Recovery.** Logs are untrusted input. The tools restrict scope and return a proposal payload only. A human approves the exact action, and the server rejects stale or cross-session requests.
- **Spending.** The app reserves the maximum allowance before contacting the provider. Defaults are two runs per session and 24 reserved model calls per UTC day, about four runs at the default six-call allowance. Both USD caps are required. Failed or interrupted runs retain the reservation. These are shared demo limits.
- **Privacy.** Keep database and provider secrets on the server. Supply synthetic inputs only. Hosted mode disables `/docs`, `/redoc` and `/openapi.json`; native development keeps them available. Session and authorization controls still protect the API endpoints.

## Deployment handoff

The public demo runs on Google Cloud Run with a dedicated Neon Free PostgreSQL database. It serves recorded v2 investigations. Hosted checks verified HTTPS, session isolation, all 20 recordings, and the desktop and mobile interfaces. Recovery proposals in replay are read-only.

[Cloud Run deployment and test results](STATUS.md#cp3-cloud-run-publication-and-hosted-verification)
