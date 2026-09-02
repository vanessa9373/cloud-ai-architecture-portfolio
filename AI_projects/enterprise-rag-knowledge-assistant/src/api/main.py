"""FastAPI surface for the RAG Knowledge Assistant.

Endpoints:
  POST /ingest                    - (re)index a directory of documents
  POST /query                     - ask a question, gated by RBAC + approval
  GET  /approvals                 - list pending approval requests
  POST /approvals/{id}/decision   - approve/reject a pending request
  GET  /audit                     - read the audit trail

Run with: uvicorn src.api.main:app --reload
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException

from ..access_control.approval import ApprovalQueue
from ..access_control.rbac import Principal, Role
from ..audit.logger import AuditLogger
from ..config import settings
from ..embeddings.embedder import get_embedder
from ..generation.answer import QueryEngine
from ..generation.llm_client import get_llm_client
from ..pipeline import ingest_directory
from ..retrieval.retriever import Retriever
from ..retrieval.vector_store import VectorStore
from .schemas import ApprovalDecisionRequest, QueryRequest

app = FastAPI(title="Enterprise RAG Knowledge Assistant")

_embedder = get_embedder(settings.llm_provider if settings.llm_provider != "anthropic" else "stub")
_store = VectorStore()
_retriever = Retriever(_store, _embedder, top_k=settings.top_k, min_similarity=settings.min_similarity)
_llm_client = get_llm_client(settings.llm_provider, settings.anthropic_model)
_approval_queue = ApprovalQueue()
_audit_logger = AuditLogger(settings.audit_log_path)
_engine = QueryEngine(_retriever, _llm_client, _approval_queue, _audit_logger, settings.max_answer_tokens)


@app.post("/ingest")
def ingest(directory: str = "data/sample_docs"):
    ingest_directory(directory, _embedder, settings, store=_store)
    return {"status": "ok", "stats": _store.stats()}


@app.post("/query")
def query(req: QueryRequest):
    try:
        role = Role(req.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Unknown role: {req.role}") from exc

    principal = Principal(user_id=req.user_id, role=role)
    answer = _engine.ask(req.query, principal)
    return {
        "query": answer.query,
        "answer": answer.text,
        "sources": answer.sources,
        "latency_ms": round(answer.latency_ms, 2),
        "pending_approval_id": answer.pending_approval.request_id if answer.pending_approval else None,
    }


@app.get("/approvals")
def list_approvals():
    return [
        {
            "request_id": r.request_id,
            "action": r.action,
            "requested_by": r.requested_by.user_id,
            "status": r.status.value,
            "payload": r.payload,
        }
        for r in _approval_queue.pending()
    ]


@app.post("/approvals/{request_id}/decision")
def decide_approval(request_id: str, decision: ApprovalDecisionRequest):
    try:
        approver_role = Role(decision.approver_role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Unknown role: {decision.approver_role}") from exc

    approver = Principal(user_id=decision.approver_id, role=approver_role)
    try:
        request = _approval_queue.decide(request_id, approver, decision.approve, decision.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (PermissionError, ValueError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    _engine.register_approval(request)
    _audit_logger.log(
        "approval_decided",
        approver.user_id,
        approver.role.value,
        request_id=request_id,
        decision=request.status.value,
        reason=decision.reason,
    )
    return {"request_id": request.request_id, "status": request.status.value}


@app.get("/audit")
def audit():
    return _audit_logger.read_all()
