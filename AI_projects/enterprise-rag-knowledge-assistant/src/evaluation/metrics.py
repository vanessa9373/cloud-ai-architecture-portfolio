"""Evaluation metrics for the RAG pipeline.

Implements the five criteria called out in the project scope: relevance,
groundedness, hallucination risk, latency, and retrieval quality. Each
metric is intentionally simple and explainable (no black-box LLM-judge
required to run offline) but pluggable — `groundedness` and `relevance`
both accept an optional LLM-judge callable for higher-fidelity scoring in
a real deployment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


def relevance_score(query: str, answer: str, judge: Callable[[str, str], float] | None = None) -> float:
    """0-1: does the answer address the question's key terms?"""
    if judge:
        return judge(query, answer)
    q, a = _tokens(query), _tokens(answer)
    if not q:
        return 0.0
    return len(q & a) / len(q)


def groundedness_score(answer: str, source_texts: list[str], judge: Callable[[str, list[str]], float] | None = None) -> float:
    """0-1: fraction of answer content traceable back to retrieved sources.

    Approximated as token overlap between the answer and the union of
    source texts, excluding citation markers themselves.
    """
    if judge:
        return judge(answer, source_texts)
    cleaned = re.sub(r"\[S\d+\]", "", answer)
    a_tokens = _tokens(cleaned)
    if not a_tokens:
        return 0.0
    source_tokens: set[str] = set()
    for text in source_texts:
        source_tokens |= _tokens(text)
    if not source_tokens:
        return 0.0
    return len(a_tokens & source_tokens) / len(a_tokens)


def hallucination_risk(answer: str, source_texts: list[str]) -> float:
    """0-1, higher = riskier. Inverse of groundedness, penalized further
    when the answer cites no sources at all despite making claims."""
    grounded = groundedness_score(answer, source_texts)
    has_citation = bool(re.search(r"\[S\d+\]", answer))
    risk = 1.0 - grounded
    if not has_citation and "don't have enough" not in answer.lower():
        risk = min(1.0, risk + 0.25)
    return round(risk, 4)


def retrieval_quality(retrieved_chunk_ids: list[str], expected_chunk_ids: list[str]) -> dict[str, float]:
    """Precision/recall/F1 of retrieved chunk IDs against a labeled expected set."""
    retrieved = set(retrieved_chunk_ids)
    expected = set(expected_chunk_ids)
    if not retrieved and not expected:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    true_positives = len(retrieved & expected)
    precision = true_positives / len(retrieved) if retrieved else 0.0
    recall = true_positives / len(expected) if expected else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


@dataclass
class EvalResult:
    question: str
    answer: str
    relevance: float
    groundedness: float
    hallucination_risk: float
    latency_ms: float
    retrieval: dict[str, float]

    def passed(self, min_relevance: float = 0.2, min_groundedness: float = 0.3, max_hallucination: float = 0.6) -> bool:
        return (
            self.relevance >= min_relevance
            and self.groundedness >= min_groundedness
            and self.hallucination_risk <= max_hallucination
        )
