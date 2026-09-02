"""Runs a labeled evaluation set end-to-end through the pipeline and
produces an aggregate report covering relevance, groundedness,
hallucination risk, latency, and retrieval quality.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import asdict

from ..access_control.rbac import Principal, Role
from ..generation.answer import QueryEngine
from . import metrics


def load_eval_dataset(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run_evaluation(engine: QueryEngine, dataset_path: str, principal: Principal | None = None) -> dict:
    principal = principal or Principal(user_id="eval-harness", role=Role.MANAGER)
    dataset = load_eval_dataset(dataset_path)

    results: list[metrics.EvalResult] = []
    for case in dataset:
        answer = engine.ask(case["question"], principal)
        source_texts = [s["text"] for s in answer.sources] or [answer.text]

        relevance = metrics.relevance_score(case["question"], answer.text)
        groundedness = metrics.groundedness_score(answer.text, source_texts)
        risk = metrics.hallucination_risk(answer.text, source_texts)
        retrieval = metrics.retrieval_quality(
            [s["chunk_id"] for s in answer.sources], case.get("expected_chunk_ids", [])
        )

        results.append(
            metrics.EvalResult(
                question=case["question"],
                answer=answer.text,
                relevance=round(relevance, 4),
                groundedness=round(groundedness, 4),
                hallucination_risk=risk,
                latency_ms=round(answer.latency_ms, 2),
                retrieval=retrieval,
            )
        )

    def _avg(values: list[float]) -> float:
        return round(statistics.fmean(values), 4) if values else 0.0

    summary = {
        "cases": len(results),
        "passed": sum(1 for r in results if r.passed()),
        "avg_relevance": _avg([r.relevance for r in results]),
        "avg_groundedness": _avg([r.groundedness for r in results]),
        "avg_hallucination_risk": _avg([r.hallucination_risk for r in results]),
        "avg_latency_ms": _avg([r.latency_ms for r in results]),
        "avg_retrieval_f1": _avg([r.retrieval["f1"] for r in results]),
    }
    return {"summary": summary, "results": [asdict(r) for r in results]}
