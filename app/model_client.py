"""The OpenAI call and its usage accounting."""

import json
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from dotenv import dotenv_values
from openai import APIError, APITimeoutError, AsyncOpenAI

from app.schemas import DiagnosisDraft

DEFAULT_MODEL = "gpt-6-luna"
MAX_REQUEST_BYTES = 16_000
# Standard text rates per one million tokens, checked 2026-12-02.
RATES = {DEFAULT_MODEL: (Decimal("0.10"), Decimal("0.50"))}


class ModelFailure(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Usage:
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: Decimal | None


@dataclass(frozen=True)
class FunctionCall:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ModelTurn:
    model: str
    content: str | None = None
    calls: tuple[FunctionCall, ...] = ()
    usage: Usage | None = None
    error: str | None = None


class ModelClient(Protocol):
    provider: str
    model: str

    async def complete(self, messages: list[dict], tools: list[dict], max_output_tokens: int) -> ModelTurn: ...


def usage_for(model: str, inputs: int | None, outputs: int | None) -> Usage:
    rate = RATES.get(model)
    cost = None
    if rate and inputs is not None and outputs is not None:
        cost = ((inputs * rate[0] + outputs * rate[1]) / 1_000_000).quantize(Decimal("0.00000001"))
    return Usage(inputs, outputs, cost)


RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {"name": "pipeline_diagnosis", "strict": True, "schema": DiagnosisDraft.model_json_schema()},
}


class OpenAIModel:
    provider = "openai"

    def __init__(self, client: AsyncOpenAI, model: str):
        self.client = client
        self.model = model

    async def complete(self, messages, tools, max_output_tokens):
        request = {
            "model": self.model,
            "messages": messages,
            "response_format": RESPONSE_FORMAT,
            "max_completion_tokens": max_output_tokens,
            "service_tier": "default",
            "store": False,
        }
        if tools:
            request.update(tools=tools, parallel_tool_calls=False)
        if self.model == DEFAULT_MODEL:
            request["reasoning_effort"] = "none"
        if len(json.dumps(request, ensure_ascii=False).encode()) > MAX_REQUEST_BYTES:
            raise ModelFailure("model_input_limit")
        try:
            result = await self.client.chat.completions.create(**request)
        except APITimeoutError:
            raise ModelFailure("model_timeout") from None
        except APIError:
            raise ModelFailure("model_unavailable") from None

        usage = None
        if result.usage is not None:
            usage = usage_for(self.model, result.usage.prompt_tokens, result.usage.completion_tokens)
        if not result.choices:
            return ModelTurn(result.model, usage=usage, error="invalid_model_response")
        choice = result.choices[0]
        if choice.finish_reason == "length":
            return ModelTurn(result.model, usage=usage, error="model_output_limit")
        if choice.finish_reason not in {"stop", "tool_calls"} or choice.message.refusal:
            return ModelTurn(result.model, usage=usage, error="invalid_model_response")
        calls = choice.message.tool_calls or ()
        if any(call.type != "function" for call in calls):
            return ModelTurn(result.model, usage=usage, error="invalid_model_response")
        return ModelTurn(
            model=result.model, content=choice.message.content,
            calls=tuple(FunctionCall(call.id, call.function.name, call.function.arguments) for call in calls),
            usage=usage,
        )


@asynccontextmanager
async def open_model():
    settings = {**dotenv_values(".env", interpolate=False), **os.environ}
    key = settings.get("OPENAI_API_KEY") or ""
    if not key.strip():
        raise ModelFailure("model_not_configured")
    model = settings.get("OPENAI_MODEL") or DEFAULT_MODEL
    async with AsyncOpenAI(
        api_key=key, base_url="https://api.openai.com/v1", max_retries=0,
        timeout=15,
    ) as client:
        yield OpenAIModel(client, model)
