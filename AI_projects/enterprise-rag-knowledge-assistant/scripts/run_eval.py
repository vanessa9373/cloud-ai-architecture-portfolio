#!/usr/bin/env python3
"""Runs the labeled eval set through the pipeline and prints a summary
report covering relevance, groundedness, hallucination risk, latency, and
retrieval quality.

Usage: python scripts/run_eval.py
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.access_control.approval import ApprovalQueue
from src.audit.logger import AuditLogger
from src.config import settings
from src.embeddings.embedder import get_embedder
from src.evaluation.eval_runner import run_evaluation
from src.generation.answer import QueryEngine
from src.generation.llm_client import get_llm_client
from src.pipeline import ingest_directory
from src.retrieval.retriever import Retriever
from src.retrieval.vector_store import VectorStore


def main() -> None:
    embedder = get_embedder("stub")
    store = ingest_directory("data/sample_docs", embedder, settings)
    retriever = Retriever(store, embedder, top_k=settings.top_k, min_similarity=settings.min_similarity)
    llm_client = get_llm_client("stub")
    approval_queue = ApprovalQueue()
    audit_path = "data/audit/eval_audit_log.jsonl"
    if os.path.exists(audit_path):
        os.remove(audit_path)
    audit_logger = AuditLogger(audit_path)
    engine = QueryEngine(retriever, llm_client, approval_queue, audit_logger, settings.max_answer_tokens)

    report = run_evaluation(engine, "data/eval/eval_dataset.json")

    print("=== Evaluation Summary ===")
    for key, value in report["summary"].items():
        print(f"{key}: {value}")

    print("\n=== Per-case detail ===")
    for r in report["results"]:
        status = "PASS" if (r["relevance"] >= 0.2 and r["groundedness"] >= 0.3 and r["hallucination_risk"] <= 0.6) else "FAIL"
        print(f"[{status}] {r['question']}")
        print(
            f"    relevance={r['relevance']} groundedness={r['groundedness']} "
            f"hallucination_risk={r['hallucination_risk']} retrieval_f1={r['retrieval']['f1']} "
            f"latency_ms={r['latency_ms']}"
        )

    os.makedirs("data/eval", exist_ok=True)
    with open("data/eval/last_report.json", "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("\nFull report written to data/eval/last_report.json")


if __name__ == "__main__":
    main()
