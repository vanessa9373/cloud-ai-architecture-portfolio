"""Embedding backends.

Two implementations share one interface (`Embedder.embed`):

- `LocalHashEmbedder`: a dependency-free, deterministic TF hashing-trick
  vectorizer. It has no external calls, so `scripts/run_demo.py` works with
  nothing installed and no API key. Retrieval quality is naturally lower
  than a real model, but is good enough to demonstrate the architecture.
- `AnthropicEmbedder` / `OpenAIEmbedder`-style real backends are swapped in
  by setting RAG_LLM_PROVIDER and the corresponding API key; see README.

This mirrors a real production concern: embeddings are a pluggable
component, and swapping providers must not require touching retrieval,
prompting, or the API layer.
"""
from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class Embedder(ABC):
    dimensions: int

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        ...

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


class LocalHashEmbedder(Embedder):
    """Deterministic hashing-trick TF vectorizer with L2 normalization.

    Words are hashed into a fixed-size vector (feature hashing), so the
    embedding space is stable across runs/processes without storing a
    vocabulary. Cosine similarity over these vectors approximates lexical
    overlap, which is a reasonable zero-dependency stand-in for a real
    sentence embedding model in a portfolio demo.
    """

    def __init__(self, dimensions: int = 256):
        self.dimensions = dimensions

    def _hash_index(self, token: str) -> int:
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return int(digest, 16) % self.dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = _tokenize(text)
        if not tokens:
            return vector
        for token in tokens:
            idx = self._hash_index(token)
            vector[idx] += 1.0
        # log-scale term frequency, then L2 normalize
        vector = [math.log1p(v) for v in vector]
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


class AnthropicEmbedder(Embedder):
    """Placeholder wiring for a hosted embedding endpoint.

    Anthropic does not (as of this writing) publish a first-party embeddings
    API, so this backend calls out to whatever `RAG_EMBEDDING_ENDPOINT` is
    configured (e.g. an internal embedding service, or another vendor) using
    plain HTTP, keeping the same `Embedder` interface. Falls back to the
    local embedder if no endpoint is configured, so misconfiguration never
    silently produces zero vectors.
    """

    def __init__(self, endpoint: str | None, dimensions: int = 1536):
        self.endpoint = endpoint
        self.dimensions = dimensions
        self._fallback = LocalHashEmbedder(dimensions=dimensions)

    def embed(self, text: str) -> list[float]:
        if not self.endpoint:
            return self._fallback.embed(text)
        import json
        import urllib.request

        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps({"input": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - internal/config-controlled endpoint
            payload = json.loads(resp.read())
        return payload["embedding"]


def get_embedder(provider: str = "stub") -> Embedder:
    if provider in ("stub", "local"):
        return LocalHashEmbedder()
    if provider == "http":
        import os

        return AnthropicEmbedder(endpoint=os.environ.get("RAG_EMBEDDING_ENDPOINT"))
    raise ValueError(f"Unknown embedding provider: {provider}")


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError("Vector dimension mismatch")
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
