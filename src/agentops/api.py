"""FastAPI service for AgentOps Monitor.

Endpoints
---------
GET  /                      service metadata
GET  /health                liveness probe (is the process up?)
GET  /healthz               readiness probe (can it serve + read its store?)
GET  /metrics               Prometheus exposition (scrape target)
POST /v1/traces             ingest one span or a batch
GET  /v1/traces             query recent spans (filters + limit)
GET  /v1/metrics            aggregated metrics for a time window
GET  /v1/alerts             alerts the current window triggers
POST /v1/guardrail/check    pre-request budget guardrail decision

The app is built by a factory so tests can inject a temporary store/settings,
which is the difference between a toy and something you can actually CI.
"""

from __future__ import annotations

from typing import Union

from fastapi import FastAPI, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from .aggregator import aggregate
from .alerts import check_guardrail, evaluate_alerts
from .config import Settings
from .models import GuardrailDecision, Metrics, Span, SpanInput
from .pricing import cost_usd
from .prometheus import render_prometheus
from .store import TraceStore
from . import __version__


class GuardrailRequest(BaseModel):
    """Body for the pre-request budget check."""

    model: str = "mock-1"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    window_seconds: int = 86_400  # default: today (24h rolling)


class IngestResponse(BaseModel):
    ingested: int
    spans: list[Span]


def create_app(store: TraceStore | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = store or TraceStore(settings.data_path)

    app = FastAPI(
        title="AgentOps Monitor",
        version=__version__,
        description="Self-hosted LLM observability, cost tracking, and guardrails.",
    )

    # Stash on app.state so other code/tests can reach them.
    app.state.store = store
    app.state.settings = settings

    @app.get("/")
    def root() -> dict:
        return {
            "service": "agentops-monitor",
            "version": __version__,
            "spans_stored": store.count(),
            "provider_default": settings.provider,
            "docs": "/docs",
        }

    @app.get("/health")
    def health() -> dict:
        """Liveness — cheap, always-on signal that the process is running."""
        return {"status": "ok"}

    @app.get("/healthz")
    def healthz() -> dict:
        """Readiness — confirms the store is reachable before taking traffic."""
        try:
            count = store.count()
            return {"status": "ready", "spans_stored": count}
        except Exception as exc:  # pragma: no cover - defensive
            return {"status": "degraded", "error": str(exc)}

    @app.post("/v1/traces", response_model=IngestResponse)
    def ingest(payload: Union[SpanInput, list[SpanInput]]) -> IngestResponse:
        """Ingest one span or a list. Cost/latency are computed server-side."""
        inputs = payload if isinstance(payload, list) else [payload]
        spans = store.add_many(inputs)
        return IngestResponse(ingested=len(spans), spans=spans)

    @app.get("/v1/traces", response_model=list[Span])
    def get_traces(
        since_seconds: float | None = Query(default=None),
        model: str | None = None,
        provider: str | None = None,
        status: str | None = None,
        trace_id: str | None = None,
        limit: int = Query(default=100, ge=1, le=10_000),
    ) -> list[Span]:
        return store.query(
            since_seconds=since_seconds,
            model=model,
            provider=provider,
            status=status,
            trace_id=trace_id,
            limit=limit,
        )

    @app.get("/v1/metrics", response_model=Metrics)
    def get_metrics(window_seconds: int | None = Query(default=None, ge=1)) -> Metrics:
        spans = store.query(since_seconds=window_seconds)
        return aggregate(spans, window_seconds=window_seconds)

    @app.get("/v1/alerts")
    def get_alerts(window_seconds: int = Query(default=86_400, ge=1)) -> dict:
        spans = store.query(since_seconds=window_seconds)
        metrics = aggregate(spans, window_seconds=window_seconds)
        alerts = evaluate_alerts(metrics, settings)
        return {
            "window_seconds": window_seconds,
            "alert_count": len(alerts),
            "alerts": [a.model_dump() for a in alerts],
        }

    @app.post("/v1/guardrail/check", response_model=GuardrailDecision)
    def guardrail(req: GuardrailRequest) -> GuardrailDecision:
        spans = store.query(since_seconds=req.window_seconds)
        current_spend = round(sum(s.cost_usd for s in spans), 6)
        projected = cost_usd(req.model, req.prompt_tokens, req.completion_tokens)
        return check_guardrail(current_spend, projected, settings)

    @app.get("/metrics", response_class=PlainTextResponse)
    def prometheus_metrics(window_seconds: int = Query(default=86_400, ge=1)) -> str:
        spans = store.query(since_seconds=window_seconds)
        metrics = aggregate(spans, window_seconds=window_seconds)
        return render_prometheus(metrics)

    return app


# Module-level app for ``uvicorn agentops.api:app``.
app = create_app()
