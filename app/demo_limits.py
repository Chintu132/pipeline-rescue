"""Reserve demo budget before an investigation can contact the provider."""

import asyncio
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from dotenv import dotenv_values
from fastapi import Depends, HTTPException

from app.agent import Limits
from app.db import connect
from app.incidents import investigation_limits, require_session
from app.model_client import DEFAULT_MODEL, ModelFailure, open_model

# Same conservative per-request reservation as the approved evaluation runner.
REQUEST_RESERVE_MICROS = 3_200
MIGRATION = Path(__file__).resolve().parents[1] / "sql/003_demo_limits.sql"
TODAY_UTC = "(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date"


@dataclass(frozen=True)
class Budget:
    session_runs: int
    daily_calls: int
    session_micros: int
    daily_micros: int


def micros(value):
    scaled = Decimal(value) * 1_000_000
    if not scaled.is_finite() or not 0 < scaled <= 1_000_000_000 or scaled != scaled.to_integral_value():
        raise ValueError("Invalid demo spending cap.")
    return int(scaled)


def demo_configuration():
    settings = {**dotenv_values(".env", interpolate=False), **os.environ}
    if not (settings.get("OPENAI_API_KEY") or "").strip():
        return None, "model_not_configured"
    if (settings.get("OPENAI_MODEL") or DEFAULT_MODEL) != DEFAULT_MODEL:
        return None, "demo_model_not_approved"
    try:
        runs = int(settings.get("PIPELINE_RESCUE_DEMO_SESSION_RUNS", "2"))
        calls = int(settings.get("PIPELINE_RESCUE_DEMO_DAILY_CALLS", "24"))
        if not 1 <= runs <= 1000 or not 1 <= calls <= 100_000:
            raise ValueError
        return Budget(
            runs, calls, micros(settings["PIPELINE_RESCUE_DEMO_SESSION_USD"]),
            micros(settings["PIPELINE_RESCUE_DEMO_DAILY_USD"]),
        ), None
    except (KeyError, InvalidOperation, ValueError):
        return None, "demo_budget_not_configured"


def initialize_demo_schema():
    with connect() as connection:
        connection.autocommit = True
        connection.execute(MIGRATION.read_text(encoding="utf-8"))


def budget_error(budget, session, daily, calls):
    reserve = calls * REQUEST_RESERVE_MICROS
    if session[0] >= budget.session_runs or session[1] + reserve > budget.session_micros:
        return "demo_session_cap"
    if daily[0] + calls > budget.daily_calls or daily[1] + reserve > budget.daily_micros:
        return "demo_daily_cap"
    return None


def reserve_run(session_id, budget, calls):
    if not 1 <= calls <= 6:
        raise ValueError("Invalid model request limit.")
    reserve = calls * REQUEST_RESERVE_MICROS
    with connect() as connection:
        connection.execute(f"INSERT INTO demo_daily_budget(budget_day) VALUES ({TODAY_UTC}) ON CONFLICT DO NOTHING")
        daily = connection.execute(
            f"SELECT model_calls, reserved_usd_micros FROM demo_daily_budget WHERE budget_day = {TODAY_UTC} FOR UPDATE",
        ).fetchone()
        connection.execute(
            "INSERT INTO demo_session_budget(session_id) VALUES (%s) ON CONFLICT DO NOTHING", (session_id,),
        )
        session = connection.execute(
            "SELECT runs, reserved_usd_micros FROM demo_session_budget WHERE session_id = %s FOR UPDATE",
            (session_id,),
        ).fetchone()
        error = budget_error(budget, session, daily, calls)
        if error:
            raise HTTPException(429, {"code": error})
        connection.execute(
            "UPDATE demo_session_budget SET runs = runs + 1, reserved_usd_micros = reserved_usd_micros + %s "
            "WHERE session_id = %s", (reserve, session_id),
        )
        connection.execute(
            f"UPDATE demo_daily_budget SET model_calls = model_calls + %s, "
            f"reserved_usd_micros = reserved_usd_micros + %s WHERE budget_day = {TODAY_UTC}",
            (calls, reserve),
        )


def demo_allowance(session_id, calls):
    budget, unavailable = demo_configuration()
    if unavailable:
        return {"live_available": False, "reason": unavailable}
    try:
        with connect() as connection:
            session = connection.execute(
                "SELECT runs, reserved_usd_micros FROM demo_session_budget WHERE session_id = %s", (session_id,),
            ).fetchone() or (0, 0)
            daily = connection.execute(
                f"SELECT model_calls, reserved_usd_micros FROM demo_daily_budget WHERE budget_day = {TODAY_UTC}",
            ).fetchone() or (0, 0)
    except psycopg.Error:
        return {"live_available": False, "reason": "demo_budget_unavailable"}
    reason = budget_error(budget, session, daily, calls)
    return {
        "live_available": reason is None,
        "reason": reason,
        "session": {"runs": session[0], "limit": budget.session_runs,
                    "reserved_micros": session[1], "limit_micros": budget.session_micros},
        "daily": {"calls": daily[0], "limit": budget.daily_calls,
                  "reserved_micros": daily[1], "limit_micros": budget.daily_micros},
    }


async def capped_model(
    session_id: Annotated[UUID, Depends(require_session)],
    limits: Annotated[Limits, Depends(investigation_limits)],
):
    budget, unavailable = demo_configuration()
    if unavailable:
        raise HTTPException(503, {"code": unavailable})
    try:
        await asyncio.to_thread(reserve_run, session_id, budget, limits.model_calls)
    except psycopg.Error:
        raise HTTPException(503, {"code": "demo_budget_unavailable"}) from None
    try:
        async with open_model() as model:
            yield model
    except ModelFailure as error:
        raise HTTPException(503, {"code": error.code}) from None


if __name__ == "__main__":
    initialize_demo_schema()
