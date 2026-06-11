"""Trace storage for AgentOps Monitor.

A deliberately simple, dependency-free store:

* spans are appended to an **append-only JSONL file** (one span per line) so the
  history survives restarts and is trivially greppable/streamable, and
* an **in-memory list** mirrors the file for fast querying and aggregation.

This mirrors how real observability backends are layered (durable log + queryable
index) while staying small enough to read in one sitting. A ``threading.Lock``
guards writes so the FastAPI app and background scripts can share one store.
"""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Iterable

from .models import Span, SpanInput
from .pricing import cost_usd


class TraceStore:
    """Append-only JSONL store with an in-memory mirror for queries."""

    def __init__(self, path: str = "data/traces.jsonl") -> None:
        self.path = path
        self._lock = threading.Lock()
        self._spans: list[Span] = []
        self._ids: set[str] = set()
        self._ensure_dir()
        self._load()

    # --- setup -----------------------------------------------------------
    def _ensure_dir(self) -> None:
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)

    def _load(self) -> None:
        """Replay the JSONL file into memory on startup (idempotent by span id)."""
        if not os.path.exists(self.path):
            return
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    span = Span.model_validate_json(line)
                except Exception:
                    # Skip a corrupt/partial line rather than crash the whole load.
                    continue
                if span.id not in self._ids:
                    self._spans.append(span)
                    self._ids.add(span.id)

    # --- writes ----------------------------------------------------------
    def add(self, span_input: SpanInput) -> Span:
        """Normalize a SpanInput into a Span, compute derived fields, persist it."""
        span = self._finalize(span_input)
        with self._lock:
            self._spans.append(span)
            self._ids.add(span.id)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(span.model_dump_json() + "\n")
        return span

    def add_span(self, span: Span) -> Span:
        """Persist an already-built Span (used by the in-process Tracer)."""
        with self._lock:
            if span.id in self._ids:
                return span
            self._spans.append(span)
            self._ids.add(span.id)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(span.model_dump_json() + "\n")
        return span

    def add_many(self, inputs: Iterable[SpanInput]) -> list[Span]:
        return [self.add(i) for i in inputs]

    def _finalize(self, s: SpanInput) -> Span:
        """Fill in latency, totals and cost from whatever the caller provided."""
        # Latency: prefer explicit, else derive from timestamps, else 0.
        if s.latency_ms is not None:
            latency = float(s.latency_ms)
        elif s.start_time is not None and s.end_time is not None:
            latency = max(0.0, (s.end_time - s.start_time) * 1000.0)
        else:
            latency = 0.0

        start = s.start_time if s.start_time is not None else time.time()
        end = s.end_time if s.end_time is not None else start + latency / 1000.0

        total_tokens = s.prompt_tokens + s.completion_tokens
        cost = (
            s.cost_usd
            if s.cost_usd is not None
            else cost_usd(s.model, s.prompt_tokens, s.completion_tokens)
        )

        return Span(
            trace_id=s.trace_id or Span().trace_id,
            parent_id=s.parent_id,
            name=s.name,
            kind=s.kind,
            provider=s.provider,
            model=s.model,
            start_time=start,
            end_time=end,
            latency_ms=round(latency, 3),
            prompt_tokens=s.prompt_tokens,
            completion_tokens=s.completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost,
            status=s.status,
            error=s.error,
            tags=s.tags,
            metadata=s.metadata,
        )

    # --- reads -----------------------------------------------------------
    def all(self) -> list[Span]:
        with self._lock:
            return list(self._spans)

    def query(
        self,
        *,
        since_seconds: float | None = None,
        model: str | None = None,
        provider: str | None = None,
        status: str | None = None,
        trace_id: str | None = None,
        limit: int | None = None,
    ) -> list[Span]:
        """Filter spans. ``since_seconds`` keeps spans whose end_time is within the
        last N seconds. Results are newest-first; ``limit`` caps the count."""
        now = time.time()
        with self._lock:
            rows = list(self._spans)

        def keep(sp: Span) -> bool:
            if since_seconds is not None and (now - sp.end_time) > since_seconds:
                return False
            if model is not None and sp.model != model:
                return False
            if provider is not None and sp.provider != provider:
                return False
            if status is not None and sp.status != status:
                return False
            if trace_id is not None and sp.trace_id != trace_id:
                return False
            return True

        rows = [sp for sp in rows if keep(sp)]
        rows.sort(key=lambda sp: sp.end_time, reverse=True)
        if limit is not None:
            rows = rows[:limit]
        return rows

    def count(self) -> int:
        with self._lock:
            return len(self._spans)

    def clear(self) -> None:
        """Wipe memory and truncate the file. Used by tests and demo resets."""
        with self._lock:
            self._spans.clear()
            self._ids.clear()
            if os.path.exists(self.path):
                open(self.path, "w", encoding="utf-8").close()
