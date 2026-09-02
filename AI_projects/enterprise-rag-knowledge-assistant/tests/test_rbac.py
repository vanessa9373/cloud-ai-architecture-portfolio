import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.access_control.approval import ApprovalQueue
from src.access_control.rbac import Principal, Role, allowed_classifications_for, can_access_classification, requires_approval


def test_guest_only_sees_public():
    assert allowed_classifications_for(Role.GUEST) == {"public"}


def test_admin_sees_everything():
    assert allowed_classifications_for(Role.ADMIN) == {"public", "internal", "confidential", "restricted"}


def test_employee_cannot_access_confidential():
    assert not can_access_classification(Role.EMPLOYEE, "confidential")
    assert can_access_classification(Role.EMPLOYEE, "internal")


def test_restricted_requires_approval_for_non_admin():
    assert requires_approval("answer_query", Role.MANAGER, "restricted")
    assert not requires_approval("answer_query", Role.ADMIN, "restricted")


def test_sensitive_action_always_requires_approval():
    assert requires_approval("delete_document", Role.ADMIN, "public")


def test_approval_queue_rejects_low_privilege_approver():
    queue = ApprovalQueue()
    requester = Principal(user_id="u1", role=Role.EMPLOYEE)
    req = queue.submit("export_documents", requester, {})
    low_priv_approver = Principal(user_id="u2", role=Role.EMPLOYEE)
    try:
        queue.decide(req.request_id, low_priv_approver, approve=True)
        assert False, "expected PermissionError"
    except PermissionError:
        pass


def test_approval_queue_allows_manager_to_approve():
    queue = ApprovalQueue()
    requester = Principal(user_id="u1", role=Role.EMPLOYEE)
    req = queue.submit("export_documents", requester, {})
    manager = Principal(user_id="u2", role=Role.MANAGER)
    decided = queue.decide(req.request_id, manager, approve=True)
    assert decided.status.value == "approved"


def test_cannot_decide_twice():
    queue = ApprovalQueue()
    requester = Principal(user_id="u1", role=Role.EMPLOYEE)
    req = queue.submit("export_documents", requester, {})
    manager = Principal(user_id="u2", role=Role.MANAGER)
    queue.decide(req.request_id, manager, approve=True)
    try:
        queue.decide(req.request_id, manager, approve=True)
        assert False, "expected ValueError"
    except ValueError:
        pass
