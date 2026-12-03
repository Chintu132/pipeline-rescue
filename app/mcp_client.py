"""Connect the application to its MCP subprocess."""

import os
import sys
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Literal

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.tool_contracts import TOOLS
from scenarios.selection import DATASET_ENV, select_dataset


class ToolCallError(Exception):
    pass


@asynccontextmanager
async def connect_tools(mode: Literal["replay", "airflow"] = "replay", *, dataset=None):
    if mode not in {"replay", "airflow"}:
        raise ValueError("Choose the replay or airflow adapter.")
    env = {"PIPELINE_RESCUE_ADAPTER": mode, DATASET_ENV: select_dataset(dataset)}
    if mode == "airflow":
        for name in ("AIRFLOW_PORT", "AIRFLOW_SANDBOX_PASSWORD"):
            if name in os.environ:
                env[name] = os.environ[name]
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "app.mcp_server"], env=env,
    )
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=20)) as session:
            await session.initialize()
            yield session


async def call_tool(session: ClientSession, name: str, arguments: dict):
    if name not in TOOLS:
        raise ToolCallError("Unknown Pipeline Rescue tool.")
    result = await session.call_tool(name, arguments)
    if result.isError:
        message = next((item.text for item in result.content if item.type == "text"), "Tool call failed.")
        raise ToolCallError(message)
    return TOOLS[name].response.model_validate(result.structuredContent)
