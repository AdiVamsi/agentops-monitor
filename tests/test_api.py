"""End-to-end tests for the FastAPI service via TestClient."""


def _span_payload(**kw) -> dict:
    base = {
        "name": "llm.chat",
        "kind": "llm",
        "provider": "mock",
        "model": "mock-1",
        "latency_ms": 150.0,
        "prompt_tokens": 1000,
        "completion_tokens": 500,
        "status": "ok",
    }
    base.update(kw)
    return base


def test_health_and_readiness(client):
    assert client.get("/health").json()["status"] == "ok"
    body = client.get("/healthz").json()
    assert body["status"] == "ready"
    assert "spans_stored" in body


def test_ingest_single_and_query(client):
    r = client.post("/v1/traces", json=_span_payload())
    assert r.status_code == 200
    assert r.json()["ingested"] == 1

    rows = client.get("/v1/traces").json()
    assert len(rows) == 1
    assert rows[0]["model"] == "mock-1"
    assert rows[0]["total_tokens"] == 1500
    assert rows[0]["cost_usd"] > 0


def test_ingest_batch(client):
    payload = [_span_payload(), _span_payload(model="gpt-4o-mini", provider="openai")]
    r = client.post("/v1/traces", json=payload)
    assert r.json()["ingested"] == 2
    assert len(client.get("/v1/traces", params={"provider": "openai"}).json()) == 1


def test_metrics_endpoint(client):
    for _ in range(4):
        client.post("/v1/traces", json=_span_payload())
    client.post("/v1/traces", json=_span_payload(status="error", completion_tokens=0))
    m = client.get("/v1/metrics").json()
    assert m["total_requests"] == 5
    assert m["total_errors"] == 1
    assert m["latency"]["p95_ms"] >= 0
    assert m["total_cost_usd"] > 0


def test_alerts_endpoint_fires_budget(client):
    # Budget is $1.00 in the test settings; push spend above it.
    big = _span_payload(prompt_tokens=20_000_000, completion_tokens=20_000_000, model="mock-1")
    client.post("/v1/traces", json=big)
    body = client.get("/v1/alerts").json()
    assert body["alert_count"] >= 1
    assert any(a["rule"] == "budget_exceeded" for a in body["alerts"])


def test_guardrail_blocks_when_over_budget(client):
    # Spend right up to the budget first.
    client.post(
        "/v1/traces",
        json=_span_payload(prompt_tokens=18_000_000, completion_tokens=0, model="mock-1"),
    )
    decision = client.post(
        "/v1/guardrail/check",
        json={"model": "mock-pro", "prompt_tokens": 5_000_000, "completion_tokens": 5_000_000},
    ).json()
    assert decision["allow"] is False


def test_guardrail_allows_small_call(client):
    decision = client.post(
        "/v1/guardrail/check",
        json={"model": "mock-1", "prompt_tokens": 100, "completion_tokens": 100},
    ).json()
    assert decision["allow"] is True


def test_prometheus_endpoint(client):
    client.post("/v1/traces", json=_span_payload())
    text = client.get("/metrics").text
    assert "agentops_requests_total" in text
    assert "agentops_cost_usd_total" in text
    assert "# TYPE agentops_latency_ms gauge" in text


def test_root_metadata(client):
    body = client.get("/").json()
    assert body["service"] == "agentops-monitor"
    assert "version" in body
