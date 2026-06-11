"""Tests for the alerting + guardrail engine."""

from agentops.alerts import check_guardrail, evaluate_alerts
from agentops.models import LatencyStats, Metrics


def _metrics(**kw) -> Metrics:
    base = dict(
        total_requests=100,
        total_errors=0,
        error_rate=0.0,
        total_cost_usd=0.0,
        latency=LatencyStats(p95_ms=100.0),
    )
    base.update(kw)
    return Metrics(**base)


def test_budget_critical_when_exceeded(settings):
    alerts = evaluate_alerts(_metrics(total_cost_usd=1.5), settings)  # budget=1.0
    rules = {(a.rule, a.severity) for a in alerts}
    assert ("budget_exceeded", "critical") in rules


def test_budget_warning_near_threshold(settings):
    alerts = evaluate_alerts(_metrics(total_cost_usd=0.85), settings)  # 85% of 1.0
    assert any(a.rule == "budget_exceeded" and a.severity == "warning" for a in alerts)


def test_no_budget_alert_when_low(settings):
    alerts = evaluate_alerts(_metrics(total_cost_usd=0.10), settings)
    assert not any(a.rule == "budget_exceeded" for a in alerts)


def test_latency_slo_breach(settings):
    alerts = evaluate_alerts(_metrics(latency=LatencyStats(p95_ms=5000.0)), settings)
    assert any(a.rule == "latency_slo_breach" for a in alerts)


def test_error_rate_spike_needs_volume(settings):
    # Above threshold but below min volume -> no alert.
    low_vol = _metrics(total_requests=3, total_errors=3, error_rate=1.0)
    assert not any(a.rule == "error_rate_spike" for a in evaluate_alerts(low_vol, settings))
    # Enough volume -> alert fires.
    high_vol = _metrics(total_requests=50, total_errors=25, error_rate=0.5)
    assert any(a.rule == "error_rate_spike" for a in evaluate_alerts(high_vol, settings))


def test_guardrail_allows_within_budget(settings):
    d = check_guardrail(current_spend_usd=0.10, projected_call_cost_usd=0.05, settings=settings)
    assert d.allow is True
    assert d.remaining_usd == 0.90


def test_guardrail_blocks_over_budget(settings):
    d = check_guardrail(current_spend_usd=0.98, projected_call_cost_usd=0.10, settings=settings)
    assert d.allow is False
    assert "Blocked" in d.reason
