"""AgentOps Monitor — self-hosted LLM observability & cost guardrails.

A tiny, dependency-light backend that sits in front of any LLM call and records
latency, token usage, cost, and errors as structured trace spans. It then exposes
aggregated metrics (p50/p95/p99 latency, spend, error rate), Prometheus metrics,
and a rule-based alerting/guardrail engine over a FastAPI service.

Designed to run fully offline with a deterministic mock LLM and zero API keys.
Real providers (Groq, Featherless) are optional and free-tier friendly.
"""

from .models import Span, SpanInput, Metrics, Alert
from .store import TraceStore
from .instrument import Tracer, observe
from .providers import InstrumentedLLM

__version__ = "0.1.0"

__all__ = [
    "Span",
    "SpanInput",
    "Metrics",
    "Alert",
    "TraceStore",
    "Tracer",
    "observe",
    "InstrumentedLLM",
    "__version__",
]
