# Architecture

AgentOps Monitor is intentionally small enough to read in one sitting, but layered
the way a real observability backend is: **capture → durable log → query/aggregate
→ serve → alert/guard.**

## Data flow

```mermaid
flowchart TD
    A["App / agent makes an LLM call"] --> B["Tracer.span(...) opens a Span<br/>(contextvars links parent + trace_id)"]
    B --> C["Work runs; caller sets token usage / tags"]
    C --> D["On exit: latency measured, cost computed,<br/>status/error captured"]
    D --> E[("TraceStore.add_span<br/>append-only JSONL + in-memory mirror")]
    E --> F["Aggregator.aggregate(spans)"]
    F --> G["Metrics: p50/p95/p99, spend,<br/>error rate, by model/provider"]
    G --> H["Alert engine: budget / latency SLO / error spike"]
    G --> I["FastAPI: /v1/metrics, /v1/traces, /metrics"]
    H --> I
    I --> J["Streamlit dashboard / Prometheus / curl"]
    K["Before a call: guardrail check"] -. allow/deny .-> A
```

## Components

| Module | Responsibility | Key design choice |
| --- | --- | --- |
| `models.py` | Pydantic v2 schema: `Span`, `SpanInput`, `Metrics`, `Alert`, `GuardrailDecision` | `SpanInput` is the loose ingest shape; `Span` is the finalized, persisted record. Server derives latency/cost so clients can't lie about money. |
| `pricing.py` | Cost model (USD per 1M tokens, input/output split) | Editable table + safe default so unknown models are never silently free. Prices are clearly labeled illustrative. |
| `store.py` | Durable storage + queries | **Append-only JSONL** (crash-safe, greppable, streamable) mirrored by an **in-memory list** for fast aggregation. Replays the file on startup; idempotent by span id. `threading.Lock` guards writes. |
| `aggregator.py` | Turn spans into metrics | Hand-written linear-interpolation **percentiles** (no numpy) so latency numbers are auditable; group-by model/provider. |
| `alerts.py` | Reactive alerts + proactive guardrail | Alerts evaluate `Metrics` vs thresholds. Guardrail is a **pre-request circuit breaker** that denies a call which would exceed the daily budget. |
| `instrument.py` | The developer-facing SDK | `Tracer.span()` context manager + `@observe` decorator. **`contextvars`** stack auto-links nested spans into a trace tree. Exceptions are recorded as error spans and **re-raised** — instrumentation never hides bugs. |
| `providers.py` | Provider switching + instrumentation | `InstrumentedLLM` records a span per call. `mock` is deterministic/offline; `groq`/`featherless` are OpenAI-compatible and optional. **Graceful fallback** to mock on any provider error, tagged `fallback=true`. |
| `prometheus.py` | Prometheus exposition rendering | Emits the text format by hand (no client lib) — fewer deps, and shows understanding of the format. |
| `api.py` | FastAPI service | **App factory** (`create_app(store, settings)`) enables dependency injection for tests. Liveness (`/health`) vs readiness (`/healthz`) are separate, as Kubernetes expects. |

## Key design decisions & trade-offs

**Append-only JSONL instead of a database.** For a 32-hour build and a self-host story, a JSONL log is the right call: zero infra, crash-safe appends, trivially inspectable, and it replays into memory in milliseconds at demo scale. The `TraceStore` interface is deliberately narrow (`add`, `query`, `count`, `clear`) so a SQLite/Postgres backend can be swapped behind it later without touching callers. **Trade-off:** in-memory aggregation is O(n) per query, fine up to ~10^5 spans, not for sustained production volume — the roadmap notes the DB-backed path.

**Server-side cost & latency.** Clients send token counts; the server computes cost from the pricing table and latency from timestamps. This keeps the money math in one trusted place and means a buggy client can't under-report spend.

**`contextvars` for trace nesting.** Agents make calls inside calls. A `contextvars`-based current-span stack lets a child span find its parent and `trace_id` automatically, so callers never thread ids by hand and the parent/child tree "just works" — including across async boundaries.

**Guardrail as a circuit breaker, not just an alert.** Dashboards tell you the budget blew *after* the money is gone. The pre-request guardrail (`check_guardrail`) refuses the call beforehand. We chose a **hard deny** for clarity; the roadmap adds a soft mode (downgrade to a cheaper model) for production.

**Graceful provider fallback.** A hackathon demo on conference wifi must never hard-fail. If a real provider throws, `InstrumentedLLM` transparently falls back to the deterministic mock and tags the span, so the trace is honest and the demo continues.

**App factory for testability.** `create_app(store, settings)` lets tests inject an isolated temp store and tight thresholds, so the API is tested end-to-end via `TestClient` against real routes — not mocked internals.

## Request lifecycle (ingest → alert)

1. `POST /v1/traces` receives a `SpanInput` (or list).
2. `TraceStore._finalize` fills latency (explicit → from timestamps → 0), totals, and cost (`pricing.cost_usd`).
3. The `Span` is appended to JSONL and the in-memory mirror.
4. `GET /v1/metrics` queries spans in the window and `aggregate()`s them.
5. `GET /v1/alerts` runs `evaluate_alerts(metrics, settings)`.
6. `GET /metrics` renders the same metrics in Prometheus format for scraping.

## Failure modes handled

- Corrupt/partial JSONL line on load → skipped, not fatal.
- Unknown model → default price (never $0).
- Provider error / missing key / no network → mock fallback, tagged.
- Empty window → zeroed metrics, no division-by-zero.
- Readiness probe surfaces a degraded store instead of 200-ing blindly.
