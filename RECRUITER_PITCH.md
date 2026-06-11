# Recruiter Pitch

## 30-second pitch

> Most teams ship LLM features blind to cost and latency. **AgentOps Monitor** is a self-hosted observability backend — you wrap your LLM call and instantly get traces, p50/p95/p99 latency, per-model spend, error-rate alerts, and a **budget circuit-breaker that blocks a request before it busts the budget**. It exposes a Prometheus endpoint and a Streamlit dashboard, ships with Docker and 44 passing tests, and runs **fully offline with a mock LLM** so there are no keys and nothing leaves your network. It's the production-ops layer that makes an AI feature safe to run at enterprise scale.

## 5 talking points

1. **I build the ops layer, not just the demo.** Anyone can call an LLM API. I built the part that keeps it alive in production: tracing, cost accounting, latency SLOs, alerting, and a pre-request budget guardrail. That's the difference between a prototype and something on-call can own.

2. **Real systems design in a small footprint.** Durable append-only JSONL log mirrored by an in-memory query index — the same capture/log/aggregate layering production observability tools use — behind a narrow `TraceStore` interface I can swap for Postgres without touching callers.

3. **I sweat reliability and correctness.** Hand-written, unit-tested percentiles (auditable, no library hand-waving); liveness vs readiness probes; graceful provider fallback so a demo never hard-fails; 44 tests covering persistence, aggregation, alerting, instrumentation, and every API route.

4. **Cost governance is a first-class feature.** The guardrail is a circuit breaker — it denies a call that would exceed the daily budget *before* the money is spent, not an after-the-fact dashboard. That's exactly the control enterprises ask for when they roll LLMs out at scale.

5. **Offline-first and provider-agnostic.** Deterministic mock LLM means zero keys and reproducible behavior; an OpenAI-compatible layer makes Groq or Featherless a one-env-var switch. No vendor lock-in, no data leaving the network — the self-host story regulated buyers need.

## Role-by-role framing

**Applied AI / LLM Engineer** — "I understand the full LLM lifecycle, including what happens *after* the prompt: token economics, tail latency, error budgets, and guardrails. I instrument agent runs as nested traces and turn them into the metrics an on-call engineer actually uses."

**Backend / Platform Engineer** — "This is a clean FastAPI service with an app-factory for DI, durable storage, Prometheus metrics, health/readiness probes, Docker, and a real test suite. I think in interfaces and failure modes, not happy paths."

**MLOps / Platform-for-AI Engineer** — "Observability, cost governance, and SLOs for LLM workloads, exposed in the standard Prometheus/Grafana format. I build the paved road that lets product teams ship models safely."

**Agent / Orchestration Engineer** — "I instrument multi-step agents as trace trees with `contextvars` context propagation, and put a per-call budget guardrail in the loop. I know agents fail in expensive, slow, non-deterministic ways — and I build the controls for that."

**Founding / early-stage engineer** — "I scoped, built, tested, documented, and Docker-packaged a production-quality service end-to-end, offline and free. I ship complete things, fast, and I make pragmatic infra trade-offs."

## Proof points to mention

- 44 passing tests (`pytest`), ~0.3s.
- Runs with zero API keys; never breaks on bad wifi (mock fallback).
- Prometheus `/metrics`, Docker + compose, separate liveness/readiness probes.
- Two-line integration: wrap a call or swap to `InstrumentedLLM`.
