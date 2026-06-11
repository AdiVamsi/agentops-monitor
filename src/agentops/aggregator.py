"""Metric aggregation for AgentOps Monitor.

Turns a flat list of spans into the numbers an on-call engineer actually looks at:
request volume, error rate, token usage, spend, and a latency distribution
(p50/p95/p99). Pure-Python percentiles keep the dependency list short and the
maths auditable.
"""

from __future__ import annotations

from .models import LatencyStats, Metrics, Span


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolation percentile (same method as numpy's default).

    ``pct`` is 0..100. Returns 0.0 for an empty list. Implemented by hand so a
    reviewer can verify the latency numbers without trusting a library.
    """
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    ordered = sorted(values)
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return float(ordered[low] + (ordered[high] - ordered[low]) * frac)


def _latency_stats(latencies: list[float]) -> LatencyStats:
    if not latencies:
        return LatencyStats()
    return LatencyStats(
        avg_ms=round(sum(latencies) / len(latencies), 3),
        p50_ms=round(percentile(latencies, 50), 3),
        p95_ms=round(percentile(latencies, 95), 3),
        p99_ms=round(percentile(latencies, 99), 3),
        max_ms=round(max(latencies), 3),
    )


def _group(spans: list[Span], key) -> dict[str, dict[str, float]]:
    """Group spans by a key function and summarise each bucket."""
    out: dict[str, dict[str, float]] = {}
    for sp in spans:
        bucket = out.setdefault(
            key(sp),
            {"requests": 0, "errors": 0, "tokens": 0, "cost_usd": 0.0, "_lat_sum": 0.0},
        )
        bucket["requests"] += 1
        bucket["errors"] += 1 if sp.status == "error" else 0
        bucket["tokens"] += sp.total_tokens
        bucket["cost_usd"] += sp.cost_usd
        bucket["_lat_sum"] += sp.latency_ms
    # Finalize: round cost, compute avg latency, drop the running sum.
    for bucket in out.values():
        reqs = bucket["requests"] or 1
        bucket["avg_latency_ms"] = round(bucket.pop("_lat_sum") / reqs, 3)
        bucket["cost_usd"] = round(bucket["cost_usd"], 6)
    return out


def aggregate(spans: list[Span], window_seconds: int | None = None) -> Metrics:
    """Compute a :class:`Metrics` summary over the given spans."""
    if not spans:
        return Metrics(window_seconds=window_seconds)

    total = len(spans)
    errors = sum(1 for s in spans if s.status == "error")
    prompt_tokens = sum(s.prompt_tokens for s in spans)
    completion_tokens = sum(s.completion_tokens for s in spans)
    total_tokens = sum(s.total_tokens for s in spans)
    total_cost = sum(s.cost_usd for s in spans)
    latencies = [s.latency_ms for s in spans]

    return Metrics(
        window_seconds=window_seconds,
        total_requests=total,
        total_errors=errors,
        error_rate=round(errors / total, 4) if total else 0.0,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        total_cost_usd=round(total_cost, 6),
        latency=_latency_stats(latencies),
        by_model=_group(spans, lambda s: s.model),
        by_provider=_group(spans, lambda s: s.provider),
    )
