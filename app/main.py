import os
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import DatabaseConfigError
from app.actions import router as recovery_router
from app.db import schema_is_ready
from app.demo_limits import capped_model
from app.incidents import configured_model, router
from web.demo import WEB, router as demo_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.environ.get("PIPELINE_RESCUE_HOSTED") == "1" and (
        os.environ.get("PIPELINE_RESCUE_ADAPTER", "replay") != "replay"
        or os.environ.get("PIPELINE_RESCUE_DATASET") != "v2"
    ):
        raise RuntimeError("Hosted mode requires the v2 replay adapter.")
    yield

app = FastAPI(
    title="Pipeline Rescue",
    lifespan=lifespan,
    openapi_url=None if os.environ.get("PIPELINE_RESCUE_HOSTED") == "1" else "/openapi.json",
)
app.include_router(router)
app.include_router(recovery_router)
app.include_router(demo_router)
app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")
app.dependency_overrides[configured_model] = capped_model


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, _error: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Invalid request."})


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
