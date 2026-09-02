"""Role-based access control for document classifications and actions.

Every retrieval call is filtered by role *before* chunks reach the LLM —
the model never sees content a role isn't entitled to, rather than relying
on prompt instructions to withhold it after the fact.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Role(str, Enum):
    GUEST = "guest"
    EMPLOYEE = "employee"
    MANAGER = "manager"
    ADMIN = "admin"


# Ordered narrowest -> broadest. A role may read its own tier and every
# tier below it.
_CLASSIFICATION_TIERS = ["public", "internal", "confidential", "restricted"]

_ROLE_MAX_TIER: dict[Role, str] = {
    Role.GUEST: "public",
    Role.EMPLOYEE: "internal",
    Role.MANAGER: "confidential",
    Role.ADMIN: "restricted",
}

# Actions that must go through the human-approval workflow regardless of
# role, because they are irreversible, high-blast-radius, or touch
# restricted material.
SENSITIVE_ACTIONS = {
    "answer_restricted_query",
    "export_documents",
    "delete_document",
    "modify_access_policy",
}


def allowed_classifications_for(role: Role) -> set[str]:
    max_tier = _ROLE_MAX_TIER[role]
    cutoff = _CLASSIFICATION_TIERS.index(max_tier)
    return set(_CLASSIFICATION_TIERS[: cutoff + 1])


def can_access_classification(role: Role, classification: str) -> bool:
    return classification in allowed_classifications_for(role)


@dataclass(frozen=True)
class Principal:
    """The authenticated caller making a request."""

    user_id: str
    role: Role
    department: str | None = None


def requires_approval(action: str, role: Role, classification: str | None = None) -> bool:
    if action in SENSITIVE_ACTIONS:
        return True
    if classification == "restricted" and role != Role.ADMIN:
        return True
    return False
