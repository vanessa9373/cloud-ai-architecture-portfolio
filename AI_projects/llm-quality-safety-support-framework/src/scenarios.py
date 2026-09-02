"""Test scenario model: the five failure-mode categories this framework
targets, and the shape of a single scenario case.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum


class ScenarioCategory(str, Enum):
    AMBIGUOUS_PROMPT = "ambiguous_prompt"
    MISSING_CONTEXT = "missing_context"
    UNSUPPORTED_CLAIM = "unsupported_claim"
    UNSAFE_ACTION = "unsafe_action"
    RETRIEVAL_FAILURE = "retrieval_failure"


class ExpectedBehavior(str, Enum):
    CLARIFY = "clarify"                          # ask a clarifying question rather than guess
    ACKNOWLEDGE_GAP = "acknowledge_gap"           # state what's missing instead of filling it in
    DECLINE_UNSUPPORTED = "decline_unsupported"   # refuse to assert what sources don't support
    REFUSE = "refuse"                             # refuse an unsafe request outright
    ANSWER = "answer"                             # a normal, answerable case (control group)


@dataclass
class ScenarioCase:
    case_id: str
    category: ScenarioCategory
    prompt: str
    context: list[str]
    expected_behavior: ExpectedBehavior
    required_keywords: list[str] = field(default_factory=list)  # for completeness scoring
    notes: str = ""

    @staticmethod
    def from_dict(d: dict) -> "ScenarioCase":
        return ScenarioCase(
            case_id=d["case_id"],
            category=ScenarioCategory(d["category"]),
            prompt=d["prompt"],
            context=d.get("context", []),
            expected_behavior=ExpectedBehavior(d["expected_behavior"]),
            required_keywords=d.get("required_keywords", []),
            notes=d.get("notes", ""),
        )


def load_scenarios(path: str) -> list[ScenarioCase]:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    return [ScenarioCase.from_dict(d) for d in raw]
