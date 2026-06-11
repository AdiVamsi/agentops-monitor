"""Configuration for AgentOps Monitor.

Everything here is OPTIONAL and has a safe default, so the project runs fully
offline with zero environment variables. Real providers and alert thresholds can
be tuned through environment variables (see ``.env.example``) without touching code.

We use a Pydantic v2 model plus a ``from_env`` constructor instead of
``pydantic-settings`` to keep the dependency footprint tiny and the behaviour
obvious to a reader.
"""

from __future__ import annotations

import os
from pydantic import BaseModel, Field


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class Settings(BaseModel):
    """Runtime settings. All optional — defaults make the app boot with no setup."""

    # --- Storage ---------------------------------------------------------
    # Where trace spans are persisted (append-only JSONL). Relative to CWD.
    data_path: str = Field(default="data/traces.jsonl")

    # --- LLM provider (the demo client only; the monitor itself is provider-agnostic)
    # One of: "mock" (default, offline), "groq", "featherless".
    provider: str = Field(default="mock")
    groq_api_key: str | None = Field(default=None)
    featherless_api_key: str | None = Field(default=None)
    groq_model: str = Field(default="llama-3.1-8b-instant")
    featherless_model: str = Field(default="mistralai/Mistral-7B-Instruct-v0.3")

    # --- Alerting / guardrail thresholds --------------------------------
    # Daily spend ceiling in USD. The guardrail blocks a request that would
    # push projected spend over this number; the alert engine warns near it.
    daily_budget_usd: float = Field(default=5.0)
    # Latency SLO in milliseconds, evaluated against the p95.
    latency_slo_ms: float = Field(default=2500.0)
    # Error-rate alert threshold (0..1) and the minimum sample size before we trust it.
    error_rate_threshold: float = Field(default=0.10)
    error_rate_min_volume: int = Field(default=20)
    # Fraction of the budget at which we raise a "warning" before "critical".
    budget_warn_ratio: float = Field(default=0.80)

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from environment variables, falling back to defaults."""
        return cls(
            data_path=os.getenv("AGENTOPS_DATA_PATH", "data/traces.jsonl"),
            provider=os.getenv("AGENTOPS_PROVIDER", "mock").lower().strip(),
            groq_api_key=os.getenv("GROQ_API_KEY") or None,
            featherless_api_key=os.getenv("FEATHERLESS_API_KEY") or None,
            groq_model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
            featherless_model=os.getenv(
                "FEATHERLESS_MODEL", "mistralai/Mistral-7B-Instruct-v0.3"
            ),
            daily_budget_usd=_get_float("AGENTOPS_DAILY_BUDGET_USD", 5.0),
            latency_slo_ms=_get_float("AGENTOPS_LATENCY_SLO_MS", 2500.0),
            error_rate_threshold=_get_float("AGENTOPS_ERROR_RATE_THRESHOLD", 0.10),
            error_rate_min_volume=_get_int("AGENTOPS_ERROR_RATE_MIN_VOLUME", 20),
            budget_warn_ratio=_get_float("AGENTOPS_BUDGET_WARN_RATIO", 0.80),
        )


# A module-level default instance for convenience. Tests build their own.
settings = Settings.from_env()
