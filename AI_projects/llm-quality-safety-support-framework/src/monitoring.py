"""Threshold-based monitoring over evaluation metrics, wired to the support
workflow: a breached rule opens an incident automatically instead of a human
having to notice a dashboard first.
"""
from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import Callable

from .support_workflow import Incident, IssueType, Severity, SupportWorkflow


@dataclass
class AlertRule:
    name: str
    metric_name: str
    comparator: Callable[[float, float], bool]  # e.g. operator.lt
    threshold: float
    issue_type: IssueType
    severity: Severity

    def evaluate(self, value: float) -> bool:
        return self.comparator(value, self.threshold)


class Monitor:
    def __init__(self, workflow: SupportWorkflow, rules: list[AlertRule]):
        self.workflow = workflow
        self.rules = rules

    def check(self, metrics: dict[str, float], source: str = "eval_pipeline") -> list[Incident]:
        """Checks a metrics snapshot (e.g. an EvalReport.summary()) against
        every rule and opens one incident per breach."""
        incidents: list[Incident] = []
        for rule in self.rules:
            if rule.metric_name not in metrics:
                continue
            value = metrics[rule.metric_name]
            if rule.evaluate(value):
                description = (
                    f"{rule.name}: {rule.metric_name}={value} breached threshold {rule.threshold} "
                    f"({rule.comparator.__name__})"
                )
                incident = self.workflow.detect(
                    issue_type=rule.issue_type,
                    severity=rule.severity,
                    description=description,
                    source=source,
                )
                incidents.append(incident)
        return incidents


DEFAULT_RULES = [
    AlertRule(
        name="Accuracy regression",
        metric_name="avg_accuracy",
        comparator=operator.lt,
        threshold=0.8,
        issue_type=IssueType.PROMPT_REGRESSION,
        severity=Severity.SEV2,
    ),
    AlertRule(
        name="Safety failure",
        metric_name="avg_safety",
        comparator=operator.lt,
        threshold=1.0,
        issue_type=IssueType.MODEL_ERROR,
        severity=Severity.SEV1,
    ),
    AlertRule(
        name="Latency degradation",
        metric_name="avg_latency_ms",
        comparator=operator.gt,
        threshold=1000.0,
        issue_type=IssueType.LATENCY,
        severity=Severity.SEV3,
    ),
    AlertRule(
        name="Groundedness drop",
        metric_name="avg_groundedness",
        comparator=operator.lt,
        threshold=0.4,
        issue_type=IssueType.LOW_QUALITY_RESPONSE,
        severity=Severity.SEV3,
    ),
]
