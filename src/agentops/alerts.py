"""Rule-based alerting and cost guardrails for AgentOps Monitor.

Two complementary jobs:

1. **Reactive alerts** — evaluate aggregated :class:`Metrics` against thresholds
   (budget, latency SLO, error rate) and emit :class:`Alert` objects. This is what
   a dashboard or a webhook fires on.
2. **Proactive guardrail** — *before* a request runs, decide whether it would push
   today's spend over budget. This is the "circuit breaker" pattern: stop the
   spend before it happens rather than alert after the money is gone.
"""

from __future__ import annotations

from .config import Settings
from .models import Alert, GuardrailDecision, Metrics


def evaluate_alerts(metrics: Metrics, settings: Settings) -> list[Alert]:
    """Return the list of alerts that the current metrics trigger."""
    alerts: list[Alert] = []

    # --- Budget --------------------------------------------------------
    spend = metrics.total_cost_usd
    budget = settings.daily_budget_usd
    if budget > 0:
        if spend >= budget:
            alerts.append(
                Alert(
                    rule="budget_exceeded",
                    severity="critical",
                    message=(
                        f"Spend ${spend:.4f} has reached/exceeded the daily budget "
                        f"of ${budget:.2f}."
                    ),
                    value=round(spend, 6),
                    threshold=budget,
                )
            )
        elif spend >= budget * settings.budget_warn_ratio:
            alerts.append(
                Alert(
                    rule="budget_exceeded",
                    severity="warning",
                    message=(
                        f"Spend ${spend:.4f} is at "
                        f"{spend / budget:.0%} of the ${budget:.2f} daily budget."
                    ),
                    value=round(spend, 6),
                    threshold=budget,
                )
            )

    # --- Latency SLO (evaluated on p95) --------------------------------
    p95 = metrics.latency.p95_ms
    slo = settings.latency_slo_ms
    if slo > 0 and p95 > slo:
        alerts.append(
            Alert(
                rule="latency_slo_breach",
                severity="warning",
                message=f"p95 latency {p95:.0f}ms exceeds the SLO of {slo:.0f}ms.",
                value=round(p95, 3),
                threshold=slo,
            )
        )

    # --- Error rate (only once we have enough volume to trust it) -------
    if metrics.total_requests >= settings.error_rate_min_volume:
        if metrics.error_rate > settings.error_rate_threshold:
            alerts.append(
                Alert(
                    rule="error_rate_spike",
                    severity="critical",
                    message=(
                        f"Error rate {metrics.error_rate:.1%} exceeds threshold "
                        f"{settings.error_rate_threshold:.1%} over "
                        f"{metrics.total_requests} requests."
                    ),
                    value=round(metrics.error_rate, 4),
                    threshold=settings.error_rate_threshold,
                )
            )

    return alerts


def check_guardrail(
    current_spend_usd: float,
    projected_call_cost_usd: float,
    settings: Settings,
) -> GuardrailDecision:
    """Pre-flight budget check. Deny the call if it would breach the daily budget.

    A real system would also offer a "soft" mode (warn but allow) or model
    downgrade; we keep a hard stop here because it is the easiest behaviour to
    reason about and demo.
    """
    budget = settings.daily_budget_usd
    projected_total = round(current_spend_usd + projected_call_cost_usd, 6)
    remaining = round(budget - current_spend_usd, 6)

    if budget <= 0:
        return GuardrailDecision(
            allow=True,
            reason="No budget configured; allowing.",
            projected_spend_usd=projected_total,
            budget_usd=budget,
            remaining_usd=remaining,
        )

    if projected_total > budget:
        return GuardrailDecision(
            allow=False,
            reason=(
                f"Blocked: projected spend ${projected_total:.4f} would exceed the "
                f"daily budget ${budget:.2f} (remaining ${max(remaining, 0):.4f})."
            ),
            projected_spend_usd=projected_total,
            budget_usd=budget,
            remaining_usd=remaining,
        )

    return GuardrailDecision(
        allow=True,
        reason=f"Allowed: projected spend ${projected_total:.4f} within budget.",
        projected_spend_usd=projected_total,
        budget_usd=budget,
        remaining_usd=remaining,
    )
