"""A minimal persistent vector store.

In-memory cosine-similarity search backed by a JSON file on disk. This is
deliberately simple (no ANN index) — for a corpus of enterprise-document
scale (thousands to low tens-of-thousands of chunks) brute-force cosine
search is fast enough, and the interface (`add`, `search`, `save`, `load`)
is what would be swapped for FAISS/pgvector/OpenSearch in production
without touching any calling code.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any

from ..embeddings.embedder import cosine_similarity
from ..ingestion.chunking import Chunk


@dataclass
class IndexedChunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    classification: str
    text: str
    position: int
    vector: list[float]
    metadata: dict[str, Any] = field(default_factory=dict)


class VectorStore:
    def __init__(self) -> None:
        self._items: dict[str, IndexedChunk] = {}

    def add(self, chunk: Chunk, vector: list[float]) -> None:
        self._items[chunk.chunk_id] = IndexedChunk(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            doc_title=chunk.doc_title,
            classification=chunk.classification,
            text=chunk.text,
            position=chunk.position,
            vector=vector,
            metadata=chunk.metadata,
        )

    def __len__(self) -> int:
        return len(self._items)

    def search(
        self,
        query_vector: list[float],
        top_k: int = 4,
        allowed_classifications: set[str] | None = None,
        min_similarity: float = 0.0,
    ) -> list[tuple[IndexedChunk, float]]:
        scored: list[tuple[IndexedChunk, float]] = []
        for item in self._items.values():
            if allowed_classifications is not None and item.classification not in allowed_classifications:
                continue
            score = cosine_similarity(query_vector, item.vector)
            if score >= min_similarity:
                scored.append((item, score))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump([asdict(item) for item in self._items.values()], fh)

    def load(self, path: str) -> None:
        self._items = {}
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        for entry in raw:
            item = IndexedChunk(**entry)
            self._items[item.chunk_id] = item

    def stats(self) -> dict[str, Any]:
        by_classification: dict[str, int] = {}
        by_doc: set[str] = set()
        for item in self._items.values():
            by_classification[item.classification] = by_classification.get(item.classification, 0) + 1
            by_doc.add(item.doc_id)
        return {"chunks": len(self._items), "documents": len(by_doc), "by_classification": by_classification}
