"""Run a small instrumented agent so the monitor has live, nested traces.

This demonstrates the headline workflow: a multi-step agent whose every step
(plan -> retrieve -> generate) is wrapped in a span. The spans share one
trace_id and nest under a parent ``agent.run`` span, exactly like a real
LangGraph/agent loop would. Before each model call we consult the budget
guardrail — the same circuit-breaker an enterprise would put in front of spend.

Runs fully offline with the deterministic mock provider (no API keys).

Usage:
    python scripts/run_demo_agent.py "Summarize today's support tickets"
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from agentops.alerts import check_guardrail  # noqa: E402
from agentops.config import Settings  # noqa: E402
from agentops.instrument import Tracer  # noqa: E402
from agentops.pricing import cost_usd, estimate_tokens  # noqa: E402
from agentops.providers import InstrumentedLLM  # noqa: E402
from agentops.store import TraceStore  # noqa: E402


def run_agent(goal: str) -> str:
    settings = Settings.from_env()
    store = TraceStore(settings.data_path)
    tracer = Tracer(store)
    llm = InstrumentedLLM(settings, tracer)

    # Parent span: the whole agent run. Child LLM/tool spans nest under it.
    with tracer.span("agent.run", kind="agent", provider="mock", model="mock-1") as run:
        run.set_metadata(goal=goal)

        # Step 1 — plan.
        with tracer.span("agent.plan", kind="agent", provider="mock", model="mock-1"):
            plan_prompt = f"Break this goal into 2 steps: {goal}"
            # Guardrail: would this call bust today's budget?
            current = round(sum(s.cost_usd for s in store.query(since_seconds=86_400)), 6)
            projected = cost_usd("mock-1", estimate_tokens(plan_prompt), 80)
            decision = check_guardrail(current, projected, settings)
            if not decision.allow:
                run.set_tag("blocked_by_guardrail", "true")
                return f"[guardrail] {decision.reason}"
            plan = llm.complete(plan_prompt, tags={"step": "plan"})

        # Step 2 — retrieve (simulated tool call).
        with tracer.span("tool.search", kind="tool", provider="mock", model="mock-1") as tool:
            tool.set_usage(prompt_tokens=estimate_tokens(goal), completion_tokens=40)
            tool.set_metadata(hits=3)

        # Step 3 — generate the final answer.
        answer = llm.complete(
            f"Using the plan, answer the goal concisely: {goal}",
            tags={"step": "generate"},
        )

    return answer.text


def main() -> None:
    goal = " ".join(sys.argv[1:]) or "Summarize today's customer support tickets"
    print(f"Goal: {goal}\n")
    result = run_agent(goal)
    print("Agent result:\n" + result)
    print(
        "\nTraces written. View them with the dashboard "
        "(`streamlit run app/dashboard.py`) or the API (`GET /v1/traces`)."
    )


if __name__ == "__main__":
    main()
