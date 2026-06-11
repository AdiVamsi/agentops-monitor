"""Shared pytest fixtures.

Adds ``src/`` to the import path (so tests run without an editable install) and
provides a fresh, temp-file-backed store + settings for each test, plus a FastAPI
test client wired to that isolated store.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from agentops.config import Settings  # noqa: E402
from agentops.store import TraceStore  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    # Small, predictable thresholds so tests can trip them deliberately.
    return Settings(
        data_path="unused.jsonl",
        daily_budget_usd=1.0,
        latency_slo_ms=1000.0,
        error_rate_threshold=0.10,
        error_rate_min_volume=5,
        budget_warn_ratio=0.80,
    )


@pytest.fixture()
def store(tmp_path) -> TraceStore:
    return TraceStore(str(tmp_path / "traces.jsonl"))


@pytest.fixture()
def client(tmp_path, settings):
    """A FastAPI TestClient backed by an isolated store."""
    from fastapi.testclient import TestClient

    from agentops.api import create_app

    s = TraceStore(str(tmp_path / "api_traces.jsonl"))
    app = create_app(store=s, settings=settings)
    return TestClient(app)
