from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.config import database_conninfo


@pytest.fixture
def empty_database(monkeypatch):
    admin_conninfo = database_conninfo()
    schema = f"foundation_{uuid4().hex}"
    with psycopg.connect(admin_conninfo, connect_timeout=3, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        monkeypatch.setenv(
            "DATABASE_URL",
            make_conninfo(admin_conninfo, options=f"-c search_path={schema}"),
        )
        try:
            yield
        finally:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
