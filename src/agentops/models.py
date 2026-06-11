"""Pydantic v2 data models for AgentOps Monitor.

The central object is a ``Span`` — one instrumented unit of work (an LLM call, an
agent step, a tool call, or a retrieval). Spans can nest via ``parent_id`` so a
multi-step agent run forms a tree that shares one ``trace_id``.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

SpanKind = Literal["llm", "agent", "tool", "retrieval"]
SpanStatus = Literal["ok", "error"]


def _now() -> float:
    return time.time()


def _new_id() -> str:
    return uuid.uuid4().hex[:16]


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


class SpanInput(BaseModel):
    """What a caller sends to ingest a span. Server fills in derived fields.

    Either provide ``latency_ms`` directly, or provide ``start_time``/``end_time``
    and let the server compute it. Cost is computed server-side from the pricing
    table unless explicitly overridden.
    """

    name: str = "llm.chat"
    kind: SpanKind = "llm"
    provider: str = "mock"
    model: str = "mock-1"
    trace_id: str | None = None
    parent_id: str | None = None

    start_time: float | None = None
    end_time: float | None = None
    latency_ms: float | None = None

    prompt_tokens: int = 0
    completion_tokens: int = 0

    status: SpanStatus = "ok"
    error: str | None = None

    cost_usd: float | None = None  # optional override; else computed from pricing
    tags: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Span(BaseModel):
    """A fully-formed, persisted trace span."""

    id: str = Field(default_factory=_new_id)
    trace_id: str = Field(default_factory=_new_id)
    parent_id: str | None = None

    name: str = "llm.chat"
    kind: SpanKind = "llm"
    provider: str = "mock"
    model: str = "mock-1"

    start_time: float = Field(default_factory=_now)
    end_time: float = Field(default_factory=_now)
    latency_ms: float = 0.0

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    cost_usd: float = 0.0

    status: SpanStatus = "ok"
    error: str | None = None

    tags: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    ts: str = Field(default_factory=lambda: _iso(_now()))

    def model_post_init(self, __context: Any) -> None:  # noqa: D401
        # Keep total_tokens consistent if the caller forgot to set it.
        if self.total_tokens == 0 and (self.prompt_tokens or self.completion_tokens):
            object.__setattr__(
                self, "total_tokens", self.prompt_tokens + self.completion_tokens
            )


class LatencyStats(BaseModel):
    avg_ms: float = 0.0
    p50_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    max_ms: float = 0.0


class Metrics(BaseModel):
    """Aggregated metrics over a set of spans within a time window."""

    window_seconds: int | None = None
    total_requests: int = 0
    total_errors: int = 0
    error_rate: float = 0.0

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0.0

    latency: LatencyStats = Field(default_factory=LatencyStats)

    by_model: dict[str, dict[str, float]] = Field(default_factory=dict)
    by_provider: dict[str, dict[str, float]] = Field(default_factory=dict)


AlertRule = Literal["budget_exceeded", "latency_slo_breach", "error_rate_spike"]
Severity = Literal["info", "warning", "critical"]


class Alert(BaseModel):
    """A single fired alert produced by the rules engine."""

    id: str = Field(default_factory=_new_id)
    rule: AlertRule
    severity: Severity
    message: str
    value: float
    threshold: float
    ts: str = Field(default_factory=lambda: _iso(_now()))


class GuardrailDecision(BaseModel):
    """Result of a pre-request budget guardrail check."""

    allow: bool
    reason: str
    projected_spend_usd: float
    budget_usd: float
    remaining_usd: float
