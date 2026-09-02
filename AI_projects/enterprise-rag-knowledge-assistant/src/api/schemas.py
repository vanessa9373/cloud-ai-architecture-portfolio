"""Request/response schemas for the API layer (pydantic if available, plain
dataclasses otherwise so the module still imports without FastAPI installed).
"""
from __future__ import annotations

try:
    from pydantic import BaseModel

    class QueryRequest(BaseModel):
        query: str
        user_id: str
        role: str

    class ApprovalDecisionRequest(BaseModel):
        approver_id: str
        approver_role: str
        approve: bool
        reason: str | None = None

except ImportError:  # pragma: no cover
    from dataclasses import dataclass

    @dataclass
    class QueryRequest:  # type: ignore[no-redef]
        query: str
        user_id: str
        role: str

    @dataclass
    class ApprovalDecisionRequest:  # type: ignore[no-redef]
        approver_id: str
        approver_role: str
        approve: bool
        reason: str | None = None
