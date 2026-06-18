import hashlib
import os

import numpy as np
import redis as redis_module
from redis.commands.search.field import TextField, VectorField
from redis.commands.search.indexDefinition import IndexDefinition, IndexType
from redis.commands.search.query import Query

_VECTOR_DIM = 1536
_INDEX_NAME = "semantic_cache_idx"
_PREFIX = "cache:"


class SemanticCache:
    def __init__(self) -> None:
        self.client = redis_module.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379"),
            decode_responses=False,
        )
        self.threshold = float(os.getenv("SIMILARITY_THRESHOLD", "0.92"))
        self.ttl = int(os.getenv("CACHE_TTL", "86400"))

    def create_index(self) -> None:
        try:
            self.client.ft(_INDEX_NAME).info()
        except Exception:
            self.client.ft(_INDEX_NAME).create_index(
                [
                    VectorField(
                        "embedding",
                        "HNSW",
                        {
                            "TYPE": "FLOAT32",
                            "DIM": _VECTOR_DIM,
                            "DISTANCE_METRIC": "COSINE",
                        },
                    ),
                    TextField("question"),
                    TextField("answer"),
                ],
                definition=IndexDefinition(prefix=[_PREFIX], index_type=IndexType.HASH),
            )

    def search(self, embedding: list[float]) -> str | None:
        vec_bytes = np.array(embedding, dtype=np.float32).tobytes()
        query = (
            Query("*=>[KNN 1 @embedding $vec AS score]")
            .sort_by("score")
            .return_fields("question", "answer", "score")
            .paging(0, 1)
            .dialect(2)
        )
        results = self.client.ft(_INDEX_NAME).search(
            query, query_params={"vec": vec_bytes}
        )
        if not results.docs:
            return None

        doc = results.docs[0]
        # Redis COSINE distance: 0 = identical, 2 = opposite. Similarity = 1 - distance.
        similarity = 1.0 - float(doc.score)
        if similarity >= self.threshold:
            answer = doc.answer
            return answer.decode() if isinstance(answer, bytes) else answer
        return None

    def store(self, question: str, embedding: list[float], answer: str) -> None:
        key = f"{_PREFIX}{hashlib.md5(question.encode()).hexdigest()}"
        vec_bytes = np.array(embedding, dtype=np.float32).tobytes()
        self.client.hset(
            key,
            mapping={
                "question": question,
                "answer": answer,
                "embedding": vec_bytes,
            },
        )
        self.client.expire(key, self.ttl)
