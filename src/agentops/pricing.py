"""Cost model for AgentOps Monitor.

Cost is computed from a small, editable pricing table expressed in USD per
1,000,000 tokens, split into input (prompt) and output (completion) rates. These
numbers are ILLUSTRATIVE defaults so the demo produces realistic-looking spend
offline — always confirm against a provider's current price sheet before relying
on them in production. The table is intentionally easy to extend.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Price:
    """Price per 1,000,000 tokens, in USD."""

    input_per_m: float
    output_per_m: float


# Illustrative price sheet (USD per 1M tokens). Open-weight models served by
# Featherless/Groq are cheap or flat-rate; we approximate a per-token equivalent
# so cost charts are meaningful in the demo. The "mock" rows let the offline
# demo show non-zero spend without any real API.
PRICING: dict[str, Price] = {
    # Offline mock models (used by the deterministic demo provider).
    "mock-1": Price(0.05, 0.10),
    "mock-fast": Price(0.02, 0.04),
    "mock-pro": Price(0.50, 1.50),
    # Groq (free tier) — open models, approximate equivalents.
    "llama-3.1-8b-instant": Price(0.05, 0.08),
    "llama-3.3-70b-versatile": Price(0.59, 0.79),
    # Featherless (sponsor) — flat-rate plan; per-token equivalents for charts.
    "mistralai/Mistral-7B-Instruct-v0.3": Price(0.10, 0.10),
    "qwen/Qwen2.5-7B-Instruct": Price(0.10, 0.10),
    # A couple of well-known hosted models for comparison views.
    "gpt-4o-mini": Price(0.15, 0.60),
    "gpt-4o": Price(2.50, 10.00),
}

# Used when a model is unknown so cost is never silently zero.
DEFAULT_PRICE = Price(0.20, 0.60)


def price_for(model: str) -> Price:
    """Return the price entry for a model, falling back to a safe default."""
    return PRICING.get(model, DEFAULT_PRICE)


def cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Compute the USD cost of a single call.

    Cost = input_tokens/1e6 * input_rate + output_tokens/1e6 * output_rate.
    Rounded to 6 decimals because per-call costs are often fractions of a cent.
    """
    p = price_for(model)
    total = (
        (max(prompt_tokens, 0) / 1_000_000.0) * p.input_per_m
        + (max(completion_tokens, 0) / 1_000_000.0) * p.output_per_m
    )
    return round(total, 6)


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token) for offline/no-tokenizer paths.

    This is a deliberate approximation; real providers return exact usage which
    we always prefer when available.
    """
    if not text:
        return 0
    return max(1, len(text) // 4)
