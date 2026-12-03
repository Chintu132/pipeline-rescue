import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.exceptions import AirflowException
from airflow.sdk import DAG, get_current_context, task

CATALOG = json.loads(Path("/opt/airflow/fixtures/catalog.json").read_text())


def make_dag(case_id):
    with DAG(
        dag_id=f"rescue_{case_id}",
        schedule=None,
        start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        catchup=False,
        max_active_runs=1,
        default_args={"retries": 0, "execution_timeout": timedelta(seconds=45)},
    ) as dag:

        @task(task_id="ingest_batch")
        def ingest():
            run = get_current_context()["dag_run"]
            fixture = CATALOG[case_id]
            if run.conf.get("sample") == "reference":
                logging.info("PR02_BASELINE %s", json.dumps(fixture["history"], sort_keys=True))
                return
            if run.conf.get("sample") != "trial":
                raise AirflowException("Choose a sandbox trial or reference run.")
            message = fixture["message"]
            if "records_read" in fixture["source"]:
                logging.info("PR02_SOURCE %s", json.dumps(fixture["source"], sort_keys=True))
            logging.error("PR02_DIAGNOSTIC %s", message)
            raise AirflowException(message)

        ingest()
    return dag


for case in sorted(CATALOG):
    globals()[f"rescue_{case}"] = make_dag(case)
