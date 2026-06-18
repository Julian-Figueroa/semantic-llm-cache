from prometheus_client import Counter, Histogram

cache_hit = Counter("cache_hit", "Total cache hits")
cache_miss = Counter("cache_miss", "Total cache misses")
cache_latency = Histogram(
    "cache_latency_seconds",
    "End-to-end request latency",
    buckets=[0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 2.0],
)
