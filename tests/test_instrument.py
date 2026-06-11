"""Tests for the instrumentation SDK (Tracer, spans, nesting, errors)."""

import pytest

from agentops.instrument import Tracer


def test_span_records_cost_and_latency(store):
    tracer = Tracer(store)
    with tracer.span("llm.chat", model="mock-1") as rec:
        rec.set_usage(prompt_tokens=1_000_000, completion_tokens=1_000_000)
    spans = store.all()
    assert len(spans) == 1
    s = spans[0]
    assert s.total_tokens == 2_000_000
    assert s.cost_usd == 0.15  # auto-computed from pricing
    assert s.latency_ms >= 0
    assert s.status == "ok"


def test_nested_spans_share_trace_and_link_parent(store):
    tracer = Tracer(store)
    with tracer.span("agent.run", kind="agent") as parent:
        parent_id = parent.span.id
        with tracer.span("llm.chat", kind="llm") as child:
            child.set_usage(10, 10)
    by_name = {s.name: s for s in store.all()}
    assert by_name["llm.chat"].trace_id == by_name["agent.run"].trace_id
    assert by_name["llm.chat"].parent_id == parent_id
    assert by_name["agent.run"].parent_id is None


def test_error_span_captured_and_exception_reraised(store):
    tracer = Tracer(store)
    with pytest.raises(ValueError):
        with tracer.span("llm.chat") as rec:
            rec.set_usage(10, 0)
            raise ValueError("kaboom")
    s = store.all()[0]
    assert s.status == "error"
    assert "ValueError" in (s.error or "")


def test_explicit_cost_override_respected(store):
    tracer = Tracer(store)
    with tracer.span("llm.chat", model="mock-1") as rec:
        rec.set_usage(100, 100).set_cost(9.99)
    assert store.all()[0].cost_usd == 9.99


def test_tags_and_metadata_persist(store):
    tracer = Tracer(store)
    with tracer.span("llm.chat") as rec:
        rec.set_tag("step", "plan").set_metadata(goal="demo")
    s = store.all()[0]
    assert s.tags["step"] == "plan"
    assert s.metadata["goal"] == "demo"
