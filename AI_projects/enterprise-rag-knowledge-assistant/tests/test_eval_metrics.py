import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluation import metrics


def test_relevance_scores_perfect_overlap_high():
    score = metrics.relevance_score("how many PTO days accrue monthly", "employees accrue 1.5 PTO days monthly")
    assert score > 0.5


def test_groundedness_zero_when_answer_unrelated_to_sources():
    score = metrics.groundedness_score("The sky is blue and birds fly.", ["Employees accrue PTO monthly."])
    assert score < 0.3


def test_groundedness_high_when_answer_reuses_source_language():
    score = metrics.groundedness_score(
        "Employees accrue PTO monthly [S1].", ["Employees accrue paid time off monthly at 1.5 days."]
    )
    assert score > 0.5


def test_hallucination_risk_penalizes_missing_citation():
    with_citation = metrics.hallucination_risk("Employees accrue PTO monthly [S1].", ["Employees accrue PTO monthly."])
    without_citation = metrics.hallucination_risk("Employees accrue PTO monthly.", ["Employees accrue PTO monthly."])
    assert without_citation >= with_citation


def test_retrieval_quality_perfect_match():
    result = metrics.retrieval_quality(["a", "b"], ["a", "b"])
    assert result == {"precision": 1.0, "recall": 1.0, "f1": 1.0}


def test_retrieval_quality_partial_match():
    result = metrics.retrieval_quality(["a", "b", "c"], ["a", "z"])
    assert result["precision"] == round(1 / 3, 4)
    assert result["recall"] == 0.5
