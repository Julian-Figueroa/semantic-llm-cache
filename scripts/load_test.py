"""
Load test script — sends 30 questions (unique + paraphrased) and reports
hit rate, latency comparison, and estimated cost savings.

Usage:
    pip install httpx
    python scripts/load_test.py
"""

import asyncio
import time

import httpx

BASE_URL = "http://localhost:8000"

# 10 topics, each with 3 variants (original + 2 paraphrases).
# First occurrence → cache miss. Subsequent variants → should hit cache.
QUESTIONS = [
    # Grafana Loki
    "What is Grafana Loki?",
    "Can you explain what Grafana Loki is used for?",
    "What does Grafana Loki do?",
    # Prometheus
    "How does Prometheus work?",
    "Explain how Prometheus monitoring works",
    "What is Prometheus and what is it used for?",
    # Service mesh
    "What is a service mesh?",
    "Can you explain what a service mesh does?",
    "What problem does a service mesh solve?",
    # Kubernetes
    "What is Kubernetes?",
    "How does Kubernetes work?",
    "What is K8s used for?",
    # Redis
    "What is Redis?",
    "How does Redis work as a cache?",
    "What can you use Redis for?",
    # Docker
    "What is Docker?",
    "How does Docker containerization work?",
    "What is the difference between Docker and a virtual machine?",
    # FastAPI
    "What is FastAPI?",
    "How does FastAPI compare to Flask?",
    "Why would you choose FastAPI for a Python API?",
    # Vector databases
    "What is a vector database?",
    "How do vector databases work?",
    "What are vector databases used for?",
    # Semantic search
    "What is semantic search?",
    "How does semantic search work?",
    "What is the difference between semantic search and keyword search?",
    # LLM caching
    "What is semantic caching for LLMs?",
    "How does semantic caching reduce LLM costs?",
    "Why would you use a semantic cache with an LLM?",
]


async def run() -> None:
    print(f"Sending {len(QUESTIONS)} questions to {BASE_URL}/chat\n")
    print(f"{'#':>3}  {'STATUS':<6}  {'LATENCY':>9}  QUESTION")
    print("-" * 75)

    hits, misses = 0, 0
    hit_latencies: list[float] = []
    miss_latencies: list[float] = []

    async with httpx.AsyncClient() as client:
        for i, question in enumerate(QUESTIONS, 1):
            try:
                resp = await client.post(
                    f"{BASE_URL}/chat",
                    json={"question": question},
                    timeout=30.0,
                )
                resp.raise_for_status()
                data = resp.json()
                cached = data["cached"]
                latency_ms = data["latency_ms"]

                if cached:
                    hits += 1
                    hit_latencies.append(latency_ms)
                    status = "HIT"
                else:
                    misses += 1
                    miss_latencies.append(latency_ms)
                    status = "MISS"

                print(f"{i:>3}  {status:<6}  {latency_ms:>8.1f}ms  {question[:55]}")

            except Exception as exc:
                print(f"{i:>3}  ERROR   {'':>9}  {question[:55]}")
                print(f"         {exc}")

    total = hits + misses
    hit_rate = hits / total * 100 if total else 0
    avg_hit = sum(hit_latencies) / len(hit_latencies) if hit_latencies else 0
    avg_miss = sum(miss_latencies) / len(miss_latencies) if miss_latencies else 0
    savings = hits * 0.00015

    print("\n" + "=" * 55)
    print(f"  Total requests    : {total}")
    print(f"  Cache hits        : {hits}")
    print(f"  Cache misses      : {misses}")
    print(f"  Hit rate          : {hit_rate:.1f}%")
    print(f"  Avg hit latency   : {avg_hit:.1f}ms")
    print(f"  Avg miss latency  : {avg_miss:.1f}ms")
    if avg_hit > 0:
        print(f"  Latency speedup   : {avg_miss / avg_hit:.1f}x faster")
    print(f"  Estimated savings : ${savings:.4f}")
    print("=" * 55)


if __name__ == "__main__":
    asyncio.run(run())
