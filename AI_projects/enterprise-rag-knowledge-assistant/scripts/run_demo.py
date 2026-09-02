#!/usr/bin/env python3
"""End-to-end demo: ingest the sample corpus, ask questions as three
different roles, and print grounded answers with citations, an RBAC denial,
and an approval-gated restricted query. Runs fully offline.

Usage: python scripts/run_demo.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.access_control.approval import ApprovalQueue
from src.access_control.rbac import Principal, Role
from src.audit.logger import AuditLogger
from src.config import settings
from src.embeddings.embedder import get_embedder
from src.generation.answer import QueryEngine
from src.generation.llm_client import get_llm_client
from src.pipeline import ingest_directory
from src.retrieval.retriever import Retriever
from src.retrieval.vector_store import VectorStore


def banner(text: str) -> None:
    print("\n" + "=" * 78)
    print(text)
    print("=" * 78)


def print_answer(label: str, answer) -> None:
    print(f"\n--- {label} ---")
    print(f"Q: {answer.query}")
    print(f"A: {answer.text}")
    if answer.sources:
        print("Sources:")
        for s in answer.sources:
            print(f"  [{s['tag']}] {s['doc_title']} ({s['classification']}) score={s['rerank_score']}")
    if answer.pending_approval:
        print(f"Pending approval: {answer.pending_approval.request_id} ({answer.pending_approval.status.value})")
    print(f"Latency: {answer.latency_ms:.1f} ms")


def main() -> None:
    banner("1. Ingestion: chunking + embedding the sample enterprise corpus")
    embedder = get_embedder("stub")
    store = ingest_directory("data/sample_docs", embedder, settings)
    print(f"Indexed: {store.stats()}")

    llm_client = get_llm_client("stub")
    approval_queue = ApprovalQueue()
    audit_logger = AuditLogger("data/audit/demo_audit_log.jsonl")
    if os.path.exists(audit_logger.path):
        os.remove(audit_logger.path)

    retriever = Retriever(store, embedder, top_k=settings.top_k, min_similarity=settings.min_similarity)
    engine = QueryEngine(retriever, llm_client, approval_queue, audit_logger, settings.max_answer_tokens)

    banner("2. Grounded answer with source attribution (employee role)")
    employee = Principal(user_id="alex", role=Role.EMPLOYEE)
    print_answer("Employee asks about PTO", engine.ask("How many PTO days do I accrue per month?", employee))

    banner("3. RBAC in action: employee cannot see confidential/restricted content")
    print_answer(
        "Employee asks about encryption requirements (confidential doc)",
        engine.ask("What encryption is required for confidential data?", employee),
    )

    banner("4. Manager role: broader access, still no restricted content")
    manager = Principal(user_id="jordan", role=Role.MANAGER)
    print_answer(
        "Manager asks about encryption requirements",
        engine.ask("What encryption is required for confidential data?", manager),
    )

    banner("5. Restricted content: RBAC hides it from manager entirely")
    print_answer(
        "Manager asks about executive compensation bands (restricted doc)",
        engine.ask("What is the VP base salary band?", manager),
    )
    print("(Manager's role tier tops out at 'confidential' — the restricted doc was never a retrieval")
    print(" candidate, so the model correctly has nothing to cite. RBAC filtering happens before")
    print(" retrieval, not as a post-hoc redaction step.)")

    banner("6. Step-up approval: even Admin needs human sign-off to synthesize restricted content")
    admin = Principal(user_id="taylor", role=Role.ADMIN)
    print_answer(
        "Admin asks about executive compensation bands",
        engine.ask("What is the VP base salary band?", admin),
    )
    pending = approval_queue.pending()
    print(f"Pending approvals in queue: {len(pending)}")

    banner("7. A second admin (approver) reviews and approves the request")
    approver = Principal(user_id="morgan", role=Role.ADMIN)
    if pending:
        decision = approval_queue.decide(pending[0].request_id, approver, approve=True, reason="Compensation Committee member")
        engine.register_approval(decision)
        print(f"Approval {decision.request_id} -> {decision.status.value} (approved by {approver.user_id})")
    print_answer(
        "Admin re-asks after approval",
        engine.ask("What is the VP base salary band?", admin),
    )

    banner("8. Hallucination guardrail: question with no supporting source")
    print_answer(
        "Employee asks about something not in the corpus",
        engine.ask("What is our projected revenue for next year?", employee),
    )

    banner("9. Audit trail (last 5 events)")
    for event in audit_logger.read_all()[-5:]:
        print(f"  [{event['event_type']}] actor={event['actor']} role={event['role']}")


if __name__ == "__main__":
    main()
