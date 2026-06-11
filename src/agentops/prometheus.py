"""Prometheus exposition rendering.

Exposes the aggregated metrics in the Prometheus text format so the same backend
that powers the dashboard can be scraped by Prometheus/Grafana — the standard
MLOps observability stack. No client library needed; the format is simple enough
to emit by hand, which also keeps the dependency list short.
"""

from __future__ import annotations

from .models import Metrics


def _line(name: str, value: float, labels: dict[str, str] | None = None) -> str:
    if labels:
        label_str = ",".join(f'{k}="{v}"' for k, v in labels.items())
        return f"{name}{{{label_str}}} {value}"
    return f"{name} {value}"


def render_prometheus(metrics: Metrics) -> str:
    """Render :class:`Metrics` as a Prometheus exposition payload (text/plain)."""
    lines: list[str] = []

    def add_metric(name: str, help_text: str, mtype: str, body: list[str]) -> None:
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {mtype}")
        lines.extend(body)

    add_metric(
        "agentops_requests_total",
        "Total instrumented LLM/agent requests in window.",
        "gauge",
        [_line("agentops_requests_total", metrics.total_requests)],
    )
    add_metric(
        "agentops_errors_total",
        "Total errored requests in window.",
        "gauge",
        [_line("agentops_errors_total", metrics.total_errors)],
    )
    add_metric(
        "agentops_error_rate",
        "Error rate (0..1) in window.",
        "gauge",
        [_line("agentops_error_rate", metrics.error_rate)],
    )
    add_metric(
        "agentops_tokens_total",
        "Total tokens (prompt+completion) in window.",
        "gauge",
        [_line("agentops_tokens_total", metrics.total_tokens)],
    )
    add_metric(
        "agentops_cost_usd_total",
        "Total estimated spend in USD in window.",
        "gauge",
        [_line("agentops_cost_usd_total", metrics.total_cost_usd)],
    )
    add_metric(
        "agentops_latency_ms",
        "Latency distribution in milliseconds.",
        "gauge",
        [
            _line("agentops_latency_ms", metrics.latency.p50_ms, {"quantile": "0.5"}),
            _line("agentops_latency_ms", metrics.latency.p95_ms, {"quantile": "0.95"}),
            _line("agentops_latency_ms", metrics.latency.p99_ms, {"quantile": "0.99"}),
        ],
    )

    # Per-model cost — the line item that answers "what is burning my budget?".
    if metrics.by_model:
        lines.append("# HELP agentops_model_cost_usd Spend per model in window.")
        lines.append("# TYPE agentops_model_cost_usd gauge")
        for model, stats in metrics.by_model.items():
            lines.append(
                _line("agentops_model_cost_usd", stats.get("cost_usd", 0.0), {"model": model})
            )

    return "\n".join(lines) + "\n"
