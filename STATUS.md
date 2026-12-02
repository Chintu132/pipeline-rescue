# STATUS — pipeline-rescue (single repository task ledger)

Updated: 2026-12-01 | Owner: user / integration owner

Claude CP1: Pipeline Rescue REVISE (amendments applied), PropIntel GO with amendments 3, 5, 8. Owner authorized PR01 only on 2026-12-01. No coding, tests, live evaluation, deployment or Git branches created by this planning handoff. Historical PropIntel MVP is not proof of revised features.

| Task | Branch | Status | Verified Y/N | Notes |
|---|---|---|---|---|
| PR01 — App foundation | `feat/pr-foundation` | Blocked | N | Seven tests passed on native PostgreSQL. Docker Desktop and WSL are absent. Installation approval is pending. |
| PR02 — Airflow sandbox and 20 scenarios | `feat/pr-airflow-scenarios` | Not started | N | Pending preceding task / release authorization |
| PR03 — Adapters and MCP tools | `feat/pr-mcp-tools` | Not started | N | Pending preceding task / release authorization |
| PR04 — Agent and incident diagnosis | `feat/pr-agent-diagnosis` | Not started | N | Pending preceding task / release authorization |
| PR05 — Approval-controlled recovery | `feat/pr-safe-recovery` | Not started | N | Pending preceding task / release authorization |
| PR06 — Evaluation and PR gate | `feat/pr-eval-gate` | Not started | N | Pending preceding task / release authorization |
| PR07 — Demo interface and Docker packaging | `feat/pr-demo-ui` | Not started | N | Pending preceding task / release authorization |
| PR08 — Release documentation and verified deployment handoff | `feat/pr-release-docs` | Not started | N | Pending preceding task / release authorization |

## Review checkpoints

| Project | CP1 Architecture | CP2 Local agent + eval | CP3 Release docs/demo |
|---|---|---|---|
| Pipeline Rescue | REVISE → amendments applied; owner authorized PR01 | Pending | Pending |

The owner supplied the CP1 review from Claude on 2026-12-01. Claude reviewed the planning files before the Git repository existed, so CP1 has no reviewed commit SHA. The approved plan is now in the local repository on `main` at `51d431e595e3a4125c0e0f7cf6607bfe1655a60b`. The owner reported that the follow-up review accepted the PR01 native test evidence, database initialization, health endpoint, and workflow validation. Docker startup is still open.

## Test evidence (append to the matching task only)

For each command record timestamp, exact command, exit code and real stdout/stderr. Redact secrets only and note redaction. If no run, say Not run. If blocked, state reason. No fabricated results.

### PR01

The PR01 implementation is committed as `3cafa666384241f915c6e6342dcaae7a58de3ac0` on `feat/pr-foundation`.
The PostgreSQL tests and HTTP check passed. The required Docker startup is blocked because
this laptop has no Docker CLI or running Docker engine. Keep Verified at N. The GitHub
Actions workflow passed local lint. It has no GitHub-hosted run because this is a local repository.

The laptop has Git 2.54.0.windows.1 and Python 3.11.9. The Windows Store `python`
alias was inaccessible, so the commands below used a workspace virtual environment made
with the installed Python 3.11.9. The dependency install populated that environment.

The database tests used a temporary loopback PostgreSQL 17.12 server from the checksum-verified
Windows binaries. The test database used generated credentials and the temporary server was
stopped after testing. The same PostgreSQL version is pinned in Compose and CI.
[PostgreSQL Windows binaries](https://www.enterprisedb.com/download-postgresql-binaries?lang=en)

The first test run reused an idempotency key in a foreign-key test. PostgreSQL correctly
rejected the duplicate before checking ownership. The corrected test uses distinct keys
and step numbers for ownership checks and tests duplicates separately. The first lint run
also flagged the workflow port lookup. The final workflow uses the port as a string key.
The logs below preserve the command output.

- `docker compose up -d db` at `2026-12-01T21:27:19.4523991-05:00`. Exit code `1`.

````text
docker: 
Line |
  16 |  … /docker-up.time"; $ErrorActionPreference='Stop'; try { docker compose …
     |                                                           ~~~~~~
     | The term 'docker' is not recognized as a name of a cmdlet, function, script file, or executable program.
Check the spelling of the name, or if a path was included, verify that the path is correct and try again.
````

- `docker-compose.exe config --quiet` at `2026-12-01T21:26:59.6853430-05:00`. Exit code `0`. No output.

- `docker-compose.exe up -d db` at `2026-12-01T21:27:52.2496211-05:00`. Exit code `1`.

````text
failed to connect to the docker API at npipe:////./pipe/docker_engine; check if the path is correct and if the daemon is running: open //./pipe/docker_engine: The system cannot find the file specified.
````

- `python -m pip install -e ".[dev]"` at `2026-12-01T21:23:35.9712389-05:00`. Exit code `0`.

````text
Obtaining file:///C:/Users/LAXMI/Documents/Codex/2026-12-01/c-users-laxmi-desktop-ai-portfolio-2/outputs/pipeline-rescue
  Installing build dependencies: started
  Installing build dependencies: finished with status 'done'
  Checking if build backend supports build_editable: started
  Checking if build backend supports build_editable: finished with status 'done'
  Getting requirements to build editable: started
  Getting requirements to build editable: finished with status 'done'
  Preparing editable metadata (pyproject.toml): started
  Preparing editable metadata (pyproject.toml): finished with status 'done'
Collecting fastapi==0.135.1 (from pipeline-rescue==0.1.0)
  Downloading fastapi-0.135.1-py3-none-any.whl.metadata (30 kB)
Collecting psycopg==3.3.3 (from psycopg[binary]==3.3.3->pipeline-rescue==0.1.0)
  Downloading psycopg-3.3.3-py3-none-any.whl.metadata (4.3 kB)
Collecting python-dotenv==1.2.1 (from pipeline-rescue==0.1.0)
  Downloading python_dotenv-1.2.1-py3-none-any.whl.metadata (25 kB)
Collecting uvicorn==0.41.0 (from pipeline-rescue==0.1.0)
  Downloading uvicorn-0.41.0-py3-none-any.whl.metadata (6.7 kB)
Collecting starlette>=0.46.0 (from fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading starlette-1.10.0-py3-none-any.whl.metadata (6.6 kB)
Collecting pydantic>=2.7.0 (from fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading pydantic-2.14.4-py3-none-any.whl.metadata (143 kB)
Collecting typing-extensions>=4.8.0 (from fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading typing_extensions-4.16.0-py3-none-any.whl.metadata (3.3 kB)
Collecting typing-inspection>=0.4.2 (from fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading typing_inspection-0.4.5-py3-none-any.whl.metadata (2.6 kB)
Collecting annotated-doc>=0.0.2 (from fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading annotated_doc-0.0.7-py3-none-any.whl.metadata (6.4 kB)
Collecting tzdata (from psycopg==3.3.3->psycopg[binary]==3.3.3->pipeline-rescue==0.1.0)
  Downloading tzdata-2026.6-py2.py3-none-any.whl.metadata (1.4 kB)
Collecting psycopg-binary==3.3.3 (from psycopg[binary]==3.3.3->pipeline-rescue==0.1.0)
  Downloading psycopg_binary-3.3.3-cp311-cp311-win_amd64.whl.metadata (2.7 kB)
Collecting click>=7.0 (from uvicorn==0.41.0->pipeline-rescue==0.1.0)
  Downloading click-8.5.1-py3-none-any.whl.metadata (2.6 kB)
Collecting h11>=0.8 (from uvicorn==0.41.0->pipeline-rescue==0.1.0)
  Downloading h11-0.16.0-py3-none-any.whl.metadata (8.3 kB)
Collecting httpx==0.28.1 (from pipeline-rescue==0.1.0)
  Downloading httpx-0.28.1-py3-none-any.whl.metadata (7.1 kB)
Collecting pytest==8.4.2 (from pipeline-rescue==0.1.0)
  Downloading pytest-8.4.2-py3-none-any.whl.metadata (7.7 kB)
Collecting anyio (from httpx==0.28.1->pipeline-rescue==0.1.0)
  Downloading anyio-4.16.0-py3-none-any.whl.metadata (4.7 kB)
Collecting certifi (from httpx==0.28.1->pipeline-rescue==0.1.0)
  Downloading certifi-2026.11.20-py3-none-any.whl.metadata (2.5 kB)
Collecting httpcore==1.* (from httpx==0.28.1->pipeline-rescue==0.1.0)
  Downloading httpcore-1.0.9-py3-none-any.whl.metadata (21 kB)
Collecting idna (from httpx==0.28.1->pipeline-rescue==0.1.0)
  Downloading idna-3.20-py3-none-any.whl.metadata (7.2 kB)
Collecting colorama>=0.4 (from pytest==8.4.2->pipeline-rescue==0.1.0)
  Downloading colorama-0.4.6-py2.py3-none-any.whl.metadata (17 kB)
Collecting iniconfig>=1 (from pytest==8.4.2->pipeline-rescue==0.1.0)
  Downloading iniconfig-2.3.1-py3-none-any.whl.metadata (2.8 kB)
Collecting packaging>=20 (from pytest==8.4.2->pipeline-rescue==0.1.0)
  Downloading packaging-26.4-py3-none-any.whl.metadata (3.5 kB)
Collecting pluggy<2,>=1.5 (from pytest==8.4.2->pipeline-rescue==0.1.0)
  Downloading pluggy-1.7.0-py3-none-any.whl.metadata (5.0 kB)
Collecting pygments>=2.7.2 (from pytest==8.4.2->pipeline-rescue==0.1.0)
  Downloading pygments-2.21.0-py3-none-any.whl.metadata (2.5 kB)
Collecting annotated-types>=0.6.0 (from pydantic>=2.7.0->fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading annotated_types-0.8.0-py3-none-any.whl.metadata (15 kB)
Collecting pydantic-core==2.50.5 (from pydantic>=2.7.0->fastapi==0.135.1->pipeline-rescue==0.1.0)
  Downloading pydantic_core-2.50.5-cp311-cp311-win_amd64.whl.metadata (6.7 kB)
Downloading fastapi-0.135.1-py3-none-any.whl (116 kB)
Downloading psycopg-3.3.3-py3-none-any.whl (212 kB)
Downloading python_dotenv-1.2.1-py3-none-any.whl (21 kB)
Downloading uvicorn-0.41.0-py3-none-any.whl (68 kB)
Downloading psycopg_binary-3.3.3-cp311-cp311-win_amd64.whl (3.6 MB)
Downloading httpx-0.28.1-py3-none-any.whl (73 kB)
Downloading pytest-8.4.2-py3-none-any.whl (365 kB)
Downloading httpcore-1.0.9-py3-none-any.whl (78 kB)
Downloading annotated_doc-0.0.7-py3-none-any.whl (5.3 kB)
Downloading click-8.5.1-py3-none-any.whl (126 kB)
Downloading colorama-0.4.6-py2.py3-none-any.whl (25 kB)
Downloading h11-0.16.0-py3-none-any.whl (37 kB)
Downloading iniconfig-2.3.1-py3-none-any.whl (7.6 kB)
Downloading packaging-26.4-py3-none-any.whl (140 kB)
Downloading pluggy-1.7.0-py3-none-any.whl (27 kB)
Downloading pydantic-2.14.4-py3-none-any.whl (494 kB)
Downloading pydantic_core-2.50.5-cp311-cp311-win_amd64.whl (2.3 MB)
Downloading pygments-2.21.0-py3-none-any.whl (1.3 MB)
Downloading starlette-1.10.0-py3-none-any.whl (80 kB)
Downloading anyio-4.16.0-py3-none-any.whl (134 kB)
Downloading idna-3.20-py3-none-any.whl (69 kB)
Downloading typing_extensions-4.16.0-py3-none-any.whl (45 kB)
Downloading typing_inspection-0.4.5-py3-none-any.whl (14 kB)
Downloading certifi-2026.11.20-py3-none-any.whl (127 kB)
Downloading tzdata-2026.6-py2.py3-none-any.whl (348 kB)
Downloading annotated_types-0.8.0-py3-none-any.whl (13 kB)
Checking if build backend supports build_editable: started
Checking if build backend supports build_editable: finished with status 'done'
Building wheels for collected packages: pipeline-rescue
  Building editable for pipeline-rescue (pyproject.toml): started
  Building editable for pipeline-rescue (pyproject.toml): finished with status 'done'
  Created wheel for pipeline-rescue: filename=pipeline_rescue-0.1.0-0.editable-py3-none-any.whl size=3005 sha256=afa6e783f18ca689951c12e7832d95b8d028db99d46e1800fcd75da30a8b652a
  Stored in directory: C:\Users\LAXMI\AppData\Local\Temp\pip-ephem-wheel-cache-npn_fdb5\wheels\c8\37\01\fe8832d9572ac715e258f202c7bec7607203b2a1ff434b738a
Successfully built pipeline-rescue
Installing collected packages: tzdata, typing-extensions, python-dotenv, pygments, psycopg-binary, pluggy, packaging, iniconfig, idna, h11, colorama, click, certifi, annotated-types, annotated-doc, uvicorn, typing-inspection, pytest, pydantic-core, psycopg, httpcore, anyio, starlette, pydantic, httpx, fastapi, pipeline-rescue
Successfully installed annotated-doc-0.0.7 annotated-types-0.8.0 anyio-4.16.0 certifi-2026.11.20 click-8.5.1 colorama-0.4.6 fastapi-0.135.1 h11-0.16.0 httpcore-1.0.9 httpx-0.28.1 idna-3.20 iniconfig-2.3.1 packaging-26.4 pipeline-rescue-0.1.0 pluggy-1.7.0 psycopg-3.3.3 psycopg-binary-3.3.3 pydantic-2.14.4 pydantic-core-2.50.5 pygments-2.21.0 pytest-8.4.2 python-dotenv-1.2.1 starlette-1.10.0 typing-extensions-4.16.0 typing-inspection-0.4.5 tzdata-2026.6 uvicorn-0.41.0
````

- `psql.exe -X -At -h $env:POSTGRES_HOST -p $env:POSTGRES_PORT -U $env:POSTGRES_USER -d $env:POSTGRES_DB -c "SHOW server_version;"` at `2026-12-01T21:27:57.5725991-05:00`. Exit code `0`.

````text
17.12
````

- `python -m pytest -q tests/test_foundation.py` at `2026-12-01T21:26:49.0228553-05:00`. Exit code `1`.

````text
......F                                                                  [100%]
================================== FAILURES ===================================
___________ test_records_require_matching_session_incident_and_run ____________

initialized_database = None

    def test_records_require_matching_session_incident_and_run(initialized_database):
        owner = uuid4()
        other_session = uuid4()
        dag_id, run_id = "demo_dag", "demo_run"
        with connect() as conn:
            incident, = conn.execute(
                """
                INSERT INTO incidents (session_id, dag_id, run_id)
                VALUES (%s, %s, %s) RETURNING id
                """,
                (owner, dag_id, run_id),
            ).fetchone()
            scope = (owner, incident, dag_id, run_id)
            wrong_session = (other_session, incident, dag_id, run_id)
            wrong_run = (owner, incident, dag_id, "another_run")
    
            insert_proposal = """
                INSERT INTO action_proposals
                    (session_id, incident_id, dag_id, run_id, task_id, action, expected_state)
                VALUES (%s, %s, %s, %s, 'demo_task', 'clear_retry', '{"state":"failed"}')
                RETURNING id
            """
            proposal, = conn.execute(insert_proposal, scope).fetchone()
    
            insert_event = """
                INSERT INTO action_events
                    (session_id, incident_id, dag_id, run_id, proposal_id, event_type, idempotency_key)
                VALUES (%s, %s, %s, %s, %s, 'claimed', 'claim-1')
            """
            conn.execute(insert_event, (*scope, proposal))
    
            insert_step = """
                INSERT INTO agent_steps
                    (session_id, incident_id, dag_id, run_id, step_number, kind,
                     tool_name, elapsed_ms, status)
                VALUES (%s, %s, %s, %s, 1, 'tool', 'get_task_logs', 5, 'succeeded')
            """
            conn.execute(insert_step, scope)
    
            for statement, extra in (
                (insert_proposal, ()),
                (insert_event, (proposal,)),
                (insert_step, ()),
            ):
                for invalid_scope in (wrong_session, wrong_run):
                    with pytest.raises(ForeignKeyViolation), conn.transaction():
>                       conn.execute(statement, (*invalid_scope, *extra))

tests\test_foundation.py:145: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

self = <psycopg.Connection [BAD] at 0x17b04771550>
query = "\n            INSERT INTO action_events\n                (session_id, incident_id, dag_id, run_id, proposal_id, event_type, idempotency_key)\n            VALUES (%s, %s, %s, %s, %s, 'claimed', 'claim-1')\n        "
params = (UUID('7a7f4c36-832d-4828-8792-dc1be62f0cf9'), UUID('2202629c-63f3-458f-bfe0-f3bcc534b2cc'), 'demo_dag', 'another_run', UUID('a26c804b-a1e0-491b-acee-0623e98f9cd0'))

    def execute(
        self,
        query: Query,
        params: Params | None = None,
        *,
        prepare: bool | None = None,
        binary: bool = False,
    ) -> Cursor[Row]:
        """Execute a query and return a cursor to read its results."""
        try:
            cur = self.cursor()
            if binary:
                cur.format = BINARY
    
            if isinstance(query, Template):
                if params is not None:
                    raise TypeError(
                        "'execute()' with string template query doesn't support parameters"
                    )
                return cur.execute(query, prepare=prepare)
            else:
                return cur.execute(query, params, prepare=prepare)
        except e._NO_TRACEBACK as ex:
>           raise ex.with_traceback(None)
E           psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "action_events_session_id_idempotency_key_key"
E           DETAIL:  Key (session_id, idempotency_key)=(7a7f4c36-832d-4828-8792-dc1be62f0cf9, claim-1) already exists.

..\..\work\pr01-venv\Lib\site-packages\psycopg\connection.py:300: UniqueViolation
============================== warnings summary ===============================
..\..\work\pr01-venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\LAXMI\Documents\Codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_foundation.py::test_records_require_matching_session_incident_and_run
1 failed, 6 passed, 1 warning in 5.16s
````

- `python -m pytest -q tests/test_foundation.py` at `2026-12-01T21:27:57.7847819-05:00`. Exit code `0`.

````text
.......                                                                  [100%]
7 passed in 4.97s
````

- `python -m pytest -q` at `2026-12-01T21:28:04.0838686-05:00`. Exit code `0`.

````text
.......                                                                  [100%]
7 passed in 4.64s
````

- `psql.exe -X -v ON_ERROR_STOP=1 -h $env:POSTGRES_HOST -p $env:POSTGRES_PORT -U $env:POSTGRES_USER -d $env:POSTGRES_DB -f sql/001_schema.sql` at `2026-12-01T21:28:09.9390882-05:00`. Exit code `0`.

````text
BEGIN
 pg_advisory_xact_lock 
-----------------------
 
(1 row)

CREATE TABLE
CREATE TABLE
CREATE TABLE
CREATE TABLE
COMMIT
````

- `python -m app.db` at `2026-12-01T21:28:10.1190267-05:00`. Exit code `0`.

````text
Database schema is ready.
````

- `curl.exe --silent --show-error --include --fail http://127.0.0.1:58081/health` at `2026-12-01T21:28:12.1626718-05:00`. Exit code `0`.

````text
HTTP/1.1 200 OK
date: Wed, 02 Dec 2026 02:28:11 GMT
server: uvicorn
content-length: 34
content-type: application/json

{"app":"ready","database":"ready"}
````

- `actionlint.exe .github/workflows/pipeline-rescue.yml` at `2026-12-01T21:26:58.7516864-05:00`. Exit code `1`.

````text
.github/workflows/pipeline-rescue.yml:39:52: property access of object must be type of string but got "number" [expression]
   |
39 |           POSTGRES_PORT: ${{ job.services.db.ports[5432] }}
   |                                                    ^~~~~
````

- `actionlint.exe .github/workflows/pipeline-rescue.yml` at `2026-12-01T21:27:46.6797987-05:00`. Exit code `0`. No output.

PR02 remains pending until PR01 passes the Docker startup check, is reviewed and merged, and the owner assigns PR02.

#### Docker follow-up on 2026-12-01

Docker Desktop was absent in both documented install directories, in the uninstall registry, and in the process and service checks. The standalone Compose client loaded the configuration and could not connect to a local Docker engine. No engine pipe was listed. WSL is absent. Windows reports Virtual Machine Platform enabled, an active hypervisor, and 8 GiB installed RAM. The CPU supports Intel VT-x and EPT. The processor WMI flags returned false while Windows reported the active hypervisor. WSL 2 has yet to be started on this host.

Approval is needed to run `wsl.exe --install --no-distribution` with Windows administrator consent and install Docker Desktop for the current Windows user with the WSL 2 backend. Setup may require a restart and first-run terms confirmation. No installation or system setting changes were made during these checks.

[Microsoft WSL installation](https://learn.microsoft.com/en-us/windows/wsl/install) · [Docker Desktop installation](https://docs.docker.com/desktop/setup/install/windows-install/) · [Intel processor specifications](https://www.intel.com/content/www/us/en/products/sku/217185/intel-core-i51155g7-processor-8m-cache-up-to-4-50-ghz/specifications.html)

**Acceptance review**

| Criterion | Evidence |
|---|---|
| Deterministic tests on every pull request | The workflow listens to `pull_request` without path filters, starts PostgreSQL, installs the dev dependencies, and runs the full suite. Local `actionlint` passed. A GitHub-hosted run is pending publication. |
| App and database readiness from `/health` | The native PostgreSQL HTTP smoke test returned 200 and both readiness fields. The suite covered missing schema, missing configuration, and unreachable database responses. |
| Versioned schema with keys, constraints, and session ownership | Native PostgreSQL created all four tables. Tests checked matching session and run keys, duplicate keys, and trace usage rules. |
| Safe repeated initialization | The native test ran initialization twice after inserting data and verified the row remained. |
| Credentials from environment and a clear failure when DB is missing | Configuration tests covered the environment, local `.env`, and `DATABASE_URL` precedence. Missing settings or an unreachable server returned HTTP 503. |
| No committed secrets | The tracked `.env.example` leaves the password empty. Git ignores `.env`. The workflow password is a fixture for its disposable database. |
| Required Compose startup and container acceptance | Blocked by the missing engine. The exact `docker version`, `docker info`, and `docker compose version` checks are pending startup. Container schema, connectivity, seven tests, and the HTTP health check remain unverified. |

**Windows host and engine checks**

```text
Session has an elevated Windows administrator token: False

2026-12-01T21:38:53.8041792-05:00 | Test-Path for Docker Desktop and docker.exe in the documented install folders
False C:\Program Files\Docker\Docker\Docker Desktop.exe
False C:\Program Files\Docker\Docker\resources\bin\docker.exe
False C:\Users\LAXMI\AppData\Local\Programs\DockerDesktop\Docker Desktop.exe
False C:\Users\LAXMI\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe
Exit code: 0

2026-12-01T21:38:53.9347536-05:00 | Get-Command docker,dockerd -All
No output.
Exit code: 0

2026-12-01T21:38:55.5605049-05:00 | Query Docker Desktop uninstall registrations in HKLM (64-bit and 32-bit) and HKCU
No output.
Exit code: 0

2026-12-01T21:38:55.8638347-05:00 | Get-Process -Name '*docker*' and Get-Service -Name 'com.docker.service'
No output.
Exit code: 0

2026-12-01T21:38:55.9105407-05:00 | List Windows named pipes matching docker
No output.
Exit code: 0

2026-12-01T21:38:55.9652864-05:00 | Get-ChildItem Env:DOCKER_HOST,Env:DOCKER_CONTEXT
No output.
Exit code: 0

2026-12-01T21:38:55.9855381-05:00 | wsl.exe --version
The Windows Subsystem for Linux is not installed. You can install by running 'wsl.exe --install'.


For more information please visit https://aka.ms/wslinstall
Exit code: 1

2026-12-01T21:38:56.0695505-05:00 | wsl.exe --status
The Windows Subsystem for Linux is not installed. You can install by running 'wsl.exe --install'.


For more information please visit https://aka.ms/wslinstall
Exit code: 50

2026-12-01T21:38:56.1332236-05:00 | wsl.exe --list --verbose
The Windows Subsystem for Linux is not installed. You can install by running 'wsl.exe --install'.


For more information please visit https://aka.ms/wslinstall
Exit code: 1

2026-12-01T21:38:56.2053089-05:00 | Get-CimInstance Win32_Processor

Name                                    : 11th Gen Intel(R) Core(TM) i5-1155G7 @ 2.50GHz
AddressWidth                            : 64
VMMonitorModeExtensions                 : False
VirtualizationFirmwareEnabled           : False
SecondLevelAddressTranslationExtensions : False
Exit code: 0

2026-12-01T21:38:58.5674837-05:00 | Get-CimInstance Win32_ComputerSystem

HypervisorPresent   : True
TotalPhysicalMemory : 8316030976
Exit code: 0

2026-12-01T21:38:58.6719784-05:00 | Get-CimInstance Win32_OperatingSystem

Caption        : Microsoft Windows 11 Home
Version        : 10.0.26300
BuildNumber    : 26300
OSArchitecture : 64-bit
Exit code: 0

2026-12-01T21:38:59.0199924-05:00 | Get-CimInstance Win32_OptionalFeature for WSL and VirtualMachinePlatform

Name                              InstallState Status
----                              ------------ ------
VirtualMachinePlatform                       1 
Microsoft-Windows-Subsystem-Linux            2
Exit code: 0

2026-12-01T21:39:02.1665119-05:00 | Get-Service LanmanServer

Name      : LanmanServer
Status    : Running
StartType : Automatic
Exit code: 0

2026-12-01T21:39:02.2259611-05:00 | Get-CimInstance Win32_ComputerSystemProduct

Vendor : Dell Inc.
Name   : Inspiron 14 5410 2-in-1
Exit code: 0
```

```text
2026-12-01T21:40:00.6748386-05:00 | systeminfo.exe (hypervisor lines only)

                                     Hypervisor enforced Code Integrity
                                     Hypervisor enforced Code Integrity
Hyper-V Requirements:          A hypervisor has been detected. Features required for Hyper-V will not be displayed.
Exit code: 0
2026-12-01T21:40:04.9541196-05:00 | Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity


Capacity : 4294967296

Capacity : 4294967296

Exit code: 0
2026-12-01T21:40:05.1226630-05:00 | Get-CimInstance -Namespace root/Microsoft/Windows/DeviceGuard -Class Win32_DeviceGuard

VirtualizationBasedSecurityStatus : 2

Exit code: 0
2026-12-01T21:40:05.1652387-05:00 | docker-compose.exe config --quiet
Exit code: 0
2026-12-01T21:40:05.3001364-05:00 | docker-compose.exe up -d db
failed to connect to the docker API at npipe:////./pipe/docker_engine; check if the path is correct and if the daemon is running: open //./pipe/docker_engine: The system cannot find the file specified.
Exit code: 1
2026-12-01T21:40:05.4655273-05:00 | actionlint.exe .github/workflows/pipeline-rescue.yml
Exit code: 0
2026-12-01T21:40:05.5551975-05:00 | git check-ignore .env .venv/Lib/test.py
.env
.venv/Lib/test.py
Exit code: 0
2026-12-01T21:40:05.6515991-05:00 | git ls-files -- .env .env.example
.env.example
Exit code: 0
2026-12-01T21:40:05.7395231-05:00 | git diff --check main..HEAD -- . :!STATUS.md
Exit code: 0
```

### PR02

Not run. No test output.

### PR03

Not run. No test output.

### PR04

Not run. No test output.

### PR05

Not run. No test output.

### PR06

Not run. No test output.

### PR07

Not run. No test output.

### PR08

Not run. No test output.

## Live evaluation and deployment evidence

Pipeline Rescue: not run; baseline not approved; not deployed.

Record actual reports, model/config, commit SHA, pass counts, misses, usage, costs, verified URL and reviewer decision here when available.
