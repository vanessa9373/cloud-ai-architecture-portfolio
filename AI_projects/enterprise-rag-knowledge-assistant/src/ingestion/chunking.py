"""Chunking strategies used to turn documents into retrieval units.

A token is approximated as a whitespace-separated word, which keeps the
whole pipeline dependency-free while still producing chunk sizes that behave
sensibly for real tokenizers (within ~20-30%).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .loaders import RawDocument


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    classification: str
    text: str
    position: int
    metadata: dict[str, Any] = field(default_factory=dict)


def _split_paragraphs(text: str) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n\n")]
    return [p for p in paragraphs if p]


def chunk_document(doc: RawDocument, chunk_size_tokens: int = 220, overlap_tokens: int = 40) -> list[Chunk]:
    """Paragraph-aware sliding-window chunker.

    Paragraphs are packed into windows up to `chunk_size_tokens`; when a
    window is full it is emitted and the next window starts `overlap_tokens`
    back so context isn't lost across a chunk boundary.
    """
    if overlap_tokens >= chunk_size_tokens:
        raise ValueError("overlap_tokens must be smaller than chunk_size_tokens")

    words: list[str] = []
    for paragraph in _split_paragraphs(doc.text) or [doc.text]:
        words.extend(paragraph.split())
        words.append("\n\n")  # paragraph boundary marker retained for readability

    chunks: list[Chunk] = []
    start = 0
    position = 0
    n = len(words)
    if n == 0:
        return chunks

    while start < n:
        end = min(start + chunk_size_tokens, n)
        window = words[start:end]
        text = " ".join(window).replace(" \n\n ", "\n\n").strip()
        if text:
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}::chunk-{position}",
                    doc_id=doc.doc_id,
                    doc_title=doc.title,
                    classification=doc.classification,
                    text=text,
                    position=position,
                    metadata=dict(doc.metadata),
                )
            )
            position += 1
        if end == n:
            break
        start = end - overlap_tokens

    return chunks


def chunk_documents(docs: list[RawDocument], chunk_size_tokens: int = 220, overlap_tokens: int = 40) -> list[Chunk]:
    all_chunks: list[Chunk] = []
    for doc in docs:
        all_chunks.extend(chunk_document(doc, chunk_size_tokens, overlap_tokens))
    return all_chunks
