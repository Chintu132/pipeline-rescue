import psycopg
from fastapi import FastAPI, Response

from app.config import DatabaseConfigError
from app.db import schema_is_ready

app = FastAPI(title="Pipeline Rescue")


@app.get("/health")
def health(response: Response) -> dict[str, str]:
    try:
        database = "ready" if schema_is_ready() else "schema_missing"
    except DatabaseConfigError:
        database = "not_configured"
    except psycopg.Error:
        database = "unavailable"

    if database != "ready":
        response.status_code = 503
    return {"app": "ready", "database": database}
