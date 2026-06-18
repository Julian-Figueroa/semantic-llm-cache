# Semantic Cache LLM

A semantic caching layer for LLM APIs that reduces costs and latency by returning cached answers for semantically similar questions — without calling OpenAI.

## How It Works

```
Client ──POST /chat──► FastAPI
                            │
                    ┌───────▼────────┐
                    │  Generate      │
                    │  Embedding     │
                    │  (OpenAI)      │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  Search Redis  │
                    │  cosine > 0.92 │
                    └──────┬─────────┘
                           │
              ┌────────────▼───────────────┐
          HIT │                            │ MISS
   ┌──────────▼──────────┐    ┌────────────▼──────────┐
   │ Return cached answer│    │ Call OpenAI chat API   │
   │ ~10ms  •  $0        │    │ Store in Redis         │
   └─────────────────────┘    └───────────────────────┘
```

Threshold: **cosine similarity ≥ 0.92** (configurable via `SIMILARITY_THRESHOLD`).

## Cost Analysis

| Scenario         | Requests | Hit Rate | OpenAI Calls | Cost (gpt-4o-mini) | Savings |
| ---------------- | -------- | -------- | ------------ | ------------------ | ------- |
| No cache         | 1,000    | 0%       | 1,000        | ~$0.90             | —       |
| With cache (50%) | 1,000    | 50%      | 500          | ~$0.45             | $0.45   |
| With cache (70%) | 1,000    | 70%      | 300          | ~$0.27             | $0.63   |
| With cache (90%) | 1,000    | 90%      | 100          | ~$0.09             | $0.81   |

_Estimated at $0.15/1M input tokens for gpt-4o-mini, ~6 tokens/question average._

## Quick Start

```bash
# 1. Set your API key
cp .env.example .env
# edit .env and add your OPENAI_API_KEY

# 2. Start all services
docker compose up --build

# 3. Send a question (first call — cache miss)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What is Grafana Loki?"}'

# 4. Send a paraphrased version (cache hit, ~10ms)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "Can you explain what Grafana Loki does?"}'

# 5. Run the load test (30 questions, mix of unique + paraphrases)
pip install httpx
python scripts/load_test.py
```

## Demo

### Load Test Output

The script sends 30 questions across 10 topics, each with 3 paraphrased variants. The first occurrence of each topic is a cache miss; subsequent paraphrases hit the cache.

![Load test output](docs/script.png)

### Grafana Dashboard

Dashboard state before running the load test (a few manual questions sent — 50% hit rate):

![Grafana dashboard before load test](docs/Dashboard%20-%20before.png)

Dashboard after the full load test (10 unique topics seeded the cache, paraphrases returned hits):

![Grafana dashboard after load test](docs/Dashboard%20-%20after%20script.png)

### Prometheus Metrics

Raw metrics exposed at `/metrics` and scraped by Prometheus every 15s:

![Prometheus metrics endpoint](docs/Metrics.png)

## Services

| Service    | URL                           | Description                  |
| ---------- | ----------------------------- | ---------------------------- |
| API        | http://localhost:8000         | FastAPI — `/chat`, `/health` |
| API Docs   | http://localhost:8000/docs    | Swagger UI                   |
| Metrics    | http://localhost:8000/metrics | Prometheus metrics           |
| Redis UI   | http://localhost:8001         | RedisInsight                 |
| Prometheus | http://localhost:9090         | Metrics storage              |
| Grafana    | http://localhost:3000         | Dashboard (admin / admin)    |

## Architecture

- **Redis Stack**: HNSW vector index with cosine distance. Stores `(question, answer, embedding)` as Redis Hashes with TTL.
- **FastAPI**: Async `/chat` endpoint returning `{"answer": "...", "cached": true, "latency_ms": 11.2}`.
- **Prometheus**: Scrapes `/metrics` every 15s. Tracks `cache_hit_total`, `cache_miss_total`, `cache_latency_seconds`.
- **Grafana**: Auto-provisioned dashboard showing hit rate gauge, request rate, latency p50/p95, estimated savings.

## Environment Variables

| Variable               | Default                  | Description                       |
| ---------------------- | ------------------------ | --------------------------------- |
| `OPENAI_API_KEY`       | required                 | OpenAI API key                    |
| `LLM_MODEL`            | `gpt-4o-mini`            | OpenAI chat model                 |
| `EMBEDDING_MODEL`      | `text-embedding-3-small` | Embedding model (1536 dimensions) |
| `REDIS_URL`            | `redis://localhost:6379` | Redis connection URL              |
| `SIMILARITY_THRESHOLD` | `0.92`                   | Cosine similarity threshold (0–1) |
| `CACHE_TTL`            | `86400`                  | Cache entry TTL in seconds (24h)  |

## API

### `POST /chat`

```json
// Request
{"question": "What is Grafana Loki?"}

// Response
{
  "answer": "Grafana Loki is a log aggregation system...",
  "cached": false,
  "latency_ms": 842.3
}
```

On a cache hit, `cached: true` and `latency_ms` drops to ~10–30ms.
