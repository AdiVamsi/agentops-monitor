# Setup

Runs fully offline with **no API keys**. Python 3.10+ required.

## 1. Install (core, offline)

```bash
cd agentops-monitor
python -m venv .venv && source .venv/bin/activate      # optional but recommended
pip install -r requirements.txt
```

This installs FastAPI, Pydantic v2, Uvicorn, Streamlit, pandas, and pytest — everything needed to run the API, dashboard, and tests with the deterministic mock LLM.

## 2. Seed sample data

```bash
python scripts/seed_traces.py --reset --count 220
# -> writes ~220 spans across the last 24h into data/traces.jsonl
```

A pre-generated `data/sample_traces.jsonl` is also committed; point the app at it with
`AGENTOPS_DATA_PATH=data/sample_traces.jsonl` if you prefer.

## 3. Run the API

```bash
uvicorn agentops.api:app --reload --app-dir src
# Swagger UI:  http://127.0.0.1:8000/docs
# Try:         curl localhost:8000/v1/metrics | jq
```

## 4. Run the dashboard

```bash
streamlit run app/dashboard.py
# opens http://localhost:8501
```

## 5. Run the tests

```bash
pytest            # 44 tests, ~0.3s
```

> If your filesystem complains during pytest temp-dir cleanup (some network/FUSE mounts do), run with a native temp dir:
> `TMPDIR=/tmp pytest --basetemp=/tmp/pt -p no:cacheprovider`

## 6. (Optional) Use a real free-tier provider

Everything below is optional — skip it to stay fully offline.

```bash
pip install -r requirements-optional.txt        # installs the openai client
cp .env.example .env
```

Edit `.env`:

```bash
# Groq (free tier), OpenAI-compatible
AGENTOPS_PROVIDER=groq
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=llama-3.1-8b-instant

# ...or Featherless (sponsor), OpenAI-compatible serverless inference
# AGENTOPS_PROVIDER=featherless
# FEATHERLESS_API_KEY=your_key_here
# FEATHERLESS_MODEL=mistralai/Mistral-7B-Instruct-v0.3
```

If a key is missing or a call fails, the client **automatically falls back to the mock** and tags the span `fallback=true` — the app never hard-fails.

## 7. (Optional) Docker

```bash
docker compose up --build
# API on http://localhost:8000 , dashboard on http://localhost:8501
```

## Configuration reference

| Env var | Default | Meaning |
| --- | --- | --- |
| `AGENTOPS_DATA_PATH` | `data/traces.jsonl` | Where spans are stored |
| `AGENTOPS_PROVIDER` | `mock` | `mock` \| `groq` \| `featherless` |
| `AGENTOPS_DAILY_BUDGET_USD` | `5.0` | Budget for alerts + guardrail |
| `AGENTOPS_LATENCY_SLO_MS` | `2500` | p95 latency SLO |
| `AGENTOPS_ERROR_RATE_THRESHOLD` | `0.10` | Error-rate alert threshold |
| `AGENTOPS_ERROR_RATE_MIN_VOLUME` | `20` | Min requests before error alert |
| `AGENTOPS_BUDGET_WARN_RATIO` | `0.80` | Warn at this fraction of budget |
| `GROQ_API_KEY` / `FEATHERLESS_API_KEY` | — | Optional provider keys |

All have safe defaults; none are required.
