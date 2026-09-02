"""Central configuration for the Enterprise RAG Knowledge Assistant.

All values are overridable via environment variables so the same code runs
in a laptop demo (no API keys, no external services) and in a real
deployment (Anthropic API key, real vector index, etc.).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _env_float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    # Ingestion / chunking
    chunk_size_tokens: int = field(default_factory=lambda: _env_int("RAG_CHUNK_SIZE", 220))
    chunk_overlap_tokens: int = field(default_factory=lambda: _env_int("RAG_CHUNK_OVERLAP", 40))

    # Retrieval
    top_k: int = field(default_factory=lambda: _env_int("RAG_TOP_K", 4))
    min_similarity: float = field(default_factory=lambda: _env_float("RAG_MIN_SIMILARITY", 0.05))

    # Generation
    llm_provider: str = field(default_factory=lambda: os.environ.get("RAG_LLM_PROVIDER", "stub"))
    anthropic_model: str = field(default_factory=lambda: os.environ.get("RAG_ANTHROPIC_MODEL", "claude-sonnet-5"))
    max_answer_tokens: int = field(default_factory=lambda: _env_int("RAG_MAX_ANSWER_TOKENS", 500))

    # Access control
    require_approval_for_restricted: bool = field(
        default_factory=lambda: os.environ.get("RAG_REQUIRE_APPROVAL", "true").lower() == "true"
    )

    # Storage
    index_path: str = field(default_factory=lambda: os.environ.get("RAG_INDEX_PATH", "data/index/vector_store.json"))
    audit_log_path: str = field(default_factory=lambda: os.environ.get("RAG_AUDIT_LOG", "data/audit/audit_log.jsonl"))


settings = Settings()
