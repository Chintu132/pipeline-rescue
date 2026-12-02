import asyncio
from socket import AF_INET, SOCK_STREAM, socket
from uuid import uuid4

import httpx
import pytest
from psycopg.conninfo import conninfo_to_dict
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from app.config import database_conninfo
from app.db import connect, initialize_schema
from app.main import app


async def get_health() -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        return await client.get("/health")


@pytest.fixture
def initialized_database(empty_database):
    initialize_schema()


def test_health_reports_ready(initialized_database):
    response = asyncio.run(get_health())

    assert response.status_code == 200
    assert response.json() == {"app": "ready", "database": "ready"}


def test_health_reports_missing_schema(empty_database):
    response = asyncio.run(get_health())

    assert response.status_code == 503
    assert response.json() == {"app": "ready", "database": "schema_missing"}


def test_health_reports_missing_config(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in ("DATABASE_URL", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.delenv(name, raising=False)

    response = asyncio.run(get_health())

    assert response.status_code == 503
    assert response.json() == {"app": "ready", "database": "not_configured"}


def test_health_reports_unreachable_database(monkeypatch):
    with socket(AF_INET, SOCK_STREAM) as reserved_port:
        reserved_port.bind(("127.0.0.1", 0))
        port = reserved_port.getsockname()[1]
        monkeypatch.setenv("DATABASE_URL", f"postgresql://127.0.0.1:{port}/pipeline_rescue")
        response = asyncio.run(get_health())

    assert response.status_code == 503
    assert response.json() == {"app": "ready", "database": "unavailable"}


def test_database_settings_use_environment_and_dotenv(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "POSTGRES_USER=local_user\n"
        "POSTGRES_PASSWORD='synthetic password @'\n"
        "POSTGRES_DB=local_db\n"
        "POSTGRES_PORT=5432\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("POSTGRES_PORT", "5437")
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST"):
        monkeypatch.delenv(name, raising=False)

    assert conninfo_to_dict(database_conninfo()) == {
        "host": "127.0.0.1",
        "port": "5437",
        "user": "local_user",
        "password": "synthetic password @",
        "dbname": "local_db",
    }

    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1/override_db")
    assert conninfo_to_dict(database_conninfo())["dbname"] == "override_db"


def test_repeated_initialization_preserves_data(initialized_database):
    with connect() as conn:
        conn.execute(
            "INSERT INTO incidents (session_id, dag_id, run_id) VALUES (%s, %s, %s)",
            (uuid4(), "demo_dag", "demo_run"),
        )

    initialize_schema()
    initialize_schema()

    with connect() as conn:
        assert conn.execute("SELECT run_id FROM incidents").fetchall() == [("demo_run",)]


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
            VALUES (%s, %s, %s, %s, %s, 'claimed', %s)
        """
        conn.execute(insert_event, (*scope, proposal, "claim-1"))

        insert_step = """
            INSERT INTO agent_steps
                (session_id, incident_id, dag_id, run_id, step_number, kind,
                 tool_name, elapsed_ms, status)
            VALUES (%s, %s, %s, %s, %s, 'tool', 'get_task_logs', 5, 'succeeded')
        """
        conn.execute(insert_step, (*scope, 1))

        for statement, extra in (
            (insert_proposal, ()),
            (insert_event, (proposal, "claim-2")),
            (insert_step, (2,)),
        ):
            for invalid_scope in (wrong_session, wrong_run):
                with pytest.raises(ForeignKeyViolation), conn.transaction():
                    conn.execute(statement, (*invalid_scope, *extra))

        with pytest.raises(UniqueViolation), conn.transaction():
            conn.execute(insert_event, (*scope, proposal, "claim-1"))
        with pytest.raises(UniqueViolation), conn.transaction():
            conn.execute(insert_step, (*scope, 1))
        with pytest.raises(CheckViolation), conn.transaction():
            conn.execute("UPDATE agent_steps SET input_tokens = 1")

        conn.execute(
            """
            INSERT INTO agent_steps
                (session_id, incident_id, dag_id, run_id, step_number, kind,
                 provider, model, elapsed_ms, status)
            VALUES (%s, %s, %s, %s, 2, 'model', 'demo_provider', 'demo_model', 5, 'failed')
            """,
            scope,
        )
        assert conn.execute(
            "SELECT input_tokens, output_tokens, estimated_cost_usd FROM agent_steps WHERE kind = 'model'"
        ).fetchone() == (None, None, None)
