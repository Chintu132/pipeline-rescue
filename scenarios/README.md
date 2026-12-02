# PR02 local Airflow sandbox

Airflow 3.3.2 runs as one Compose service. It uses LocalExecutor with two task slots
and a separate PostgreSQL metadata service. Airflow listens on loopback. The
metadata service has no host port. Use this stack with synthetic data.

From the repository root, activate the PR01 Python environment, set
`AIRFLOW_DB_PASSWORD` to a new local password containing only URL-safe characters,
then run the following commands. Keep the password stable for the life of the
metadata volume. Set `AIRFLOW_PORT` to use a port other than 8080.

```powershell
docker compose -f compose.airflow.yml up -d --wait
python -m scenarios.capture --all
python -m pytest -q tests/test_scenarios.py
python -m pytest -q tests/test_airflow_live.py -m airflow_live
```

The role test requires the PR01 application database to be running, with its
connection settings and `POSTGRES_PASSWORD` in the environment. The capture client
reads the generated local Airflow password through Compose. You can also supply it
in `AIRFLOW_SANDBOX_PASSWORD`.

Each of the twenty DAGs has a successful reference run and a deliberately failed
trial. The failures emit scripted messages. They make no network calls and never
exhaust memory, disk or other resources. The run, task and log data come from
Airflow's public `/api/v2` REST API. The source snapshots and measurements are
synthetic fixture observations. The capture keeps the original scripted log message
and strips execution timestamps and paths added by Airflow so repeat captures
produce the same bytes for the same fixtures.

The four intake cases share the same staging log. Source observations show the
number of objects opened at the cutoff. Historical measurements carry a separate
producer ledger observation about a later commit. The fixture represents that
ledger as a fixed synthetic timeline. The two archive cases share one parser log
and one observed digest. The provenance decision requires both the observed digest
and the upstream manifest digest. Evaluation case and label files stay outside
the mounted fixtures and the replay capture.

Stop the sandbox when you finish to return memory to the laptop.

```powershell
docker compose -f compose.airflow.yml stop
```
