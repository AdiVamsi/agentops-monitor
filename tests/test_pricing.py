"""Tests for the cost model."""

from agentops.pricing import PRICING, cost_usd, estimate_tokens, price_for


def test_cost_uses_input_and_output_rates():
    # mock-1 = $0.05/M input, $0.10/M output.
    # 1,000,000 input + 1,000,000 output => 0.05 + 0.10 = 0.15.
    assert cost_usd("mock-1", 1_000_000, 1_000_000) == 0.15


def test_cost_is_zero_for_zero_tokens():
    assert cost_usd("mock-1", 0, 0) == 0.0


def test_unknown_model_uses_default_price_not_zero():
    cost = cost_usd("totally-made-up-model", 1_000_000, 0)
    assert cost > 0  # never silently free
    assert price_for("totally-made-up-model").input_per_m == price_for("nope").input_per_m


def test_negative_tokens_clamped():
    assert cost_usd("mock-1", -50, -50) == 0.0


def test_estimate_tokens_roughly_four_chars_each():
    assert estimate_tokens("") == 0
    assert estimate_tokens("a") == 1
    assert estimate_tokens("x" * 40) == 10


def test_known_models_present():
    for m in ["mock-1", "llama-3.1-8b-instant", "gpt-4o-mini"]:
        assert m in PRICING
