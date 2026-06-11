# AgentOps Monitor — Self-Hosted LLM Observability & Cost Guardrails

> Drop-in observability for any LLM app or agent: per-request **latency, tokens, cost, and errors** captured as structured traces, exposed through a **FastAPI** service, a **Prometheus** scrape endpoint, a **Streamlit** dashboard, and a rule-based **alerting + budget-guardrail** engine. Runs **100% offline** with a deterministic mock LLM and **zero API keys**.

[![tests](https://img.shields.io/badge/tests-44%20passing-brightgreen)](#testing)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](#tech-stack)
[![license](https://img.shields.io/badge/license-MIT-black)](LICENSE)
[![track](https://img.shields.io/badge/Buildathon-MLOps%2FDeployment-orange)](#track-alignment)

---

## The problem

Teams ship an LLM feature, then fly blind. Nobody can answer the questions that decide whether the feature survives contact with production:

- **What does each request cost, and what's burning the budget?** Token spend is invisible until the monthly invoice.
- **How slow is the p95/p99?** A good average hides the tail that times out a call-center IVR.
- **What's the error rate, and is it spiking right now?**
- **Can we stop spend *before* it blows the budget**, instead of finding out after?

Hosted tools (LangSmith, Langfuse, Helicone) answer some of this — but they're SaaS, often paid, and they mean shipping your prompts and customer data to a third party. Regulated buyers (healthcare, fintech, enterprise contact centers) frequently can't or won't.

## What this is

**AgentOps Monitor** is a small, self-hostable backend that sits in front of any LLM call and turns it into observability data you own. Swap your raw client for `InstrumentedLLM`, or wrap any step in a `tracer.span(...)`, and you immediately get:

- a durable, append-only **trace log** (latency, tokens, cost, status, errors, tags, nested agent spans);
- **aggregated metrics** (p50/p95/p99 latency, spend, error rate, by-model/by-provider);
- a **Prometheus `/metrics` endpoint** so it plugs into the standard Grafana stack;
- **alerts** (budget exceeded, latency-SLO breach, error-rate spike); and
- a **pre-request budget guardrail** — a circuit breaker that blocks a call which would bust the daily budget.

## Who it's for

Any team running LLMs in production who needs cost/latency/reliability visibility without sending data to a SaaS vendor: **enterprise contact centers** (Tech Mahindra, CVS, Walmart), **Copilot-style assistants** (Microsoft Dynamics 365), and **cost-sensitive backends** (Kikoff, Featherless customers) where per-token spend and tail latency are first-class concerns.

## Why this is not a toy

- **Real systems design**: durable append-only log + in-memory query index, the same layering production observability backends use.
- **Hand-rolled, auditable percentiles** — a reviewer can verify the p95/p99 maths without trusting a library.
- **Proactive guardrails, not just dashboards**: the budget circuit-breaker prevents spend, it doesn't just report it after the fact.
- **Production-ops surface**: liveness *and* readiness probes, Prometheus exposition, Docker + compose, graceful provider fallback, structured config — the "deployment quality" judges grade on.
- **44 passing tests** covering pricing, storage/persistence, aggregation, alerts, instrumentation (including nested spans + error capture), provider fallback, and every API route.
- **Offline-first and free**: deterministic mock LLM + local cost model means it runs with no keys and never breaks on bad conference wifi.

## AI + backend concepts demonstrated

| Concept | Where |
| --- | --- |
| LLM observability / tracing (spans, trace trees) | `instrument.py`, `models.py` |
| Token accounting + cost modeling | `pricing.py` |
| Nested agent-trace context propagation (`contextvars`) | `instrument.py` |
| Metric aggregation + percentile math | `aggregator.py` |
| SLO / budget / error-rate alerting rules | `alerts.py` |
| Cost guardrail / circuit breaker | `alerts.py`, `api.py` |
| Provider abstraction + graceful fallback | `providers.py` |
| FastAPI service design, health/readiness probes | `api.py` |
| Prometheus exposition format | `prometheus.py` |
| Test-driven backend (factory + dependency injection) | `tests/` |

## Architecture

```mermaid
flowchart LR
    subgraph APP["Your AI app / agent"]
        STEP[LLM call or agent step]
    end

    STEP -->|wrapped by| SDK["InstrumentedLLM + Tracer<br/>span() / @observe"]
    SDK -->|writes Span| STORE[("TraceStore<br/>append-only JSONL")]
    SDK -. pre-request .-> GUARD{{"Budget guardrail<br/>allow / deny"}}
    GUARD -. decision .-> SDK

    STORE --> AGG["Aggregator<br/>p50 p95 p99 · spend · error rate"]
    AGG --> ALERTS["Alert engine<br/>budget · latency SLO · error spike"]

    AGG --> API[["FastAPI service"]]
    ALERTS --> API
    API -->|/v1/metrics /v1/traces /v1/alerts| DASH["Streamlit dashboard"]
    API -->|/metrics| PROM[("Prometheus / Grafana")]
    API -->|/health /healthz| K8S["Liveness / readiness probes"]
```

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for the data flow, design decisions, and trade-offs.

## Features

- **Instrumentation SDK** — `tracer.span(...)` context manager + `@observe` decorator; auto latency, auto cost, nested spans, error capture.
- **Instrumented LLM client** — provider switching across `mock` / `groq` / `featherless` with automatic mock fallback.
- **Trace store** — append-only JSONL (durable, greppable, replayable) with an in-memory query index.
- **Metrics** — requests, error rate, tokens, spend, p50/p95/p99/max latency, grouped by model and provider.
- **Alerting** — budget warning/critical, latency-SLO breach (on p95), error-rate spike (volume-gated).
- **Budget guardrail** — pre-request circuit breaker that denies calls which would exceed the daily budget.
- **FastAPI API** — ingest, query, metrics, alerts, guardrail, Prometheus, health/readiness.
- **Streamlit dashboard** — KPIs, spend-over-time, latency percentiles, cost-by-model, active alerts, recent traces.
- **Ops** — Dockerfile + docker-compose, Makefile, `.env.example` (everything optional), 44 tests.

## Tech stack

Python 3.10+ · FastAPI · Pydantic v2 · Uvicorn · Streamlit · pandas · pytest · Docker. Optional: `openai` client for Groq/Featherless. No database required (JSONL store); ChromaDB/Postgres are intentionally *not* needed.

## Quickstart

```bash
# 1. Install (core only — runs fully offline, no keys)
pip install -r requirements.txt

# 2. Generate realistic sample traces (~220 spans over the last 24h)
python scripts/seed_traces.py --reset --count 220

# 3a. Run the API
uvicorn agentops.api:app --reload --app-dir src
#    open http://127.0.0.1:8000/docs

# 3b. ...or the dashboard
streamlit run app/dashboard.py
```

> No environment variables are needed. To try a real free-tier provider, copy `.env.example` to `.env`, set `AGENTOPS_PROVIDER=groq` and `GROQ_API_KEY=...`, and `pip install -r requirements-optional.txt`.

## Usage

**Instrument your own code in two lines:**

```python
from agentops.instrument import Tracer
from agentops.store import TraceStore

tracer = Tracer(TraceStore("data/traces.jsonl"))

with tracer.span("llm.chat", provider="groq", model="llama-3.1-8b-instant") as s:
    response = my_llm_call(prompt)
    s.set_usage(prompt_tokens=120, completion_tokens=80)   # cost auto-computed
```

**Or swap your client for the instrumented one (observability for free):**

```python
from agentops.config import Settings
from agentops.providers import InstrumentedLLM

llm = InstrumentedLLM(Settings.from_env(), tracer)
answer = llm.complete("Summarize today's support tickets")   # span recorded automatically
```

**Query the API:**

```bash
curl localhost:8000/v1/metrics | jq         # aggregated p95, spend, error rate
curl localhost:8000/v1/alerts | jq          # active alerts
curl -X POST localhost:8000/v1/guardrail/check \
     -H 'content-type: application/json' \
     -d '{"model":"gpt-4o","prompt_tokens":500000,"completion_tokens":500000}'
curl localhost:8000/metrics                 # Prometheus exposition
```

Run a live, fully-offline instrumented agent that emits nested traces:

```bash
python scripts/run_demo_agent.py "Summarize today's CVS call-center tickets"
```

## Testing

```bash
pytest                 # 44 tests
```

Coverage spans pricing math, store persistence/replay + filters, percentile correctness, alert thresholds, guardrail allow/deny, span nesting + error capture, provider fallback, and every API route (via `TestClient` against an isolated store).

## Track alignment

Primary: **(G) MLOps / Deployment** — observability, cost governance, SLOs, Prometheus, health/readiness probes, Docker, CI-ready tests. Secondary: **(A) Agent Orchestration** — instruments multi-step agent runs as nested trace trees with a per-call budget guardrail. Buildathon Dallas grades on *execution, architecture, product thinking, deployment quality, and real-world usability* — this project targets all five. See **[BUILDATHON_ALIGNMENT.md](BUILDATHON_ALIGNMENT.md)**.

## Who/what it targets

Judges and sponsors where reliability, cost, and self-hosting matter: **Microsoft** (Copilot orchestration reliability/grounding), **Tech Mahindra** (enterprise contact-center rollout + governance), **Walmart / CVS Health** (scale, reliability, cost), **Featherless AI** (provider integration + spend tracking), **Kikoff** (reliable fintech backend). Details and tailored talking points in **[RECRUITER_PITCH.md](RECRUITER_PITCH.md)** and **[BUILDATHON_ALIGNMENT.md](BUILDATHON_ALIGNMENT.md)**.

## Recruiter pitch (30 sec)

> Most teams ship LLM features blind to cost and latency. AgentOps Monitor is a self-hosted observability backend — you wrap your LLM call and instantly get traces, p95/p99 latency, per-model spend, error-rate alerts, and a budget circuit-breaker that blocks a request *before* it busts the budget. It exposes a Prometheus endpoint and Streamlit dashboard, ships with Docker and 44 tests, and runs fully offline with a mock LLM so there are no keys and nothing to leak. It's the production-ops layer that makes an AI feature safe to run at enterprise scale.

## Roadmap

- OpenTelemetry exporter (OTLP) so traces flow into existing APM stacks.
- SQLite/Postgres store backend behind the same `TraceStore` interface for high volume.
- Per-tenant budgets + model-downgrade guardrail (soft mode: fall back to a cheaper model instead of hard-deny).
- Webhook/Slack alert sink and a `/v1/traces/{trace_id}` waterfall view.
- Token-bucket rate limiting and prompt/PII redaction at ingest.

## License

MIT © Aady (Adi Vamshi Sai Maddirala). See [LICENSE](LICENSE).
