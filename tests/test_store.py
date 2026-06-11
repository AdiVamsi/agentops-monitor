"""Tests for the append-only trace store."""

import time

from agentops.models import SpanInput
from agentops.store import TraceStore


def _mk(**kw) -> SpanInput:
    base = dict(model="mock-1", provider="mock", prompt_tokens=100, completion_tokens=50)
    base.update(kw)
    return SpanInput(**base)


def test_add_computes_cost_and_totals(store: TraceStore):
    span = store.add(_mk(latency_ms=123.0))
    assert span.total_tokens == 150
    assert span.cost_usd > 0
    assert span.latency_ms == 123.0
    assert store.count() == 1


def test_latency_derived_from_timestamps(store: TraceStore):
    now = time.time()
    span = store.add(_mk(start_time=now, end_time=now + 0.25, latency_ms=None))
    assert 240 <= span.latency_ms <= 260  # ~250ms


def test_persistence_reload(tmp_path):
    path = str(tmp_path / "t.jsonl")
    s1 = TraceStore(path)
    s1.add(_mk())
    s1.add(_mk(status="error", completion_tokens=0, error="boom"))
    # New store instance replays the file.
    s2 = TraceStore(path)
    assert s2.count() == 2


def test_query_filters(store: TraceStore):
    store.add(_mk(model="mock-1", provider="mock"))
    store.add(_mk(model="gpt-4o-mini", provider="openai"))
    store.add(_mk(model="mock-1", status="error", completion_tokens=0))

    assert len(store.query(model="mock-1")) == 2
    assert len(store.query(provider="openai")) == 1
    assert len(store.query(status="error")) == 1
    assert len(store.query(limit=1)) == 1


def test_query_since_seconds(store: TraceStore):
    now = time.time()
    store.add(_mk(start_time=now - 10_000, end_time=now - 10_000, latency_ms=10))
    store.add(_mk(start_time=now, end_time=now, latency_ms=10))
    recent = store.query(since_seconds=60)
    assert len(recent) == 1


def test_clear(store: TraceStore):
    store.add(_mk())
    store.clear()
    assert store.count() == 0
