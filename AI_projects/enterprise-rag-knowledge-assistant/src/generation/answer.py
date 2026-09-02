"""Orchestrates a full query: RBAC filter -> retrieve -> approval gate ->
prompt -> generate -> attribute sources -> audit log.

This is the single entry point the API layer (and the demo script) call.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from ..access_control.approval import ApprovalQueue, ApprovalRequest
from ..access_control.rbac import Principal, requires_approval
from ..audit.logger import AuditLogger
from ..retrieval.retriever import Retriever
from .llm_client import LLMClient
from .prompt_builder import build_prompt


@dataclass
class Answer:
    query: str
    text: str
    sources: list[dict]
    latency_ms: float
    pending_approval: ApprovalRequest | None = None


class QueryEngine:
    def __init__(
        self,
        retriever: Retriever,
        llm_client: LLMClient,
        approval_queue: ApprovalQueue,
        audit_logger: AuditLogger,
        max_answer_tokens: int = 500,
    ):
        self.retriever = retriever
        self.llm_client = llm_client
        self.approval_queue = approval_queue
        self.audit_logger = audit_logger
        self.max_answer_tokens = max_answer_tokens
        self._approved_signatures: set[tuple[str, str, frozenset[str]]] = set()

    def register_approval(self, request: ApprovalRequest) -> None:
        """Called by the API/approval layer after a human approves a request,
        so a retry of the exact same query doesn't re-queue for approval."""
        from ..access_control.approval import ApprovalStatus

        if request.status != ApprovalStatus.APPROVED:
            return
        signature = (
            request.requested_by.user_id,
            request.action,
            frozenset(request.payload.get("chunk_ids", [])),
        )
        self._approved_signatures.add(signature)

    def ask(self, query: str, principal: Principal) -> Answer:
        start = time.perf_counter()
        self.audit_logger.log("query_submitted", principal.user_id, principal.role.value, query=query)

        results, retrieval_ms = self.retriever.retrieve(query, principal.role)
        self.audit_logger.log(
            "retrieval_completed",
            principal.user_id,
            principal.role.value,
            query=query,
            retrieved_chunk_ids=[r.chunk.chunk_id for r in results],
            retrieval_ms=round(retrieval_ms, 2),
        )

        top_classification = max(
            (r.chunk.classification for r in results),
            key=lambda c: ["public", "internal", "confidential", "restricted"].index(c),
            default="public",
        )
        action = "answer_restricted_query" if top_classification == "restricted" else "answer_query"
        chunk_signature = frozenset(r.chunk.chunk_id for r in results)
        signature = (principal.user_id, action, chunk_signature)

        if requires_approval(action, principal.role, top_classification) and signature not in self._approved_signatures:
            request = self.approval_queue.submit(
                action=action,
                requested_by=principal,
                payload={"query": query, "chunk_ids": sorted(chunk_signature)},
            )
            self.audit_logger.log(
                "approval_requested",
                principal.user_id,
                principal.role.value,
                request_id=request.request_id,
                action=action,
            )
            latency_ms = (time.perf_counter() - start) * 1000
            return Answer(
                query=query,
                text="This query touches restricted-classification content and requires human approval "
                f"before an answer can be generated (approval request: {request.request_id}).",
                sources=[],
                latency_ms=latency_ms,
                pending_approval=request,
            )

        system_prompt, user_prompt, sources = build_prompt(query, results)
        answer_text = self.llm_client.generate(system_prompt, user_prompt, max_tokens=self.max_answer_tokens)

        latency_ms = (time.perf_counter() - start) * 1000
        self.audit_logger.log(
            "answer_generated",
            principal.user_id,
            principal.role.value,
            query=query,
            source_chunk_ids=[s["chunk_id"] for s in sources],
            latency_ms=round(latency_ms, 2),
        )

        return Answer(query=query, text=answer_text, sources=sources, latency_ms=latency_ms)
