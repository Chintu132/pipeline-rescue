import json
import os
import subprocess
import warnings

import pytest
from pytest import PytestUnknownMarkWarning

from app.db import connect
from scenarios.capture import COMPOSE, ROOT, airflow_client, read_evidence, read_fixture
from scenarios.selection import case_count, dataset_directory, select_dataset

# The foundation config stays unchanged in PR02.
with warnings.catch_warnings():
    warnings.simplefilter("ignore", PytestUnknownMarkWarning)
    pytestmark = pytest.mark.airflow_live


@pytest.fixture(autouse=True)
def require_live_selection(request):
    if "airflow_live" not in request.config.getoption("-m").split():
        pytest.skip("Run explicitly with -m airflow_live against the local sandbox.")


def test_all_selected_recordings_match_live_airflow():
    version = select_dataset()
    directory = ROOT.joinpath(*dataset_directory(version))
    captures = json.loads((directory / "evidence.json").read_text(encoding="utf-8"))
    catalog = read_fixture("catalog.json", directory / "fixtures")
    assert len(captures) == len(catalog) == case_count(version)
    with airflow_client() as client:
        for captured in captures:
            case_id = captured["case_id"]
            assert read_evidence(client, case_id, catalog[case_id]) == captured


def metadata_psql(role, password, statement):
    return subprocess.run(
        COMPOSE + [
            "exec", "-T", "-e", "PGPASSWORD", "metadata",
            "psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-h", "127.0.0.1",
            "-U", role, "-d", "airflow_metadata",
        ],
        input=statement,
        text=True,
        capture_output=True,
        env={**os.environ, "PGPASSWORD": password},
        timeout=30,
    )


def test_application_login_cannot_manage_airflow_metadata():
    with connect() as app_db:
        app_role, app_name = app_db.execute("SELECT current_user, current_database()").fetchone()
        password = app_db.info.get_parameters().get("password") or os.environ.get("POSTGRES_PASSWORD")
    assert app_role != "airflow_metadata"
    assert app_name != "airflow_metadata"
    assert password, "Set the app database password in POSTGRES_PASSWORD for the role check."

    metadata = metadata_psql(
        "airflow_metadata", os.environ["AIRFLOW_DB_PASSWORD"],
        "SELECT current_user, to_regclass('public.dag_run') IS NOT NULL;",
    )
    assert metadata.returncode == 0, metadata.stderr
    assert metadata.stdout.strip() == "airflow_metadata|t"

    denied = metadata_psql(
        app_role, password,
        "BEGIN; CREATE TABLE pr02_role_probe (id int); ROLLBACK;",
    )
    assert denied.returncode == 2
    error = denied.stderr.lower()
    assert (
        f'role "{app_role.lower()}" does not exist' in error
        or "password authentication failed" in error
    )
