"""Human-approval workflow for sensitive actions.

Sensitive requests (see `rbac.SENSITIVE_ACTIONS`) are not executed inline —
they are queued, and a human with sufficient privilege must approve or
reject them before the action (e.g. answering a restricted-tier query,
exporting documents) proceeds. This is an in-memory reference
implementation; a production system would back this with a database and
notify approvers (Slack/email) instead of requiring a poll.
"""
from __future__ import annotations

import itertools
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum

from .rbac import Principal, Role


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class ApprovalRequest:
    request_id: str
    action: str
    requested_by: Principal
    payload: dict
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: float = field(default_factory=time.time)
    resolved_by: str | None = None
    resolved_at: float | None = None
    reason: str | None = None


class ApprovalQueue:
    _MIN_APPROVER_ROLE = Role.MANAGER

    def __init__(self) -> None:
        self._requests: dict[str, ApprovalRequest] = {}
        self._counter = itertools.count(1)

    def submit(self, action: str, requested_by: Principal, payload: dict) -> ApprovalRequest:
        request_id = f"appr-{next(self._counter):04d}-{uuid.uuid4().hex[:6]}"
        request = ApprovalRequest(request_id=request_id, action=action, requested_by=requested_by, payload=payload)
        self._requests[request_id] = request
        return request

    def pending(self) -> list[ApprovalRequest]:
        return [r for r in self._requests.values() if r.status == ApprovalStatus.PENDING]

    def get(self, request_id: str) -> ApprovalRequest | None:
        return self._requests.get(request_id)

    def decide(self, request_id: str, approver: Principal, approve: bool, reason: str | None = None) -> ApprovalRequest:
        request = self._requests.get(request_id)
        if request is None:
            raise KeyError(f"Unknown approval request: {request_id}")
        if self._role_rank(approver.role) < self._role_rank(self._MIN_APPROVER_ROLE):
            raise PermissionError(f"Role {approver.role} is not authorized to approve requests")
        if request.status != ApprovalStatus.PENDING:
            raise ValueError(f"Request {request_id} already resolved as {request.status}")

        request.status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
        request.resolved_by = approver.user_id
        request.resolved_at = time.time()
        request.reason = reason
        return request

    @staticmethod
    def _role_rank(role: Role) -> int:
        order = [Role.GUEST, Role.EMPLOYEE, Role.MANAGER, Role.ADMIN]
        return order.index(role)
