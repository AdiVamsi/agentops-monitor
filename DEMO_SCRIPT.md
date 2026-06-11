# Demo Script

Two timed walkthroughs. Both run **offline, no keys**. Have two terminals + a browser ready.

Pre-flight (do this before you present):

```bash
pip install -r requirements.txt
python scripts/seed_traces.py --reset --count 220
```

---

## 30-second demo (the hook)

1. **Say:** "Most teams ship LLM features blind to cost and latency. This is the ops layer that fixes that — self-hosted, no SaaS, no keys."
2. **Show the dashboard** (`streamlit run app/dashboard.py`): point at the KPI row — *requests, error rate, p95 latency, spend, % of budget* — then the **spend-over-time** chart and **cost-by-model** bar.
3. **Trigger the guardrail** in the second terminal:
   ```bash
   curl -s -X POST localhost:8000/v1/guardrail/check \
     -H 'content-type: application/json' \
     -d '{"model":"gpt-4o","prompt_tokens":900000,"completion_tokens":900000}' | jq
   ```
   **Say:** "It blocked that call *before* spending the money — a budget circuit breaker, not just a chart."

---

## 2-minute demo (the depth)

**(0:00–0:20) Problem & positioning.**
"LangSmith/Langfuse are great but they're SaaS — paid and your prompts leave your network. Regulated buyers can't do that. AgentOps Monitor is the self-hosted, offline-first version: wrap your LLM call, own your data."

**(0:20–0:50) Instrumentation — the developer experience.**
Show the two-line integration in `README.md` / `scripts/run_demo_agent.py`:
```bash
python scripts/run_demo_agent.py "Summarize today's CVS call-center tickets"
```
"That's a 3-step agent — plan, retrieve, generate. Every step is a span; they nest under one trace via `contextvars`, so I get a full trace tree for free. Notice it consulted the budget guardrail *before* each model call."

**(0:50–1:25) The backend & metrics.**
Open `http://127.0.0.1:8000/docs`. Hit `GET /v1/metrics`:
"p50/p95/p99 latency, total spend, error rate, broken down by model and provider. The percentiles are hand-written and unit-tested — I can show you the math." Hit `GET /v1/alerts`: "Budget, latency-SLO, and error-rate rules. Volume-gated so three early errors don't page anyone."

**(1:25–1:50) Production-ops surface.**
Show `GET /metrics` (Prometheus text): "Standard exposition format — drops straight into Grafana." Show `/health` vs `/healthz`: "Separate liveness and readiness, the way Kubernetes wants them." Mention `docker compose up` and `pytest` → **44 passing tests**.

**(1:50–2:00) Close.**
"Offline, free, 44 tests, Docker-ready. It's the layer that makes an AI feature safe to run at enterprise scale — and it took infra I'd actually ship."

---

## If the wifi dies

Nothing to worry about — the default provider is the deterministic mock and all data is local. The demo is identical online or offline. If you wired a real provider and it errors mid-demo, the client falls back to mock automatically and tags the span `fallback=true` — point that out as a feature.

## Backup one-liners

```bash
# Prove the percentiles are real
pytest tests/test_aggregator.py -q

# Show spend climbing toward an alert
python scripts/seed_traces.py --count 600 && curl -s localhost:8000/v1/alerts | jq
```
