# Buildathon Alignment

**Event:** Buildathon Dallas 2026 · June 18–19 · Irving, TX · 32-hour AI sprint → 1,000-person Match Day.
**Judging criteria (per the event):** execution, architecture, product thinking, **deployment quality**, real-world usability.

## Track alignment

| Track | Fit | How this project hits it |
| --- | --- | --- |
| **(G) MLOps / Deployment** | **Primary** | Observability, cost governance, latency SLOs, Prometheus `/metrics`, liveness/readiness probes, Docker + compose, app-factory DI, 44 CI-ready tests. This *is* "deployment quality." |
| **(A) Agent Orchestration** | **Secondary** | Instruments multi-step agent runs as nested trace trees (`contextvars`), with a per-call budget guardrail in the loop. |

This deliberately rounds out a portfolio that already shows agent orchestration + RAG (Day 1) and voice (Day 2). Recruiters see someone who can build agents **and** the production ops to run them safely.

## Why it scores on each criterion

- **Execution:** working API + dashboard + SDK + tests, all green, offline.
- **Architecture:** layered capture → durable log → aggregate → serve → alert; narrow interfaces; documented trade-offs.
- **Product thinking:** solves a real, expensive pain (blind LLM cost/latency) for buyers who can't use SaaS observability.
- **Deployment quality:** Docker, health/readiness, Prometheus, structured config, graceful fallback.
- **Real-world usability:** two-line integration; runs with zero keys; never breaks on bad wifi.

## Target judges & companies (tailored angles)

**Microsoft — Principal AI Eng Mgr, Dynamics 365 (Copilot orchestration, grounding, reliability).**
Angle: "Copilot reliability at scale needs per-request observability and cost control. I built the self-hosted version — trace trees for agent orchestration, p95 SLO alerts, and a budget guardrail."
Smart questions:
1. How does the Dynamics 365 Copilot team currently attribute token cost and tail latency back to individual orchestration steps?
2. Where's the line between platform-level observability you provide centrally vs. what each Copilot feature team owns?
3. For grounded/RAG Copilots, do you track retrieval latency and cost separately from generation? That's a natural extension here.

**Tech Mahindra — VP Transformation Advisory (enterprise rollout, contact center).**
Angle: "Enterprise contact-center LLM rollouts live or die on cost predictability and SLOs. This gives governance — budgets, alerts, self-hosted data — without a SaaS dependency."
Smart questions:
1. When you roll an LLM assistant into a client's contact center, who owns cost governance — you, the client, or the cloud vendor?
2. What latency SLO does a voice/contact-center deployment actually need at p95/p99?
3. How important is on-prem / data-residency for your regulated clients' observability data?

**Walmart & CVS Health (scale, reliability, call-center, data quality, citations).**
Angle: "At your volume, a 5% error spike or a slow p99 is a real incident. This is the alerting + guardrail layer to catch it, self-hosted for healthcare/retail data constraints."
Smart questions:
1. What's your current p99 latency budget for a customer-facing assistant, and how do you alert on it today?
2. How do you cap and attribute LLM spend across many internal teams?
3. For pharmacy/health contexts, where does observability data have to live?

**Featherless AI (sponsor — serverless open-model inference, OpenAI-compatible).**
Angle: "I wired Featherless as a first-class provider behind an OpenAI-compatible switch, with automatic fallback and per-model cost tracking — so your users can see spend and latency per model."
Smart questions:
1. Does your API return exact prompt/completion token usage I can record per call?
2. For your flat-rate plans, would customers value a 'cost-equivalent' view to compare models?
3. What latency distribution should I expect across model sizes on the serverless tier?

**Kikoff (reliable fintech backend).**
Angle: "Fintech can't tolerate surprise spend or silent latency regressions. This is the circuit-breaker + SLO layer, fully tested."
Smart questions:
1. How do you gate spend on third-party AI calls in a regulated fintech stack?
2. What does your readiness-probe / dependency-health story look like for AI features?
3. Would a hard-deny budget guardrail or a soft model-downgrade fit your risk posture better?

## 3 smart questions to ask any judge (universal)

1. "When an LLM feature misbehaves in production for your team, what's the *first* signal you reach for — cost, latency, or error rate — and is it instrumented today?"
2. "Build vs. buy on LLM observability: what would make you self-host instead of using a SaaS like LangSmith?"
3. "If you added one guardrail to every LLM call in your org, would it be a budget cap, a latency timeout, or a content/PII check?"

## Honesty note

Specific team structures and internal tooling at the companies above are inferred from public role descriptions and general industry practice — the sample data and pricing in this repo are illustrative. The questions are designed to surface real ground truth from the judges, not to assume it.
