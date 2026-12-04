"""Session-scoped data for the demo interface."""

import asyncio
import json
import re
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse

from app.agent import Limits
from app.demo_limits import demo_allowance
from adapters.replay import AdapterError, ReplayAdapter
from app.incidents import adapter_mode, investigation_limits, recovery_advice, require_session
from app.mcp_client import ToolCallError, call_tool, connect_tools
from app.tool_contracts import TaskRequest
from scenarios.selection import select_dataset

WEB = Path(__file__).resolve().parent
router = APIRouter()
Session = Annotated[UUID, Depends(require_session)]
Selection = Annotated[TaskRequest, Query()]


@lru_cache(maxsize=1)
def recordings():
    return json.loads((WEB / "recordings/v2.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def demo_page():
    script_version = sha256((WEB / "assets/demo.js").read_bytes()).hexdigest()[:16]
    return (WEB / "index.html").read_text(encoding="utf-8").replace("__DEMO_SCRIPT_VERSION__", script_version)


@router.get("/", include_in_schema=False)
def home():
    return HTMLResponse(demo_page(), headers={
        "Cache-Control": "no-cache",
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
    })


@router.get("/demo/context")
def context(session: Session, limits: Annotated[Limits, Depends(investigation_limits)]):
    bundle = recordings()
    return {
        "mode": adapter_mode(), "dataset": select_dataset(), "provenance": bundle["provenance"],
        "allowance": demo_allowance(session, limits.model_calls),
    }


@router.get("/demo/details")
async def details(selection: Selection, session: Session):
    try:
        async with asyncio.timeout(20), connect_tools(adapter_mode()) as tools:
            log = await call_tool(tools, "get_task_logs", selection.model_dump())
            graph = await call_tool(tools, "get_dag_structure", {"dag_id": selection.dag_id})
            history = await call_tool(tools, "get_run_history", {"dag_id": selection.dag_id})
            source = await call_tool(tools, "check_source_file", {
                **selection.model_dump(exclude={"task_id"}), "source_id": "batch",
            })
    except ToolCallError:
        raise HTTPException(404, {"code": "selection_not_found"}) from None
    except TimeoutError:
        raise HTTPException(504, {"code": "tool_timeout"}) from None
    except Exception:
        raise HTTPException(502, {"code": "tool_unavailable"}) from None
    return {"log": log, "graph": graph, "history": history, "source": source}


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def incident_title(dag_id, object_key=None, task_id="ingest_batch"):
    """A readable title such as "Orders ingest · 15 Jan". It never names the root cause."""
    parts = (object_key or "").split("/")
    if len(parts) >= 2 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[1]) and 1 <= int(parts[1][5:7]) <= 12:
        return f"{parts[0].title()} {task_id.split('_')[0]} · {int(parts[1][8:])} {MONTHS[int(parts[1][5:7]) - 1]}"
    return dag_id.replace("_", " ").capitalize()


@router.get("/demo/titles")
def titles(session: Session):
    """Readable titles by run id, taken from the source file path and date."""
    try:
        cases = ReplayAdapter().cases if adapter_mode() == "replay" else {}
    except AdapterError:
        cases = {}
    return {
        case.failed_run.run_id: incident_title(dag_id, getattr(case.source_snapshot, "object_key", None))
        for dag_id, case in cases.items()
    }


@router.get("/demo/recorded")
def recorded(selection: Selection, session: Session):
    bundle = recordings()
    if select_dataset() == "v2":
        match = bundle["recordings"].get(selection.run_id)
        if match and match["selection"] == selection.model_dump():
            diagnosis = match["diagnosis"]
            advice = recovery_advice(
                diagnosis["root_cause"] if diagnosis else None,
                dag_id=selection.dag_id, run_id=selection.run_id, task_id=selection.task_id,
                explanation=diagnosis["explanation"] if diagnosis else None,
                evidence_tools=[item["tool_name"] for item in diagnosis["evidence"]] if diagnosis else [],
            )
            return {**match, "mode": "recorded", "provenance": bundle["provenance"], "recovery": advice.model_dump()}
    raise HTTPException(404, {"code": "recording_unavailable"})
