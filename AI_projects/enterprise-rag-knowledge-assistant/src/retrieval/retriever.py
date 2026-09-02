"""Semantic retrieval on top of the vector store, with RBAC enforced at
query time (never after the fact) and a lightweight lexical re-rank pass.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

from ..access_control.rbac import Role, allowed_classifications_for
from ..embeddings.embedder import Embedder
from .vector_store import IndexedChunk, VectorStore

_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass
class RetrievalResult:
    chunk: IndexedChunk
    similarity: float
    rerank_score: float
    latency_ms: float


def _lexical_overlap(query: str, text: str) -> float:
    q_tokens = set(_TOKEN_RE.findall(query.lower()))
    t_tokens = set(_TOKEN_RE.findall(text.lower()))
    if not q_tokens:
        return 0.0
    return len(q_tokens & t_tokens) / len(q_tokens)


class Retriever:
    """Retrieves candidate chunks the caller's role is permitted to see."""

    def __init__(self, store: VectorStore, embedder: Embedder, top_k: int = 4, min_similarity: float = 0.05):
        self.store = store
        self.embedder = embedder
        self.top_k = top_k
        self.min_similarity = min_similarity

    def retrieve(self, query: str, role: Role) -> tuple[list[RetrievalResult], float]:
        start = time.perf_counter()
        allowed = allowed_classifications_for(role)
        query_vector = self.embedder.embed(query)

        # Over-fetch, then re-rank with a lexical signal blended into the
        # semantic score — cheap, dependency-free approximation of a cross-
        # encoder reranker.
        candidates = self.store.search(
            query_vector,
            top_k=self.top_k * 3,
            allowed_classifications=allowed,
            min_similarity=self.min_similarity,
        )

        results: list[RetrievalResult] = []
        for item, similarity in candidates:
            lexical = _lexical_overlap(query, item.text)
            rerank_score = 0.7 * similarity + 0.3 * lexical
            results.append(
                RetrievalResult(chunk=item, similarity=similarity, rerank_score=rerank_score, latency_ms=0.0)
            )

        results.sort(key=lambda r: r.rerank_score, reverse=True)
        results = results[: self.top_k]

        elapsed_ms = (time.perf_counter() - start) * 1000
        for r in results:
            r.latency_ms = elapsed_ms
        return results, elapsed_ms
