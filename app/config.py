import os

from dotenv import dotenv_values
from psycopg.conninfo import make_conninfo


class DatabaseConfigError(ValueError):
    pass


def database_conninfo() -> str:
    settings = {**dotenv_values(".env", interpolate=False), **os.environ}
    if database_url := settings.get("DATABASE_URL"):
        return database_url

    required = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
    missing = [name for name in required if not settings.get(name)]
    if missing:
        raise DatabaseConfigError(
            f"Set DATABASE_URL or provide {', '.join(missing)}."
        )

    return make_conninfo(
        host=settings.get("POSTGRES_HOST") or "127.0.0.1",
        port=settings.get("POSTGRES_PORT") or "5432",
        dbname=settings["POSTGRES_DB"],
        user=settings["POSTGRES_USER"],
        password=settings["POSTGRES_PASSWORD"],
    )
