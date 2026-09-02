"""Support workflow for the five production issue types this framework
watches for: model errors, latency, low-quality responses, prompt
regressions, and knowledge-source issues.

State machine: DETECTED -> TRIAGED -> [ESCALATED] -> ROOT_CAUSE_IDENTIFIED
-> MITIGATED -> RESOLVED, with a feedback loop that turns the incident into
durable prevention (a new eval scenario, a monitoring rule, etc.) rather
than letting it close as pure cleanup.
"""
from __future__ import annotations

import itertools
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum


class IssueType(str, Enum):
    MODEL_ERROR = "model_error"
    LATENCY = "latency"
    LOW_QUALITY_RESPONSE = "low_quality_response"
    PROMPT_REGRESSION = "prompt_regression"
    KNOWLEDGE_SOURCE_ISSUE = "knowledge_source_issue"


class Severity(str, Enum):
    SEV1 = "sev1"  # widespread, safety-relevant, or outage-equivalent
    SEV2 = "sev2"  # major quality/latency degradation, bounded scope
    SEV3 = "sev3"  # minor, low customer impact


class IncidentStatus(str, Enum):
    DETECTED = "detected"
    TRIAGED = "triaged"
    ESCALATED = "escalated"
    ROOT_CAUSE_IDENTIFIED = "root_cause_identified"
    MITIGATED = "mitigated"
    RESOLVED = "resolved"


# Escalation is required once severity reaches this level or above.
_ESCALATION_THRESHOLD = {Severity.SEV1: True, Severity.SEV2: True, Severity.SEV3: False}


@dataclass
class TimelineEntry:
    status: IncidentStatus
    note: str
    actor: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class Incident:
    incident_id: str
    issue_type: IssueType
    severity: Severity
    description: str
    status: IncidentStatus = IncidentStatus.DETECTED
    owner: str | None = None
    root_cause: str | None = None
    mitigation: str | None = None
    action_items: list[str] = field(default_factory=list)
    timeline: list[TimelineEntry] = field(default_factory=list)

    def _log(self, status: IncidentStatus, note: str, actor: str) -> None:
        self.status = status
        self.timeline.append(TimelineEntry(status=status, note=note, actor=actor))


class SupportWorkflow:
    def __init__(self) -> None:
        self._incidents: dict[str, Incident] = {}
        self._counter = itertools.count(1)

    def detect(self, issue_type: IssueType, severity: Severity, description: str, source: str = "monitoring") -> Incident:
        incident_id = f"inc-{next(self._counter):04d}-{uuid.uuid4().hex[:6]}"
        incident = Incident(incident_id=incident_id, issue_type=issue_type, severity=severity, description=description)
        incident._log(IncidentStatus.DETECTED, f"Detected via {source}: {description}", actor=source)
        self._incidents[incident_id] = incident
        return incident

    def triage(self, incident: Incident, owner: str, note: str = "") -> Incident:
        self._require_status(incident, IncidentStatus.DETECTED)
        incident.owner = owner
        incident._log(IncidentStatus.TRIAGED, note or f"Assigned to {owner}", actor=owner)
        if _ESCALATION_THRESHOLD[incident.severity]:
            incident._log(IncidentStatus.ESCALATED, f"Auto-escalated: severity {incident.severity.value}", actor="workflow")
        return incident

    def perform_root_cause_analysis(self, incident: Incident, root_cause: str, actor: str) -> Incident:
        self._require_status(incident, IncidentStatus.TRIAGED, IncidentStatus.ESCALATED)
        incident.root_cause = root_cause
        incident._log(IncidentStatus.ROOT_CAUSE_IDENTIFIED, root_cause, actor=actor)
        return incident

    def mitigate(self, incident: Incident, action: str, actor: str) -> Incident:
        self._require_status(incident, IncidentStatus.ROOT_CAUSE_IDENTIFIED)
        incident.mitigation = action
        incident._log(IncidentStatus.MITIGATED, action, actor=actor)
        return incident

    def resolve(self, incident: Incident, summary: str, actor: str) -> Incident:
        self._require_status(incident, IncidentStatus.MITIGATED)
        incident._log(IncidentStatus.RESOLVED, summary, actor=actor)
        return incident

    def add_feedback_loop_items(self, incident: Incident, action_items: list[str]) -> Incident:
        """Attaches durable-prevention follow-ups (new eval case, monitoring
        rule, rollback playbook update, ...). Callable at any stage, but
        meaningful once root cause is known."""
        incident.action_items.extend(action_items)
        return incident

    @staticmethod
    def _require_status(incident: Incident, *allowed: IncidentStatus) -> None:
        if incident.status not in allowed:
            raise ValueError(
                f"Incident {incident.incident_id} is '{incident.status.value}'; "
                f"expected one of {[s.value for s in allowed]}"
            )

    def open_incidents(self) -> list[Incident]:
        return [i for i in self._incidents.values() if i.status != IncidentStatus.RESOLVED]

    def get(self, incident_id: str) -> Incident | None:
        return self._incidents.get(incident_id)
