"""Seed the trace store with realistic synthetic spans for a demo.

Generates a spread of LLM calls across several models/providers over the last
24 hours, with a believable latency distribution and a small error rate, so the
dashboard, metrics, and alerts all have something to show — fully offline.

Usage:
    python scripts/seed_traces.py                 # add ~200 spans to data/traces.jsonl
    python scripts/seed_traces.py --count 500 --reset
    python scripts/seed_traces.py --out data/sample_traces.jsonl --reset --count 200
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from agentops.models import SpanInput  # noqa: E402
from agentops.store import TraceStore  # noqa: E402

# (model, provider, base_latency_ms, jitter_ms, error_prob)
PROFILES = [
    ("mock-1", "mock", 180, 120, 0.02),
    ("mock-fast", "mock", 90, 60, 0.01),
    ("mock-pro", "mock", 900, 700, 0.05),
    ("llama-3.1-8b-instant", "groq", 220, 160, 0.03),
    ("gpt-4o-mini", "openai", 650, 400, 0.04),
]

NAMES = ["llm.chat", "agent.plan", "agent.act", "tool.search", "retrieval.query"]
KINDS = {
    "llm.chat": "llm",
    "agent.plan": "agent",
    "agent.act": "agent",
    "tool.search": "tool",
    "retrieval.query": "retrieval",
}


def make_spans(count: int, seed: int = 7) -> list[SpanInput]:
    rng = random.Random(seed)
    now = time.time()
    spans: list[SpanInput] = []
    for _ in range(count):
        model, provider, base, jitter, err_p = rng.choice(PROFILES)
        name = rng.choice(NAMES)
        # Spread end times across the last 24h, weighted toward "now".
        age = (rng.random() ** 1.5) * 86_400
        end = now - age
        # Latency: base + positive jitter, with an occasional slow tail.
        latency = max(20.0, rng.gauss(base, jitter))
        if rng.random() < 0.05:
            latency *= rng.uniform(2.0, 4.0)  # slow tail -> drives p99
        start = end - latency / 1000.0
        is_error = rng.random() < err_p
        prompt_tokens = rng.randint(80, 1200)
        completion_tokens = 0 if is_error else rng.randint(20, 600)
        spans.append(
            SpanInput(
                name=name,
                kind=KINDS[name],
                provider=provider,
                model=model,
                start_time=start,
                end_time=end,
                latency_ms=round(latency, 3),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                status="error" if is_error else "ok",
                error="UpstreamTimeout: provider 504" if is_error else None,
                tags={"env": "demo"},
            )
        )
    return spans


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic trace spans.")
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--out", type=str, default="data/traces.jsonl")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--reset", action="store_true", help="Clear the file first.")
    args = parser.parse_args()

    store = TraceStore(args.out)
    if args.reset:
        store.clear()

    spans = make_spans(args.count, seed=args.seed)
    store.add_many(spans)
    total = store.count()
    spend = round(sum(s.cost_usd for s in store.all()), 6)
    print(
        f"Seeded {len(spans)} spans into {args.out} "
        f"(total now {total}, est. spend ${spend:.4f})."
    )


if __name__ == "__main__":
    main()
