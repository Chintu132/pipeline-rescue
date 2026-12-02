import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import DatabaseConfigError
from app.actions import router as recovery_router
from app.db import schema_is_ready
from app.incidents import router

app = FastAPI(title="Pipeline Rescue")
app.include_router(router)
app.include_router(recovery_router)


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
