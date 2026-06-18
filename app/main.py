import time
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from prometheus_client import make_asgi_app
from pydantic import BaseModel

load_dotenv()

from app.cache import SemanticCache
from app.embeddings import get_embedding
from app.llm import get_completion
from app.metrics import cache_hit, cache_latency, cache_miss

_cache = SemanticCache()


@asynccontextmanager
async def lifespan(app: FastAPI):
    _cache.create_index()
    yield


app = FastAPI(title="Semantic Cache LLM", lifespan=lifespan)
app.mount("/metrics", make_asgi_app())


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str
    cached: bool
    latency_ms: float


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    start = time.perf_counter()

    embedding = await get_embedding(request.question)
    cached_answer = _cache.search(embedding)

    if cached_answer is not None:
        latency = time.perf_counter() - start
        cache_hit.inc()
        cache_latency.observe(latency)
        return ChatResponse(answer=cached_answer, cached=True, latency_ms=round(latency * 1000, 2))

    answer = await get_completion(request.question)
    _cache.store(request.question, embedding, answer)

    latency = time.perf_counter() - start
    cache_miss.inc()
    cache_latency.observe(latency)
    return ChatResponse(answer=answer, cached=False, latency_ms=round(latency * 1000, 2))


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
