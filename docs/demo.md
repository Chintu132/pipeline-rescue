# Demo and local verification

## Five-minute demo

1. **0:00–0:45.** Explain the problem. A failed batch takes evidence from several systems to diagnose. Start in the recorded v2 view so the audience can repeat the same workflow.
2. **0:45–2:00.** Choose case 20. Show the staging-guard log, then point to 58 records in the source observation and 240 in the successful reference run. Open **View recorded diagnosis** and follow the MCP timeline and citations. Read the recorded provenance.
3. **2:00–3:10.** Explain the recovery boundary. A recording is read-only. A fresh investigation can generate a pending proposal, and a person can approve or reject it. Compose simulates recovery. The local Airflow integration test exercised a real retry and observed it fail again.
4. **3:10–4:20.** Show both v2 runs and the holdout. Mention the missing history citation in case 03, the overlapping checksum and corruption labels in case 19, and the empty extract miss in holdout case 96.
5. **4:20–5:00.** Explain the two verification tiers. Local replay can detect a software change without paying a model. A changed model path needs fresh reviewed evidence. State that the app has only been verified locally.

Without separately approved live-model use, discuss the approval flow using the local test evidence. The default recorded view does not create proposals.

## Screenshots

The portable release package includes `pipeline-rescue-desktop.png` and `pipeline-rescue-mobile.png` beside the illustrated README. They were captured against the local Docker app, with v2 recorded replay active and no model key. The desktop capture shows the Case 20 multi-source diagnosis. The mobile capture shows the incident list and a Case 02 recording. To capture your own, set `PIPELINE_RESCUE_SCREENSHOTS` before the browser command below.

The binary captures and illustrated README travel with the release package. The reviewed model-path gate treats new binary paths as unclassified. The Git checkout therefore keeps the release material in text and leaves image publication for separate approval.

## Native Python and local Airflow

Use Python 3.11 from a clean checkout. Install the development dependencies in an isolated environment. From the repository root in PowerShell:

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pip install playwright==1.51.0
python -m playwright install chromium
```

Set the application database values in the gitignored `.env`. Start only its PostgreSQL service and initialize the schema for native development. The shell environment takes precedence over `.env`; align `POSTGRES_PORT` with the port Compose exposes.

```powershell
docker compose up -d --wait db
python -m app.db
python -m app.demo_limits
$env:PIPELINE_RESCUE_ADAPTER = 'replay'
$env:PIPELINE_RESCUE_DATASET = 'v2'
python -m uvicorn app.main:app --env-file .env --port 8000
```

For the optional local Airflow flow, use a separate terminal with the same virtual environment. Give `AIRFLOW_DB_PASSWORD` a disposable private value in the shell or gitignored `.env`, distinct from the app password. The sandbox uses v1 fixture paths by default. Set the version explicitly before verifying the v1 seed. The capture command checks the v1 evidence against the frozen file. Avoid using it to regenerate v2 or holdout evidence in the release checkout.

```powershell
$env:PIPELINE_RESCUE_DATASET = 'v1'
$env:PIPELINE_RESCUE_FIXTURE_DIR = './scenarios/fixtures'
$env:AIRFLOW_PORT = '8080'
docker compose -f compose.airflow.yml up -d --build --wait
$login = docker compose -f compose.airflow.yml exec -T airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated | ConvertFrom-Json
$env:AIRFLOW_SANDBOX_PASSWORD = $login.sandbox
python -m scenarios.capture --all
$env:PIPELINE_RESCUE_ADAPTER = 'airflow'
python -m uvicorn app.main:app --env-file .env --port 8001
```

Leave `PIPELINE_RESCUE_HOSTED` unset for native Airflow. Use a fresh disposable stack for retry tests and preserve the reference stack for parity checks. The recorded UI fallback matches v2 selections only. Live diagnosis needs a separately approved key and both USD caps. The browser and Airflow test suites use recorded evidence or a deterministic stub where model output is needed.

## Verification commands

Run the full deterministic suite separately from the focused reuse gate. The suite expects an application PostgreSQL database and a Playwright Chromium install or a valid `PIPELINE_RESCUE_BROWSER` path. Keep the model key and demo USD caps blank for these checks.

```powershell
python -m pytest -q -ra
python -m eval.gate
python -m pytest -q tests/test_release.py
```

To verify the image through a browser instead of the native test server, start the Compose application and set its local URL:

```powershell
$env:PIPELINE_RESCUE_UI_URL = 'http://127.0.0.1:8000'
python -m pytest -q tests/test_ui.py tests/test_hosted_mode.py tests/test_release.py
```

The four opt-in Airflow checks use a disposable local stack. With the seeded reference stack running and its sandbox login set, run `python -m pytest -q tests/test_airflow_live.py -m airflow_live` and set `PR03_LIVE=1` before `python -m pytest -q tests/test_mcp.py`. Use a fresh isolated Compose project and a different loopback port for the retry test, with its own Airflow login and `PR05_LIVE=1`, then run `python -m pytest -q tests/test_recovery_live.py -m airflow_live`. The retry test creates its own runs and checks the actual retry outcome.

[Local verification record](../STATUS.md) · [Deployment verification](deployment.md#verification-and-release-decision)
