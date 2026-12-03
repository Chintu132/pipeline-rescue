import re
from dataclasses import dataclass
from time import monotonic
from typing import Literal

from app.model_client import Usage

StepStatus = Literal["succeeded", "failed", "timeout", "blocked"]
StepOrigin = Literal["harness", "model"]
_CREDENTIAL = re.compile(
    r"""(?i)(\bBearer\s+|\b(?:[a-z0-9_]*(?:password|api_key|access_token|secret))["']?\s*[:=]\s*)"""
    r"""(?:"[^"]*"|'[^']*'|[^\s,;]+)"""
)
_OPENAI_KEY = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}")
_URL_CREDENTIAL = re.compile(r"(://[^\s/:]+:)[^\s/@]+@")


def redact_text(value: str) -> str:
    value = _CREDENTIAL.sub(r"\1[REDACTED]", value)
    value = _URL_CREDENTIAL.sub(r"\1[REDACTED]@", value)
    return _OPENAI_KEY.sub("[REDACTED]", value)


def redact(value):
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


@dataclass(frozen=True)
class TraceEntry:
    kind: Literal["model", "tool"]
    inputs: dict
    elapsed_ms: int
    status: StepStatus
    origin: StepOrigin
    tool: str | None = None
    provider: str | None = None
    model: str | None = None
    usage: Usage | None = None


def elapsed_ms(started: float) -> int:
    return round((monotonic() - started) * 1000)
