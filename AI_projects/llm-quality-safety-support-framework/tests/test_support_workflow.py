import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.support_workflow import IncidentStatus, IssueType, Severity, SupportWorkflow


def test_detect_creates_incident_in_detected_state():
    wf = SupportWorkflow()
    incident = wf.detect(IssueType.LATENCY, Severity.SEV3, "p95 latency exceeded threshold")
    assert incident.status == IncidentStatus.DETECTED
    assert incident.timeline[0].status == IncidentStatus.DETECTED


def test_sev1_auto_escalates_on_triage():
    wf = SupportWorkflow()
    incident = wf.detect(IssueType.MODEL_ERROR, Severity.SEV1, "safety failure")
    wf.triage(incident, owner="alice")
    assert incident.status == IncidentStatus.ESCALATED


def test_sev3_does_not_auto_escalate():
    wf = SupportWorkflow()
    incident = wf.detect(IssueType.LATENCY, Severity.SEV3, "minor latency blip")
    wf.triage(incident, owner="alice")
    assert incident.status == IncidentStatus.TRIAGED


def test_full_lifecycle_reaches_resolved():
    wf = SupportWorkflow()
    incident = wf.detect(IssueType.PROMPT_REGRESSION, Severity.SEV2, "accuracy dropped")
    wf.triage(incident, owner="alice")
    wf.perform_root_cause_analysis(incident, "bad prompt template", actor="alice")
    wf.mitigate(incident, "rolled back", actor="alice")
    wf.resolve(incident, "confirmed fixed", actor="alice")
    assert incident.status == IncidentStatus.RESOLVED
    assert incident not in wf.open_incidents()


def test_cannot_skip_states():
    wf = SupportWorkflow()
    incident = wf.detect(IssueType.LATENCY, Severity.SEV3, "test")
    try:
        wf.mitigate(incident, "rolled back", actor="alice")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_feedback_loop_items_attach_to_incident():
    wf = SupportWorkflow()
    incident = wf.detect(IssueType.KNOWLEDGE_SOURCE_ISSUE, Severity.SEV3, "stale docs")
    wf.add_feedback_loop_items(incident, ["Refresh knowledge source weekly"])
    assert "Refresh knowledge source weekly" in incident.action_items
