"""Tests for metric aggregation and percentiles."""

from agentops.aggregator import aggregate, percentile
from agentops.models import Span


def _span(latency: float, status: str = "ok", model: str = "mock-1", cost: float = 0.001) -> Span:
    return Span(
        model=model,
        provider="mock",
        latency_ms=latency,
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        cost_usd=cost,
        status=status,
    )


def test_percentile_matches_known_values():
    data = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    assert percentile(data, 50) == 55.0  # interpolated median
    assert percentile(data, 0) == 10
    assert percentile(data, 100) == 100


def test_percentile_empty_is_zero():
    assert percentile([], 95) == 0.0


def test_aggregate_counts_and_error_rate():
    spans = [_span(100), _span(200), _span(300, status="error")]
    m = aggregate(spans)
    assert m.total_requests == 3
    assert m.total_errors == 1
    assert round(m.error_rate, 3) == round(1 / 3, 3)
    assert m.total_tokens == 450


def test_aggregate_latency_percentiles():
    spans = [_span(float(x)) for x in range(1, 101)]
    m = aggregate(spans)
    assert m.latency.max_ms == 100.0
    assert 94 <= m.latency.p95_ms <= 96
    assert m.latency.avg_ms == 50.5


def test_aggregate_groups_by_model():
    spans = [_span(100, model="mock-1"), _span(100, model="gpt-4o-mini"), _span(100, model="mock-1")]
    m = aggregate(spans)
    assert m.by_model["mock-1"]["requests"] == 2
    assert m.by_model["gpt-4o-mini"]["requests"] == 1
    assert "avg_latency_ms" in m.by_model["mock-1"]


def test_aggregate_empty():
    m = aggregate([])
    assert m.total_requests == 0
    assert m.error_rate == 0.0
    assert m.latency.p95_ms == 0.0
