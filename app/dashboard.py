"""Streamlit dashboard for AgentOps Monitor.

A single-screen "is my LLM app healthy and on-budget?" view. It reads spans
directly from the local store (so it works fully offline, no server required),
aggregates them with the same code the API uses, and renders:

* top-line KPIs (requests, error rate, p95 latency, spend vs budget),
* spend over time and request volume,
* latency percentiles and cost-by-model,
* active alerts and a recent-traces table.

Run with:  streamlit run app/dashboard.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the ``src/`` package importable whether or not the project is pip-installed.
_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from agentops.aggregator import aggregate  # noqa: E402
from agentops.alerts import evaluate_alerts  # noqa: E402
from agentops.config import Settings  # noqa: E402
from agentops.store import TraceStore  # noqa: E402

st.set_page_config(page_title="AgentOps Monitor", page_icon="📊", layout="wide")

settings = Settings.from_env()
store = TraceStore(settings.data_path)

st.title("📊 AgentOps Monitor")
st.caption("Self-hosted LLM observability · cost guardrails · latency SLOs — runs offline")

# --- Controls -----------------------------------------------------------
col_a, col_b = st.columns([1, 3])
with col_a:
    window_label = st.selectbox(
        "Time window",
        ["Last 1h", "Last 24h", "Last 7d", "All time"],
        index=1,
    )
window_map = {"Last 1h": 3600, "Last 24h": 86_400, "Last 7d": 604_800, "All time": None}
window_seconds = window_map[window_label]

spans = store.query(since_seconds=window_seconds)
metrics = aggregate(spans, window_seconds=window_seconds)
alerts = evaluate_alerts(metrics, settings)

if not spans:
    st.info(
        "No traces yet. Generate some with:  "
        "`python scripts/seed_traces.py`  or  `python scripts/run_demo_agent.py`"
    )
    st.stop()

# --- KPIs ---------------------------------------------------------------
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Requests", f"{metrics.total_requests:,}")
k2.metric("Error rate", f"{metrics.error_rate:.1%}")
k3.metric("p95 latency", f"{metrics.latency.p95_ms:,.0f} ms")
k4.metric("Spend", f"${metrics.total_cost_usd:,.4f}")
budget = settings.daily_budget_usd
pct = (metrics.total_cost_usd / budget * 100) if budget else 0
k5.metric("Budget used", f"{pct:.0f}%", help=f"Daily budget ${budget:.2f}")

# --- Alerts -------------------------------------------------------------
if alerts:
    st.subheader("🚨 Active alerts")
    for a in alerts:
        icon = {"critical": "🔴", "warning": "🟠", "info": "🔵"}.get(a.severity, "⚪")
        st.error(f"{icon} **{a.rule}** — {a.message}") if a.severity == "critical" else st.warning(
            f"{icon} **{a.rule}** — {a.message}"
        )
else:
    st.success("✅ No active alerts — within budget, latency, and error thresholds.")

# --- Build a dataframe for charts --------------------------------------
df = pd.DataFrame([s.model_dump() for s in spans])
df["dt"] = pd.to_datetime(df["end_time"], unit="s")
df = df.sort_values("dt")

left, right = st.columns(2)

with left:
    st.subheader("Spend over time")
    bucket = "1min" if (window_seconds or 999999) <= 3600 else "1h"
    spend_ts = df.set_index("dt")["cost_usd"].resample(bucket).sum().cumsum()
    st.line_chart(spend_ts, height=240)

    st.subheader("Cost by model")
    by_model = (
        df.groupby("model")["cost_usd"].sum().sort_values(ascending=False)
    )
    st.bar_chart(by_model, height=240)

with right:
    st.subheader("Request volume")
    vol = df.set_index("dt")["id"].resample(bucket).count()
    st.bar_chart(vol, height=240)

    st.subheader("Latency percentiles (ms)")
    lat = pd.Series(
        {
            "p50": metrics.latency.p50_ms,
            "p95": metrics.latency.p95_ms,
            "p99": metrics.latency.p99_ms,
            "max": metrics.latency.max_ms,
        }
    )
    st.bar_chart(lat, height=240)

# --- Recent traces ------------------------------------------------------
st.subheader("Recent traces")
cols = [
    "ts",
    "name",
    "kind",
    "provider",
    "model",
    "latency_ms",
    "total_tokens",
    "cost_usd",
    "status",
]
st.dataframe(df.sort_values("dt", ascending=False)[cols].head(50), use_container_width=True)

st.caption(
    "Prices are illustrative defaults (see src/agentops/pricing.py). "
    "Real provider usage is recorded exactly when available."
)
