"""Tests for the provider-switching instrumented client."""

from agentops.config import Settings
from agentops.instrument import Tracer
from agentops.providers import InstrumentedLLM, MockProvider, build_provider


def test_mock_provider_is_deterministic():
    p = MockProvider()
    a = p.complete("hello world")
    b = p.complete("hello world")
    assert a.text == b.text
    assert a.prompt_tokens == b.prompt_tokens


def test_build_provider_defaults_to_mock_without_keys():
    s = Settings(provider="groq", groq_api_key=None)
    p = build_provider(s)
    assert isinstance(p, MockProvider)


def test_build_provider_mock_when_provider_mock():
    assert isinstance(build_provider(Settings(provider="mock")), MockProvider)


def test_instrumented_llm_records_span(store):
    settings = Settings(provider="mock", data_path="unused.jsonl")
    tracer = Tracer(store)
    llm = InstrumentedLLM(settings, tracer)
    resp = llm.complete("How many open tickets today?", tags={"step": "generate"})
    assert resp.text
    spans = store.all()
    assert len(spans) == 1
    assert spans[0].kind == "llm"
    assert spans[0].total_tokens > 0
    assert spans[0].tags["step"] == "generate"


def test_instrumented_llm_falls_back_on_provider_error(store):
    """If the real provider raises, we record a mock fallback rather than crash."""

    class BoomProvider:
        name = "groq"
        model = "llama-3.1-8b-instant"

        def complete(self, prompt):
            raise RuntimeError("network down")

    settings = Settings(provider="mock", data_path="unused.jsonl")
    tracer = Tracer(store)
    llm = InstrumentedLLM(settings, tracer)
    llm.provider = BoomProvider()  # force the error path

    resp = llm.complete("hello")
    assert resp.fallback is True
    s = store.all()[0]
    assert s.tags.get("fallback") == "true"
    assert s.provider == "mock"  # rewritten to the fallback provider
