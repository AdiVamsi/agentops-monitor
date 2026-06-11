"""Instrumentation SDK for AgentOps Monitor.

This is the surface a developer touches. Wrap any unit of work and the tracer
records a span (latency, tokens, cost, status, errors) into the store:

    tracer = Tracer(store)

    with tracer.span("llm.chat", kind="llm", provider="mock", model="mock-1") as s:
        result = call_model(...)
        s.set_usage(prompt_tokens=120, completion_tokens=80)

Nested spans (e.g. an agent step that makes several LLM calls) are linked
automatically through a ``contextvars`` stack so the parent/child tree is built
without the caller passing ids around. A failing block is recorded as an error
span and the exception is re-raised — instrumentation never hides bugs.
"""

from __future__ import annotations

import contextvars
import functools
import time
from typing import Any, Callable

from .models import Span, SpanKind
from .pricing import cost_usd
from .store import TraceStore

# Tracks the currently-open span so children can find their parent + trace id.
_current_span: contextvars.ContextVar[Span | None] = contextvars.ContextVar(
    "agentops_current_span", default=None
)


class SpanRecorder:
    """Handle yielded inside a ``with tracer.span(...)`` block.

    The caller uses it to attach token usage, tags, metadata, or an explicit cost
    override while the work runs.
    """

    def __init__(self, span: Span) -> None:
        self._span = span

    @property
    def span(self) -> Span:
        return self._span

    def set_usage(self, prompt_tokens: int = 0, completion_tokens: int = 0) -> "SpanRecorder":
        self._span.prompt_tokens = prompt_tokens
        self._span.completion_tokens = completion_tokens
        self._span.total_tokens = prompt_tokens + completion_tokens
        return self

    def set_cost(self, cost_usd_value: float) -> "SpanRecorder":
        self._span.cost_usd = round(float(cost_usd_value), 6)
        return self

    def set_tag(self, key: str, value: str) -> "SpanRecorder":
        self._span.tags[key] = str(value)
        return self

    def set_metadata(self, **kwargs: Any) -> "SpanRecorder":
        self._span.metadata.update(kwargs)
        return self


class _SpanContext:
    """Context manager returned by :meth:`Tracer.span`."""

    def __init__(self, tracer: "Tracer", span: Span, auto_cost: bool) -> None:
        self._tracer = tracer
        self._span = span
        self._auto_cost = auto_cost
        self._token: contextvars.Token | None = None

    def __enter__(self) -> SpanRecorder:
        self._span.start_time = time.time()
        self._token = _current_span.set(self._span)
        return SpanRecorder(self._span)

    def __exit__(self, exc_type, exc, tb) -> bool:
        self._span.end_time = time.time()
        self._span.latency_ms = round(
            (self._span.end_time - self._span.start_time) * 1000.0, 3
        )
        if exc is not None:
            self._span.status = "error"
            self._span.error = f"{exc_type.__name__}: {exc}"
        # Compute cost from usage unless the caller already set one.
        if self._auto_cost and self._span.cost_usd == 0.0:
            self._span.cost_usd = cost_usd(
                self._span.model,
                self._span.prompt_tokens,
                self._span.completion_tokens,
            )
        if self._token is not None:
            _current_span.reset(self._token)
        self._tracer.store.add_span(self._span)
        # Returning False re-raises any exception — never swallow caller errors.
        return False


class Tracer:
    """Creates spans against a :class:`TraceStore`."""

    def __init__(self, store: TraceStore) -> None:
        self.store = store

    def span(
        self,
        name: str,
        *,
        kind: SpanKind = "llm",
        provider: str = "mock",
        model: str = "mock-1",
        tags: dict[str, str] | None = None,
        metadata: dict[str, Any] | None = None,
        auto_cost: bool = True,
    ) -> _SpanContext:
        """Open a new span. If called inside another span, links parent + trace id."""
        parent = _current_span.get()
        span = Span(
            name=name,
            kind=kind,
            provider=provider,
            model=model,
            tags=dict(tags or {}),
            metadata=dict(metadata or {}),
            trace_id=parent.trace_id if parent else Span().trace_id,
            parent_id=parent.id if parent else None,
        )
        return _SpanContext(self, span, auto_cost=auto_cost)


# A process-wide default tracer is convenient for the ``@observe`` decorator. It
# is created lazily so importing the package never touches the filesystem.
_default_tracer: Tracer | None = None


def get_default_tracer() -> Tracer:
    global _default_tracer
    if _default_tracer is None:
        from .config import settings

        _default_tracer = Tracer(TraceStore(settings.data_path))
    return _default_tracer


def set_default_tracer(tracer: Tracer) -> None:
    """Override the default tracer (tests point this at a temp store)."""
    global _default_tracer
    _default_tracer = tracer


def observe(
    name: str | None = None,
    *,
    kind: SpanKind = "agent",
    provider: str = "mock",
    model: str = "mock-1",
) -> Callable:
    """Decorator that wraps a function call in a span on the default tracer.

    Handy for instrumenting agent steps or tool functions with one line:

        @observe("agent.plan", kind="agent")
        def plan(goal): ...
    """

    def decorator(fn: Callable) -> Callable:
        span_name = name or f"{fn.__module__}.{fn.__name__}"

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            tracer = get_default_tracer()
            with tracer.span(span_name, kind=kind, provider=provider, model=model):
                return fn(*args, **kwargs)

        return wrapper

    return decorator
