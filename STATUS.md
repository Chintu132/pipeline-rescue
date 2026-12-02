# STATUS — pipeline-rescue (single repository task ledger)

Updated: 2026-12-01 | Owner: user / integration owner

Claude CP1: Pipeline Rescue REVISE (amendments applied), PropIntel GO with amendments 3, 5, 8. Owner authorized PR01 only on 2026-12-01. No coding, tests, live evaluation, deployment or Git branches created by this planning handoff. Historical PropIntel MVP is not proof of revised features.

| Task | Branch | Status | Verified Y/N | Notes |
|---|---|---|---|---|
| PR01 — App foundation | `feat/pr-foundation` | Done | Y | Seven container-backed tests passed. Docker startup, schema, and the HTTP health endpoint verified. |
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

The owner supplied the CP1 review from Claude on 2026-12-01. Claude reviewed the planning files before the Git repository existed, so CP1 has no reviewed commit SHA. The approved plan is now in the local repository on `main` at `51d431e595e3a4125c0e0f7cf6607bfe1655a60b`. The owner reported that the follow-up review accepted the PR01 native test evidence, database initialization, health endpoint, and workflow validation. The later container verification passed.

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

PR02 remains pending until PR01 is reviewed and merged and the owner assigns PR02.

#### Docker follow-up before installation on 2026-12-01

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

<!-- pr01-docker-install-start -->

#### WSL and Docker installation on 2026-12-01

The owner approved installation for personal use. Microsoft WSL was installed with no extra Linux distribution. WSL reported version 3.0.5 and default mode 2. Windows did not report a pending restart. WinGet downloaded Docker Desktop 4.101.0 directly from Docker. The installer matched the SHA-256 published by Docker and had a valid Docker Inc. signature.

[Microsoft WSL setup](https://learn.microsoft.com/en-us/windows/wsl/install) · [Docker Desktop release notes](https://docs.docker.com/desktop/release-notes/#41010)

All PR01 acceptance checks passed on commit `285eabcf88a94e4c2b328e4b99ea04f7b3251ac4`. The branch is ready for owner review and merge. The only test container was PostgreSQL, capped at one CPU and 512 MiB of RAM. The container was stopped after verification. The GitHub workflow passed local lint and has no GitHub-hosted run in this local repository.

Compose initialized all four tables on a fresh volume. The app reached them through the published loopback port. The seven tests confirmed readiness and failure responses, environment-based credentials, repeatable initialization, and session ownership constraints. Git ignores the local environment file. The live HTTP endpoint returned 200 with the app and database ready.

Docker Hub returned EOF while downloading an image layer. The Linux amd64 manifest digest from the Docker Official Images mirror exactly matched Docker Hub. Compose used the matching image under the existing `postgres:17.12` tag.

[Docker Official Images on Amazon ECR Public](https://aws.amazon.com/blogs/containers/docker-official-images-now-available-on-amazon-elastic-container-registry-public/)

**Installation and first start**

Docker reported installation success in its own log. The outer Windows installer process had yet to return an exit code when the running engine was verified.

```text
2026-12-01T21:43:31.1551236-05:00 | Start Windows PowerShell elevated for Microsoft WSL installation
Exit code: 0
```

```text
2026-12-01T21:43:36.8815610-05:00 | wsl.exe --install --no-distribution
The operation completed successfully. 

The operation completed successfully. 

Downloading: Windows Subsystem for Linux 3.0.5


Installing: Windows Subsystem for Linux 3.0.5


Windows Subsystem for Linux 3.0.5 has been installed.
Exit code: 0
```

```text
2026-12-01T21:45:45.2248398-05:00 | wsl.exe --version
WSL version: 3.0.5.0

Kernel version: 6.18.58.1-1

WSLg version: 1.0.79

MSRDC version: 1.2.7391

Direct3D version: 1.611.1-81528511

DXCore version: 10.0.26100.1-240331-1435.ge-release

Windows version: 10.0.26300.9974
Exit code: 0
2026-12-01T21:45:45.4025472-05:00 | wsl.exe --status
Default Version: 2

WSL1 is not supported with your current machine configuration.

Please enable the "Windows Subsystem for Linux" optional component to use WSL1.
Exit code: 0
2026-12-01T21:45:46.2999766-05:00 | wsl.exe --list --verbose
Windows Subsystem for Linux has no installed distributions.

You can resolve this by installing a distribution with the instructions below:



Use 'wsl.exe --list --online' to list available distributions

and 'wsl.exe --install <Distro>' to install.
Exit code: -1
2026-12-01T21:45:46.3972584-05:00 | Get-CimInstance Win32_OptionalFeature for WSL and VirtualMachinePlatform

Name                              InstallState
----                              ------------
VirtualMachinePlatform                       1
Microsoft-Windows-Subsystem-Linux            2

False HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending
False HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired
```

```text
2026-12-01T21:43:32.1408974-05:00 | Invoke-WebRequest official Docker Desktop 4.101.0 x64 installer and verify SHA-256
The SSL connection could not be established, see inner exception.
Exit code: 1
```

```text
2026-12-01T21:44:10.4366702-05:00 | curl.exe --fail --location --silent --show-error --retry 2 official Docker Desktop 4.101.0 x64 installer and verify SHA-256
curl: (35) Recv failure: Connection was reset
Exit code: 35
```

```text
2026-12-01T21:46:05.2777060-05:00 | winget.exe download --id Docker.DockerDesktop --exact --version 4.101.0 --source winget --download-directory C:\Users\LAXMI\Documents\Codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\docker-winget --skip-dependencies --disable-interactivity
Found Docker Desktop [Docker.DockerDesktop] Version 4.101.0
This application is licensed to you by its owner.
Microsoft is not responsible for, nor does it grant any licenses to, third-party packages.
Dependencies skipped.
Downloading https://desktop.docker.com/win/main/amd64/247714/Docker%20Desktop%20Installer.exe
Successfully verified installer hash
Installer downloaded: C:\Users\LAXMI\Documents\Codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\docker-winget\Docker Desktop_4.101.0_Machine_X64_exe_en-US.exe
Exit code: 0
```

```text
2026-12-01T21:47:02.8919622-05:00 | Docker Desktop Installer.exe install --user --backend=wsl-2 --quiet
a0b3689ecab384bd17db0d34c1ae4c9ff84e3923a309473d42e1d4c7b930a492

Status    : Valid
Publisher : CN=Docker Inc, O=Docker Inc, L=Palo Alto, S=California, C=US, SERIALNUMBER=4817464, OID.2.5.4.15=Private Organization, OID.1.3.6.1.4.1.311.60.2.1.2=Delaware, OID.1.3.6.1.4.1.311.60.2.1.3=US
```

```text
2026-12-01T21:52:51.4434973-05:00 | Docker Desktop installer log (selected backend and result)
[2026-12-02T02:47:38.909365600Z][InstallWorkflow][I] Selected backend mode: wsl-2
[2026-12-02T02:48:13.430399200Z][InstallWorkflow][I] Installation succeeded
2026-12-01T21:52:51.5237756-05:00 | Docker Desktop log (first-run terms confirmation)
[2026-12-02T02:49:53.428079300Z][com.docker.backend.exe.ipc] (557f8055) 989dbfdd-BackendAPI S->C Docker-Desktop/4.101.0 (Windows; x64; GUI) POST /license/accept (264.1248ms): OK
```

```text
2026-12-01T21:49:38.5815830-05:00 | Start-Process Docker Desktop.exe
Process ID: 22872
Launch exit code: 0

ProcessName           Id MainWindowTitle
-----------           -- ---------------
com.docker.backend  8392 
com.docker.backend 30360 
Docker Desktop     22872 
```

```text
2026-12-01T21:53:34.0332385-05:00 | docker buildx imagetools inspect docker.io/library/postgres:17.12 --raw (Linux amd64 manifest)
ERROR: error getting credentials - err: exec: "docker-credential-desktop": executable file not found in %PATH%, out: ``
Exit code: 1
2026-12-01T21:54:22.0323834-05:00 | docker buildx imagetools inspect docker.io/library/postgres:17.12 --raw (Linux amd64 manifest)
sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7
Exit code: 0
2026-12-01T21:54:24.0641356-05:00 | docker buildx imagetools inspect public.ecr.aws/docker/library/postgres:17.12 --raw (Linux amd64 manifest)
sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7
Exit code: 0
2026-12-01T21:54:24.8748789-05:00 | docker pull --platform linux/amd64 public.ecr.aws/docker/library/postgres@sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7
public.ecr.aws/docker/library/postgres@sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7: Pulling from docker/library/postgres
40748add9f4f: Pulling fs layer
2149995cda83: Pulling fs layer
bc01b986a545: Pulling fs layer
41741ad8f18b: Pulling fs layer
a7589d02dec6: Pulling fs layer
7bc04a78df3b: Pulling fs layer
c5d30bae042e: Pulling fs layer
09a41098055b: Pulling fs layer
9c65968cf2ec: Pulling fs layer
cab0e189e71d: Pulling fs layer
5560a5ec5caf: Pulling fs layer
56af9fffdfa1: Pulling fs layer
6c01c7b031f6: Pulling fs layer
41741ad8f18b: Download complete
c5d30bae042e: Download complete
2149995cda83: Download complete
09a41098055b: Download complete
7bc04a78df3b: Download complete
6c01c7b031f6: Download complete
5560a5ec5caf: Download complete
56af9fffdfa1: Download complete
a7589d02dec6: Download complete
cab0e189e71d: Download complete
9c65968cf2ec: Download complete
40748add9f4f: Download complete
40748add9f4f: Pull complete
c5d30bae042e: Pull complete
09a41098055b: Pull complete
cab0e189e71d: Pull complete
5560a5ec5caf: Pull complete
2149995cda83: Pull complete
7bc04a78df3b: Pull complete
9c65968cf2ec: Pull complete
bc01b986a545: Download complete
bc01b986a545: Pull complete
56af9fffdfa1: Pull complete
41741ad8f18b: Pull complete
6c01c7b031f6: Pull complete
a7589d02dec6: Pull complete
Digest: sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7
Status: Downloaded newer image for public.ecr.aws/docker/library/postgres@sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7
public.ecr.aws/docker/library/postgres@sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7
Exit code: 0
2026-12-01T21:55:11.6219496-05:00 | docker tag public.ecr.aws/docker/library/postgres@sha256:e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7 postgres:17.12
Exit code: 0
```

**Container acceptance commands**

Earlier Compose attempts stopped during the image download. Temporary CDN signatures were redacted from those outputs.

- `docker compose up -d db` at `2026-12-01T21:51:54.5412646-05:00`. Exit code `1`.

```text
 Image postgres:17.12 Pulling 
failed to copy: httpReadSeeker: failed open: failed to do request: Get "https://production.cloudfront.docker.com/registry-v2/docker/registry/v2/blobs/sha256/27/27aa017e1766f3ab3af3701c15f045b222603c679d06876caadc9d24f6093ade/data?Expires=1796182917&Signature=[REDACTED]&Key-Pair-Id=K31B9XRZB58O8Z": EOF
```

- `docker compose stop db` at `2026-12-01T21:51:57.6057482-05:00`. Exit code `0`. No output.

- `docker compose up -d db` at `2026-12-01T21:52:52.6240082-05:00`. Exit code `1`.

```text
 Image postgres:17.12 Pulling 
failed to copy: httpReadSeeker: failed open: failed to do request: Get "https://production.cloudfront.docker.com/registry-v2/docker/registry/v2/blobs/sha256/27/27aa017e1766f3ab3af3701c15f045b222603c679d06876caadc9d24f6093ade/data?Expires=1796182975&Signature=[REDACTED]&Key-Pair-Id=K31B9XRZB58O8Z": EOF
```

- `docker compose stop db` at `2026-12-01T21:52:56.0779640-05:00`. Exit code `0`. No output.

After Compose started, the first resource update failed because Docker required a swap limit alongside the memory limit. The final run supplied both limits.

- `docker compose up -d db` at `2026-12-01T21:55:40.8660632-05:00`. Exit code `0`.

```text
 Network pipeline-rescue-pr01-9a6082af45_default Creating 
 Volume pipeline-rescue-pr01-9a6082af45_db_data Creating 
 Volume pipeline-rescue-pr01-9a6082af45_db_data Created 
 Network pipeline-rescue-pr01-9a6082af45_default Created 
 Container pipeline-rescue-pr01-9a6082af45-db-1 Creating 
 Container pipeline-rescue-pr01-9a6082af45-db-1 Created 
 Container pipeline-rescue-pr01-9a6082af45-db-1 Starting 
 Container pipeline-rescue-pr01-9a6082af45-db-1 Started 
```

- `docker update --cpus 1 --memory 512m <PR01 test container>` at `2026-12-01T21:55:45.1401438-05:00`. Exit code `1`.

```text
Error response from daemon: Cannot update container 26b1fef15ea4764a018e8443f80531f5957bca1e8fd664102241a5232f56de25: Memory limit should be smaller than already set memoryswap limit, update the memoryswap at the same time
```

- `docker compose stop db` at `2026-12-01T21:55:45.4960574-05:00`. Exit code `0`.

```text
 Container pipeline-rescue-pr01-9a6082af45-db-1 Stopping 
 Container pipeline-rescue-pr01-9a6082af45-db-1 Stopped 
```

- `git rev-parse HEAD` at `2026-12-01T21:56:10.2599180-05:00`. Exit code `0`.

```text
285eabcf88a94e4c2b328e4b99ea04f7b3251ac4
```

- `wsl.exe --version` at `2026-12-01T21:56:10.3326285-05:00`. Exit code `0`.

```text
WSL version: 3.0.5.0

Kernel version: 6.18.58.1-1

WSLg version: 1.0.79

MSRDC version: 1.2.7391

Direct3D version: 1.611.1-81528511

DXCore version: 10.0.26100.1-240331-1435.ge-release

Windows version: 10.0.26300.9974
```

- `wsl.exe --list --verbose` at `2026-12-01T21:56:10.4037655-05:00`. Exit code `0`.

```text
  NAME              STATE           VERSION

* docker-desktop    Running         2
```

- `docker version` at `2026-12-01T21:56:10.4814490-05:00`. Exit code `0`.

```text
Client: Docker Engine - Community
 Version:           29.10.1
 API version:       1.57
 Go version:        go1.27.4
 Git commit:        c48360f
 Built:             Tue Nov 24 19:49:13 2026
 OS/Arch:           windows/amd64
 Context:           desktop-linux

Server: Docker Desktop 4.101.0 (247714)
 Engine:
  Version:          29.10.1
  API version:      1.57 (minimum version 1.40)
  Go version:       go1.27.4
  Git commit:       54cd494
  Built:            Tue Nov 24 19:44:43 2026
  OS/Arch:          linux/amd64
  Experimental:     false
 containerd:
  Version:          v2.4.2
  GitCommit:        b7a25261e029d68978bbf290df0a62fc819b3c51
 runc:
  Version:          1.5.3
  GitCommit:        v1.5.3-0-g46365c62
 docker-init:
  Version:          0.19.0
  GitCommit:        de40ad0
```

- `docker info` at `2026-12-01T21:56:10.7217651-05:00`. Exit code `0`.

```text
Client: Docker Engine - Community
 Version:    29.10.1
 Context:    desktop-linux
 Debug Mode: false
 Plugins:
  agent: Docker AI Agent Runner (Docker Inc.)
    Version:  v1.162.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-agent.exe
  ai: Docker AI Agent - Ask Gordon (Docker Inc.)
    Version:  v1.33.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-ai.exe
  buildx: Docker Buildx (Docker Inc.)
    Version:  v0.39.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-buildx.exe
  compose: Docker Compose (Docker Inc.)
    Version:  v5.8.1
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-compose.exe
  debug: Get a shell into any image or container (Docker Inc.)
    Version:  0.49.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-debug.exe
  desktop: Docker Desktop commands (Docker Inc.)
    Version:  4.101.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-desktop.exe
  dhi: CLI for managing Docker Hardened Images (Docker Inc.)
    Version:  v0.0.13
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-dhi.exe
  extension: Manages Docker extensions (Docker Inc.)
    Version:  v0.2.32
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-extension.exe
  init: Creates Docker-related starter files for your project (Docker Inc.)
    Version:  v1.4.1
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-init.exe
  mcp: Docker MCP Plugin (Docker Inc.)
    Version:  v0.44.3
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-mcp.exe
  model: Docker Model Runner (Docker Inc.)
    Version:  v1.2.9
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-model.exe
  offload: Docker Offload (Docker Inc.)
    Version:  v0.7.76
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-offload.exe
  pass: Docker Pass Secrets Manager Plugin (beta) (Docker Inc.)
    Version:  v0.3.2
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-pass.exe
  sandbox: "docker sandbox" is deprecated, use Docker Sandboxes instead (Docker Inc.)
    Version:  v0.13.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-sandbox.exe
  scout: Docker Scout (Docker Inc.)
    Version:  v1.28.0
    Path:     C:\Users\LAXMI\.docker\cli-plugins\docker-scout.exe

Server:
 Containers: 1
  Running: 0
  Paused: 0
  Stopped: 1
 Images: 1
 Server Version: 29.10.1
 Storage Driver: overlayfs
  driver-type: io.containerd.snapshotter.v1
 Logging Driver: local
 Cgroup Driver: cgroupfs
 Cgroup Version: 2
 Plugins:
  Volume: local
  Network: bridge host ipvlan macvlan null overlay
  Log: awslogs fluentd gcplogs gelf journald json-file local splunk syslog
 CDI spec directories:
  /etc/cdi
  /var/run/cdi
 Discovered Devices:
  cdi: docker.com/gpu=webgpu
 Swarm: inactive
 Runtimes: io.containerd.runc.v2 nvidia runc
 Default Runtime: runc
 Init Binary: docker-init
 containerd version: b7a25261e029d68978bbf290df0a62fc819b3c51
 runc version: v1.5.3-0-g46365c62
 init version: de40ad0
 Security Options:
  seccomp
   Profile: builtin
  cgroupns
 Kernel Version: 6.18.58.1-microsoft-standard-WSL2
 Operating System: Docker Desktop
 OSType: linux
 Architecture: x86_64
 CPUs: 8
 Total Memory: 3.699GiB
 Name: docker-desktop
 ID: 4c5fd533-577c-40c0-841c-fc5268fa5f77
 Docker Root Dir: /var/lib/docker
 Debug Mode: false
 HTTP Proxy: http.docker.internal:3128
 HTTPS Proxy: http.docker.internal:3128
 No Proxy: hubproxy.docker.internal
 Labels:
  com.docker.desktop.address=npipe://\\.\pipe\docker_cli
 Experimental: false
 Insecure Registries:
  hubproxy.docker.internal:5555
  127.0.0.0/8
  ::1/128
 Live Restore Enabled: false
 Firewall Backend: iptables
```

- `docker compose version` at `2026-12-01T21:56:11.7731242-05:00`. Exit code `0`.

```text
Docker Compose version v5.8.1
```

- `python -m pip install -e ".[dev]"` at `2026-12-01T21:56:12.0106296-05:00`. Exit code `0`.

```text
Obtaining file:///C:/Users/LAXMI/Documents/Codex/2026-12-01/c-users-laxmi-desktop-ai-portfolio-2/outputs/pipeline-rescue
  Installing build dependencies: started
  Installing build dependencies: finished with status 'done'
  Checking if build backend supports build_editable: started
  Checking if build backend supports build_editable: finished with status 'done'
  Getting requirements to build editable: started
  Getting requirements to build editable: finished with status 'done'
  Preparing editable metadata (pyproject.toml): started
  Preparing editable metadata (pyproject.toml): finished with status 'done'
Requirement already satisfied: fastapi==0.135.1 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pipeline-rescue==0.1.0) (0.135.1)
Requirement already satisfied: psycopg==3.3.3 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from psycopg[binary]==3.3.3->pipeline-rescue==0.1.0) (3.3.3)
Requirement already satisfied: python-dotenv==1.2.1 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pipeline-rescue==0.1.0) (1.2.1)
Requirement already satisfied: uvicorn==0.41.0 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pipeline-rescue==0.1.0) (0.41.0)
Requirement already satisfied: starlette>=0.46.0 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from fastapi==0.135.1->pipeline-rescue==0.1.0) (1.10.0)
Requirement already satisfied: pydantic>=2.7.0 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from fastapi==0.135.1->pipeline-rescue==0.1.0) (2.14.4)
Requirement already satisfied: typing-extensions>=4.8.0 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from fastapi==0.135.1->pipeline-rescue==0.1.0) (4.16.0)
Requirement already satisfied: typing-inspection>=0.4.2 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from fastapi==0.135.1->pipeline-rescue==0.1.0) (0.4.5)
Requirement already satisfied: annotated-doc>=0.0.2 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from fastapi==0.135.1->pipeline-rescue==0.1.0) (0.0.7)
Requirement already satisfied: tzdata in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from psycopg==3.3.3->psycopg[binary]==3.3.3->pipeline-rescue==0.1.0) (2026.6)
Requirement already satisfied: psycopg-binary==3.3.3 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from psycopg[binary]==3.3.3->pipeline-rescue==0.1.0) (3.3.3)
Requirement already satisfied: click>=7.0 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from uvicorn==0.41.0->pipeline-rescue==0.1.0) (8.5.1)
Requirement already satisfied: h11>=0.8 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from uvicorn==0.41.0->pipeline-rescue==0.1.0) (0.16.0)
Requirement already satisfied: httpx==0.28.1 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pipeline-rescue==0.1.0) (0.28.1)
Requirement already satisfied: pytest==8.4.2 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pipeline-rescue==0.1.0) (8.4.2)
Requirement already satisfied: anyio in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from httpx==0.28.1->pipeline-rescue==0.1.0) (4.16.0)
Requirement already satisfied: certifi in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from httpx==0.28.1->pipeline-rescue==0.1.0) (2026.11.20)
Requirement already satisfied: httpcore==1.* in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from httpx==0.28.1->pipeline-rescue==0.1.0) (1.0.9)
Requirement already satisfied: idna in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from httpx==0.28.1->pipeline-rescue==0.1.0) (3.20)
Requirement already satisfied: colorama>=0.4 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pytest==8.4.2->pipeline-rescue==0.1.0) (0.4.6)
Requirement already satisfied: iniconfig>=1 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pytest==8.4.2->pipeline-rescue==0.1.0) (2.3.1)
Requirement already satisfied: packaging>=20 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pytest==8.4.2->pipeline-rescue==0.1.0) (26.4)
Requirement already satisfied: pluggy<2,>=1.5 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pytest==8.4.2->pipeline-rescue==0.1.0) (1.7.0)
Requirement already satisfied: pygments>=2.7.2 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pytest==8.4.2->pipeline-rescue==0.1.0) (2.21.0)
Requirement already satisfied: annotated-types>=0.6.0 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pydantic>=2.7.0->fastapi==0.135.1->pipeline-rescue==0.1.0) (0.8.0)
Requirement already satisfied: pydantic-core==2.50.5 in c:\users\laxmi\documents\codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\pr01-venv\lib\site-packages (from pydantic>=2.7.0->fastapi==0.135.1->pipeline-rescue==0.1.0) (2.50.5)
Checking if build backend supports build_editable: started
Checking if build backend supports build_editable: finished with status 'done'
Building wheels for collected packages: pipeline-rescue
  Building editable for pipeline-rescue (pyproject.toml): started
  Building editable for pipeline-rescue (pyproject.toml): finished with status 'done'
  Created wheel for pipeline-rescue: filename=pipeline_rescue-0.1.0-0.editable-py3-none-any.whl size=3005 sha256=ebd219f8c357487c2ed5304568a13d06ef8c555748d628a882cab40c6945e820
  Stored in directory: C:\Users\LAXMI\AppData\Local\Temp\pip-ephem-wheel-cache-oga_ipy2\wheels\c8\37\01\fe8832d9572ac715e258f202c7bec7607203b2a1ff434b738a
Successfully built pipeline-rescue
Installing collected packages: pipeline-rescue
  Attempting uninstall: pipeline-rescue
    Found existing installation: pipeline-rescue 0.1.0
    Uninstalling pipeline-rescue-0.1.0:
      Successfully uninstalled pipeline-rescue-0.1.0
Successfully installed pipeline-rescue-0.1.0
```

- `docker compose up -d db` at `2026-12-01T21:56:26.5610394-05:00`. Exit code `0`.

```text
 Volume pipeline-rescue-pr01-74fd039f1f_db_data Creating 
 Network pipeline-rescue-pr01-74fd039f1f_default Creating 
 Volume pipeline-rescue-pr01-74fd039f1f_db_data Created 
 Network pipeline-rescue-pr01-74fd039f1f_default Created 
 Container pipeline-rescue-pr01-74fd039f1f-db-1 Creating 
 Container pipeline-rescue-pr01-74fd039f1f-db-1 Created 
 Container pipeline-rescue-pr01-74fd039f1f-db-1 Starting 
 Container pipeline-rescue-pr01-74fd039f1f-db-1 Started 
```

- `docker update --cpus 1 --memory 512m --memory-swap 768m 825924c1935a33db1120509d0a0a884aa74828a7c8d00e6efbf47cc81498841d` at `2026-12-01T21:56:29.8310878-05:00`. Exit code `0`.

```text
825924c1935a33db1120509d0a0a884aa74828a7c8d00e6efbf47cc81498841d
```

- `docker compose ps db` at `2026-12-01T21:56:33.7479669-05:00`. Exit code `0`.

```text
NAME                                   IMAGE            COMMAND                  SERVICE   CREATED         STATUS                   PORTS
pipeline-rescue-pr01-74fd039f1f-db-1   postgres:17.12   "docker-entrypoint.s…"   db        7 seconds ago   Up 6 seconds (healthy)   127.0.0.1:55973->5432/tcp
```

- `docker compose logs --no-color db` at `2026-12-01T21:56:34.0723913-05:00`. Exit code `0`.

```text
db-1  | The files belonging to this database system will be owned by user "postgres".
db-1  | This user must also own the server process.
db-1  | 
db-1  | The database cluster will be initialized with locale "en_US.utf8".
db-1  | The default database encoding has accordingly been set to "UTF8".
db-1  | The default text search configuration will be set to "english".
db-1  | 
db-1  | Data page checksums are disabled.
db-1  | 
db-1  | fixing permissions on existing directory /var/lib/postgresql/data ... ok
db-1  | creating subdirectories ... ok
db-1  | selecting dynamic shared memory implementation ... posix
db-1  | selecting default "max_connections" ... 100
db-1  | selecting default "shared_buffers" ... 128MB
db-1  | selecting default time zone ... Etc/UTC
db-1  | creating configuration files ... ok
db-1  | running bootstrap script ... ok
db-1  | performing post-bootstrap initialization ... ok
db-1  | syncing data to disk ... ok
db-1  | 
db-1  | 
db-1  | initdb: warning: enabling "trust" authentication for local connections
db-1  | initdb: hint: You can change this by editing pg_hba.conf or using the option -A, or --auth-local and --auth-host, the next time you run initdb.
db-1  | Success. You can now start the database server using:
db-1  | 
db-1  |     pg_ctl -D /var/lib/postgresql/data -l logfile start
db-1  | 
db-1  | waiting for server to start....2026-12-02 02:56:32.188 UTC [55] LOG:  starting PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit
db-1  | 2026-12-02 02:56:32.192 UTC [55] LOG:  listening on Unix socket "/var/run/postgresql/.s.PGSQL.5432"
db-1  | 2026-12-02 02:56:32.212 UTC [58] LOG:  database system was shut down at 2026-12-02 02:56:31 UTC
db-1  | 2026-12-02 02:56:32.231 UTC [55] LOG:  database system is ready to accept connections
db-1  |  done
db-1  | server started
db-1  | CREATE DATABASE
db-1  | 
db-1  | 
db-1  | /usr/local/bin/docker-entrypoint.sh: running /docker-entrypoint-initdb.d/001_schema.sql
db-1  | BEGIN
db-1  |  pg_advisory_xact_lock 
db-1  | -----------------------
db-1  |  
db-1  | (1 row)
db-1  | 
db-1  | CREATE TABLE
db-1  | CREATE TABLE
db-1  | CREATE TABLE
db-1  | CREATE TABLE
db-1  | COMMIT
db-1  | 
db-1  | 
db-1  | waiting for server to shut down...2026-12-02 02:56:32.609 UTC [55] LOG:  received fast shutdown request
db-1  | .2026-12-02 02:56:32.616 UTC [55] LOG:  aborting any active transactions
db-1  | 2026-12-02 02:56:32.619 UTC [55] LOG:  background worker "logical replication launcher" (PID 61) exited with exit code 1
db-1  | 2026-12-02 02:56:32.620 UTC [56] LOG:  shutting down
db-1  | 2026-12-02 02:56:32.624 UTC [56] LOG:  checkpoint starting: shutdown immediate
db-1  | 2026-12-02 02:56:32.838 UTC [56] LOG:  checkpoint complete: wrote 949 buffers (5.8%); 0 WAL file(s) added, 0 removed, 0 recycled; write=0.047 s, sync=0.153 s, total=0.219 s; sync files=321, longest=0.006 s, average=0.001 s; distance=4487 kB, estimate=4487 kB; lsn=0/19632F8, redo lsn=0/19632F8
db-1  | 2026-12-02 02:56:32.844 UTC [55] LOG:  database system is shut down
db-1  |  done
db-1  | server stopped
db-1  | 
db-1  | PostgreSQL init process complete; ready for start up.
db-1  | 
db-1  | 2026-12-02 02:56:33.042 UTC [1] LOG:  starting PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit
db-1  | 2026-12-02 02:56:33.045 UTC [1] LOG:  listening on IPv4 address "0.0.0.0", port 5432
db-1  | 2026-12-02 02:56:33.045 UTC [1] LOG:  listening on IPv6 address "::", port 5432
db-1  | 2026-12-02 02:56:33.053 UTC [1] LOG:  listening on Unix socket "/var/run/postgresql/.s.PGSQL.5432"
db-1  | 2026-12-02 02:56:33.063 UTC [73] LOG:  database system was shut down at 2026-12-02 02:56:32 UTC
db-1  | 2026-12-02 02:56:33.081 UTC [1] LOG:  database system is ready to accept connections
```

- `python "C:\Users\LAXMI\Documents\Codex\2026-12-01\c-users-laxmi-desktop-ai-portfolio-2\work\check-pr01-container-schema.py"` at `2026-12-01T21:56:34.4647859-05:00`. Exit code `0`.

```text
Database: pipeline_rescue
User: pipeline_rescue
PostgreSQL: 17.12 (Debian 17.12-1.pgdg13+1)
Tables: action_events, action_proposals, agent_steps, incidents
```

- `python -m pytest -q tests/test_foundation.py` at `2026-12-01T21:56:35.3952059-05:00`. Exit code `0`.

```text
.......                                                                  [100%]
7 passed in 4.39s
```

- `python -m pytest -q` at `2026-12-01T21:56:41.5098326-05:00`. Exit code `0`.

```text
.......                                                                  [100%]
7 passed in 4.29s
```

- `python -m app.db` at `2026-12-01T21:56:47.4252590-05:00`. Exit code `0`.

```text
Database schema is ready.
```

- `curl.exe --silent --show-error --include --fail http://127.0.0.1:49673/health` at `2026-12-01T21:56:49.6261156-05:00`. Exit code `0`.

```text
HTTP/1.1 200 OK
date: Wed, 02 Dec 2026 02:56:49 GMT
server: uvicorn
content-length: 34
content-type: application/json

{"app":"ready","database":"ready"}
```

- `actionlint.exe .github/workflows/pipeline-rescue.yml` at `2026-12-01T21:56:49.8210842-05:00`. Exit code `0`. No output.

- `docker compose stop db` at `2026-12-01T21:56:51.0959944-05:00`. Exit code `0`.

```text
 Container pipeline-rescue-pr01-74fd039f1f-db-1 Stopping 
 Container pipeline-rescue-pr01-74fd039f1f-db-1 Stopped 
```

<!-- pr01-docker-install-end -->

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
