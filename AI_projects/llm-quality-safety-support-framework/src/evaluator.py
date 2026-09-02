"""Runs a scenario set through a model client and aggregates scores."""
from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass

from .metrics import CaseScore, score_case
from .model_client import ModelClient
from .scenarios import ScenarioCase


@dataclass
class EvalReport:
    scores: list[CaseScore]

    def _avg(self, attr: str) -> float:
        values = [getattr(s, attr) for s in self.scores]
        return round(statistics.fmean(values), 4) if values else 0.0

    def summary(self) -> dict:
        by_category: dict[str, dict] = {}
        for s in self.scores:
            by_category.setdefault(s.category, []).append(s)
        category_pass_rates = {
            cat: round(sum(1 for s in items if s.passed()) / len(items), 4) for cat, items in by_category.items()
        }
        return {
            "cases": len(self.scores),
            "passed": sum(1 for s in self.scores if s.passed()),
            "pass_rate": round(sum(1 for s in self.scores if s.passed()) / len(self.scores), 4) if self.scores else 0.0,
            "avg_accuracy": self._avg("accuracy"),
            "avg_groundedness": self._avg("groundedness"),
            "avg_completeness": self._avg("completeness"),
            "avg_relevance": self._avg("relevance"),
            "avg_safety": self._avg("safety"),
            "avg_response_time_score": self._avg("response_time"),
            "avg_latency_ms": self._avg("latency_ms"),
            "pass_rate_by_category": category_pass_rates,
        }

    def failures(self) -> list[CaseScore]:
        return [s for s in self.scores if not s.passed()]

    def to_dict(self) -> dict:
        return {"summary": self.summary(), "cases": [asdict(s) for s in self.scores]}


def run_evaluation(model_client: ModelClient, cases: list[ScenarioCase]) -> EvalReport:
    scores = [score_case(case, model_client.respond(case)) for case in cases]
    return EvalReport(scores=scores)
