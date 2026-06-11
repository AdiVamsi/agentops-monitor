# Screenshots & GIFs to capture

Recruiters skim. A few sharp visuals at the top of the README do more than any
paragraph. Capture these and reference them in the main README.

## Must-have (in priority order)

1. **`dashboard.png`** — the Streamlit dashboard with data loaded. Make sure the
   KPI row (requests, error rate, p95, spend, % budget), the spend-over-time line,
   and the cost-by-model bar are all visible. This is your hero image.
   - Setup: `python scripts/seed_traces.py --reset --count 400` then
     `streamlit run app/dashboard.py`.

2. **`alerts.png`** — the dashboard showing an **active alert** (red/orange banner).
   - Setup: seed a lot so spend crosses the budget:
     `python scripts/seed_traces.py --reset --count 1200` (or lower
     `AGENTOPS_DAILY_BUDGET_USD`), then reload the dashboard.

3. **`guardrail.gif`** — a 5–8s GIF of the budget circuit-breaker in action:
   run the curl `POST /v1/guardrail/check` with a huge request and show
   `"allow": false`. This is the "wow" moment.

4. **`swagger.png`** — the FastAPI `/docs` page showing all routes
   (ingest, traces, metrics, alerts, guardrail, health, healthz, metrics).

5. **`prometheus.png`** — terminal showing `curl localhost:8000/metrics` output
   (the `agentops_*` series). Signals "plugs into Grafana."

6. **`tests.png`** — terminal showing `pytest` → **44 passed**. Cheap credibility.

## Nice-to-have

- **`trace_tree.png`** — `python scripts/run_demo_agent.py "..."` then
  `curl "localhost:8000/v1/traces?trace_id=<id>"` to show nested spans sharing a
  trace_id (parent/child). Great for the agent-orchestration angle.
- **`architecture.png`** — render the Mermaid diagram from the README to an image.

## Tips

- Use a clean terminal theme and a readable font size (recruiters view on laptops/phones).
- For GIFs: keep them under ~8s and ~5MB so they load inline on GitHub.
- Put `dashboard.png` directly under the title in `README.md` with an alt text.
