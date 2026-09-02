"""Builds a grounded prompt from retrieved chunks.

The prompt explicitly instructs the model to answer only from the supplied
context and to cite sources by ID, and to say so plainly when the context
doesn't support an answer — the core lever against hallucination in a RAG
system.
"""
from __future__ import annotations

from ..retrieval.retriever import RetrievalResult

SYSTEM_PROMPT = """You are an enterprise knowledge assistant. Answer the user's question using ONLY the
numbered context sources below. Every factual claim must be followed by a citation like [S1].
If the sources do not contain enough information to answer, say so explicitly instead of guessing.
Do not use outside knowledge. Do not speculate beyond what the sources state."""


def build_prompt(query: str, results: list[RetrievalResult]) -> tuple[str, str, list[dict]]:
    """Returns (system_prompt, user_prompt, source_manifest)."""
    sources = []
    context_blocks = []
    for i, result in enumerate(results, start=1):
        tag = f"S{i}"
        chunk = result.chunk
        context_blocks.append(
            f"[{tag}] (document: {chunk.doc_title!r}, classification: {chunk.classification})\n{chunk.text}"
        )
        sources.append(
            {
                "tag": tag,
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "doc_title": chunk.doc_title,
                "classification": chunk.classification,
                "similarity": round(result.similarity, 4),
                "rerank_score": round(result.rerank_score, 4),
                "text": chunk.text,
            }
        )

    context_text = "\n\n".join(context_blocks) if context_blocks else "(no relevant sources retrieved)"
    user_prompt = f"CONTEXT SOURCES:\n{context_text}\n\nQUESTION:\n{query}\n\nANSWER (with citations):"
    return SYSTEM_PROMPT, user_prompt, sources
