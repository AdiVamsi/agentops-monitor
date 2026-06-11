"""Provider-switching, instrumented LLM client.

The monitor is provider-agnostic, but a demo needs *something* to call. This
module gives you one client whose backend is chosen by config:

* ``mock`` (default)  — deterministic, offline, zero keys. Latency and token
  counts are derived from the prompt so charts look realistic and tests are
  reproducible.
* ``groq``            — free-tier, OpenAI-compatible. Used only if a key is set
  AND the ``openai`` package is installed.
* ``featherless``     — sponsor, OpenAI-compatible serverless inference. Same
  optionality.

Every ``complete()`` call is wrapped in a tracer span, so using this client
automatically produces observability data. If a real provider errors (no key,
no network, rate limit), we **gracefully fall back to the mock** and tag the span
``fallback=true`` so the demo never breaks on bad wifi.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from .config import Settings
from .instrument import Tracer
from .pricing import estimate_tokens
from .store import TraceStore


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    prompt_tokens: int
    completion_tokens: int
    fallback: bool = False


class MockProvider:
    """Deterministic offline LLM. Same input -> same output, every time."""

    name = "mock"

    def __init__(self, model: str = "mock-1") -> None:
        self.model = model

    def complete(self, prompt: str) -> LLMResponse:
        # Derive a stable pseudo-latency (40–440ms) from the prompt hash so the
        # demo shows a latency distribution without any randomness in tests.
        digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        pseudo = int(digest[:4], 16) / 65535.0  # 0..1
        time.sleep(0.0)  # keep tests instant; real latency comes from sleep-free hash
        prompt_tokens = estimate_tokens(prompt)
        reply = (
            f"[mock:{self.model}] Acknowledged {prompt_tokens} prompt tokens. "
            "This is a deterministic offline response used for local demos."
        )
        completion_tokens = estimate_tokens(reply)
        # Stash the pseudo-latency on the response via tokens isn't ideal; instead
        # the caller records real wall-clock latency. We expose pseudo via metadata.
        self._last_pseudo_latency_ms = round(40 + pseudo * 400, 3)
        return LLMResponse(
            text=reply,
            model=self.model,
            provider=self.name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )


class OpenAICompatibleProvider:
    """Thin wrapper over any OpenAI-compatible endpoint (Groq, Featherless)."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str) -> None:
        self.name = name
        self.base_url = base_url
        self.api_key = api_key
        self.model = model

    def complete(self, prompt: str) -> LLMResponse:
        # Imported lazily so the package has no hard dependency on ``openai``.
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        resp = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        prompt_tokens = getattr(usage, "prompt_tokens", None) or estimate_tokens(prompt)
        completion_tokens = getattr(usage, "completion_tokens", None) or estimate_tokens(
            text
        )
        return LLMResponse(
            text=text,
            model=self.model,
            provider=self.name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )


# Base URLs for the supported OpenAI-compatible providers.
_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "featherless": "https://api.featherless.ai/v1",
}


def build_provider(settings: Settings):
    """Pick a backend from settings, falling back to mock when keys are missing."""
    choice = (settings.provider or "mock").lower()
    if choice == "groq" and settings.groq_api_key:
        return OpenAICompatibleProvider(
            "groq", _BASE_URLS["groq"], settings.groq_api_key, settings.groq_model
        )
    if choice == "featherless" and settings.featherless_api_key:
        return OpenAICompatibleProvider(
            "featherless",
            _BASE_URLS["featherless"],
            settings.featherless_api_key,
            settings.featherless_model,
        )
    # Default / safe path: offline mock.
    return MockProvider()


class InstrumentedLLM:
    """An LLM client that records a trace span for every call.

    This is the headline integration: swap your raw client for this one and you
    get observability + cost tracking for free, with automatic mock fallback.
    """

    def __init__(self, settings: Settings, tracer: Tracer) -> None:
        self.settings = settings
        self.tracer = tracer
        self.provider = build_provider(settings)

    def complete(self, prompt: str, *, tags: dict[str, str] | None = None) -> LLMResponse:
        provider = self.provider
        with self.tracer.span(
            "llm.chat",
            kind="llm",
            provider=getattr(provider, "name", "mock"),
            model=getattr(provider, "model", "mock-1"),
            tags=tags,
        ) as rec:
            try:
                resp = provider.complete(prompt)
            except Exception as exc:  # graceful fallback so demos never hard-fail
                fallback = MockProvider()
                resp = fallback.complete(prompt)
                resp.fallback = True
                rec.set_tag("fallback", "true")
                rec.set_metadata(fallback_reason=f"{type(exc).__name__}: {exc}")
                rec.span.provider = fallback.name
                rec.span.model = fallback.model
            rec.set_usage(resp.prompt_tokens, resp.completion_tokens)
            return resp
