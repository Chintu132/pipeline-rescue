from pathlib import Path

import psycopg

from app.config import DatabaseConfigError, database_conninfo

SCHEMA_FILE = Path(__file__).resolve().parents[1] / "sql" / "001_schema.sql"
TRACE_MIGRATION = SCHEMA_FILE.with_name("002_agent_step_scope.sql")


def connect() -> psycopg.Connection:
    return psycopg.connect(database_conninfo(), connect_timeout=3)


def initialize_schema() -> None:
    with connect() as conn:
        conn.autocommit = True
        for schema in (SCHEMA_FILE, TRACE_MIGRATION):
            conn.execute(schema.read_text(encoding="utf-8"))


def schema_is_ready() -> bool:
    with connect() as conn:
        ready, = conn.execute(
            """
            SELECT to_regclass('incidents') IS NOT NULL
               AND to_regclass('action_proposals') IS NOT NULL
               AND to_regclass('action_events') IS NOT NULL
               AND to_regclass('agent_steps') IS NOT NULL
               AND EXISTS (
                   SELECT 1 FROM pg_attribute
                   WHERE attrelid = to_regclass('agent_steps') AND attname = 'origin' AND NOT attisdropped
               )
            """
        ).fetchone()
    return ready


if __name__ == "__main__":
    try:
        initialize_schema()
    except DatabaseConfigError as exc:
        raise SystemExit(str(exc)) from None
    except psycopg.OperationalError:
        raise SystemExit("Cannot connect to PostgreSQL. Check the service and settings.") from None
    print("Database schema is ready.")
