"""Wires ingestion -> chunking -> embedding -> indexing into one call."""
from __future__ import annotations

from .config import Settings
from .embeddings.embedder import Embedder
from .ingestion.chunking import chunk_documents
from .ingestion.loaders import load_directory
from .retrieval.vector_store import VectorStore


def ingest_directory(directory: str, embedder: Embedder, settings: Settings, store: VectorStore | None = None) -> VectorStore:
    store = store or VectorStore()
    docs = load_directory(directory)
    chunks = chunk_documents(docs, settings.chunk_size_tokens, settings.chunk_overlap_tokens)
    for chunk in chunks:
        vector = embedder.embed(chunk.text)
        store.add(chunk, vector)
    return store
