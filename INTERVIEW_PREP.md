# Interview Prep

## 30-second explanation

"AgentOps Monitor is a self-hosted observability and cost-control backend for LLM apps. You wrap an LLM call and it records a trace span — latency, tokens, cost, errors — then aggregates p95/p99 latency and spend, raises alerts, and can block a call before it busts the budget. FastAPI + Prometheus + a Streamlit dashboard, fully offline with a mock LLM, 44 tests."

## 2-minute explanation

"The problem is that teams ship LLM features and then can't see cost or latency until something breaks or the invoice arrives. Hosted tools exist but they're SaaS — paid, and your prompts leave your network, which regulated buyers can't accept.

So I built the self-hosted version. The core abstraction is a **span**: one instrumented unit of work — an LLM call, an agent step, a tool call. A `Tracer` opens a span as a context manager; on exit it measures latency, computes cost from a pricing table, and captures status or errors. Spans nest via `contextvars`, so a multi-step agent becomes a trace tree sharing one trace_id, with no manual id-passing.

Spans land in an **append-only JSONL store** mirrored by an in-memory index — durable and crash-safe, but fast to query and aggregate. The **aggregator** computes p50/p95/p99 latency with hand-written, unit-tested percentiles, plus spend and error rate grouped by model and provider.

On top of that are two control surfaces: a **reactive alert engine** (budget, latency-SLO on p95, error-rate spike, volume-gated) and a **proactive budget guardrail** — a circuit breaker that denies a call which would exceed the daily budget before the money is spent.

It's all served by a **FastAPI** app with ingest/query/metrics/alerts/guardrail routes, a Prometheus `/metrics` endpoint, and separate liveness/readiness probes. There's a Streamlit dashboard, Docker, and a provider-switching layer that makes Groq or Featherless a one-env-var change, with automatic mock fallback so a demo never hard-fails. 44 tests, runs with zero keys."

## 5 technical Q&A

**Q1. Why an append-only JSONL log instead of a database?**
"For a self-host, fast-build story it's the right trade-off: zero infra, crash-safe appends (a partial last line is skipped on load, not fatal), trivially greppable and streamable, and it replays into memory in milliseconds at demo scale. I hid it behind a narrow `TraceStore` interface — `add`, `query`, `count`, `clear` — so a SQLite or Postgres backend can replace it without changing any caller. The honest limitation is that in-memory aggregation is O(n) per query, which is fine to ~10^5 spans but not sustained production volume; that's the documented next step."

**Q2. How do nested agent spans get linked without passing ids around?**
"A `contextvars.ContextVar` holds the currently-open span. When `Tracer.span()` opens a new span, it reads that var: if a parent exists, the child inherits the parent's `trace_id` and sets `parent_id` to the parent's id; then it sets itself as current for the duration of the `with` block and resets on exit. `contextvars` (not thread-locals) means it also behaves correctly across async tasks. The result is a proper parent/child trace tree with zero boilerplate for the caller."

**Q3. How are the latency percentiles computed, and why not just use numpy?**
"Linear-interpolation percentile — the same method numpy uses by default: sort, compute the fractional rank `(p/100)*(n-1)`, and interpolate between the two nearest samples. I implemented it by hand for two reasons: it drops a heavy dependency, and a reviewer can verify the latency numbers without trusting a black box. It's unit-tested against known inputs, including the empty-list and single-element edge cases."

**Q4. Guardrail vs. alert — why both, and why a hard deny?**
"An alert is reactive: it tells you the budget blew *after* the money is gone. The guardrail is proactive: before a call, `check_guardrail` adds the projected cost to today's spend and denies it if that would exceed the budget — a circuit breaker. I chose a hard deny because it's the easiest behavior to reason about and demo. In production you'd want a soft mode too: downgrade to a cheaper model or degrade gracefully instead of failing the request. That's on the roadmap, and the interface already returns a structured decision so the caller can choose."

**Q5. How do you keep it from breaking on bad conference wifi, and how is it tested end-to-end?**
"Two things. First, the default provider is a deterministic mock — same input, same output, no network, no keys — so the whole system runs offline. If you do wire a real provider and it throws (no key, rate limit, network), `InstrumentedLLM` catches it, falls back to the mock, and tags the span `fallback=true`, so the trace stays honest and the demo continues. Second, the FastAPI app is built by a factory, `create_app(store, settings)`, so tests inject an isolated temp store and tight thresholds and exercise the real routes through `TestClient` — health, ingest (single + batch), query filters, metrics, alerts firing on budget, guardrail allow/deny, and the Prometheus output. 44 tests total."

## Likely curveballs (quick answers)

- **"What about concurrency?"** Writes are guarded by a `threading.Lock`; the store is process-local. For multi-process you'd move to a shared DB backend behind the same interface, or a queue + writer.
- **"PII in prompts?"** Not stored by default — I record token counts and metadata, not prompt text. Redaction-at-ingest is on the roadmap.
- **"How accurate is the cost?"** Cost = tokens × per-model rate from an editable table; rates are clearly labeled illustrative. With a real provider I record exact usage it returns. The *mechanism* is production-correct; the *numbers* need a real price sheet.
- **"Why not OpenTelemetry?"** The span model maps cleanly onto OTel; an OTLP exporter is the planned integration so traces flow into existing APM. I built a focused core first to keep it readable.
