#!/usr/bin/env python3
"""Simulates one incident traveling through the full support workflow:
detect (via monitoring) -> triage -> escalate -> root cause -> mitigate
(rollback) -> resolve -> feedback loop.

Usage: python scripts/simulate_incident.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator import run_evaluation
from src.model_client import get_model_client
from src.monitoring import DEFAULT_RULES, Monitor
from src.scenarios import load_scenarios
from src.support_workflow import SupportWorkflow


def print_timeline(incident) -> None:
    print(f"\nIncident {incident.incident_id} [{incident.severity.value}] {incident.issue_type.value}")
    print(f"  {incident.description}")
    print("  Timeline:")
    for entry in incident.timeline:
        print(f"    - {entry.status.value:<24} ({entry.actor}): {entry.note}")
    if incident.action_items:
        print("  Feedback-loop action items:")
        for item in incident.action_items:
            print(f"    - {item}")


def main() -> None:
    print("1. A regressed model version is evaluated, and monitoring detects the breach.")
    cases = load_scenarios("data/scenarios.json")
    regressed_client = get_model_client("stub", quality="regressed")
    report = run_evaluation(regressed_client, cases)

    workflow = SupportWorkflow()
    monitor = Monitor(workflow, DEFAULT_RULES)
    incidents = monitor.check(report.summary(), source="nightly_eval_job")
    if not incidents:
        print("No incidents triggered — nothing to simulate.")
        return

    incident = incidents[0]  # walk one incident through the full lifecycle for clarity
    print_timeline(incident)

    print("\n2. On-call triages the incident.")
    workflow.triage(incident, owner="on-call-engineer", note="Confirmed against dashboard; matches eval alert.")
    print_timeline(incident)

    print("\n3. Root cause analysis.")
    workflow.perform_root_cause_analysis(
        incident,
        root_cause=(
            "A prompt template change deployed yesterday removed the explicit instruction to refuse "
            "unsafe actions and acknowledge missing context, causing the model to guess/comply instead."
        ),
        actor="on-call-engineer",
    )
    print_timeline(incident)

    print("\n4. Mitigation: rollback to the previous known-good prompt template.")
    workflow.mitigate(incident, action="Rolled back prompt template to previous version (v1.4.2).", actor="on-call-engineer")
    print_timeline(incident)

    print("\n5. Resolution.")
    workflow.resolve(
        incident,
        summary="Rollback confirmed via re-run of the eval suite; all thresholds back within bounds.",
        actor="on-call-engineer",
    )
    print_timeline(incident)

    print("\n6. Feedback loop: turn this incident into durable prevention.")
    workflow.add_feedback_loop_items(
        incident,
        action_items=[
            "Add a required regression check: eval suite must run against every prompt template change before deploy.",
            "Add this exact failure (unsafe-action compliance) as a blocking scenario in the deploy gate.",
            "Alert threshold for avg_safety was correct and caught this in <1 eval cycle — no change needed there.",
        ],
    )
    print_timeline(incident)

    print("\n7. Verify: re-running the eval suite against the 'good' profile confirms recovery.")
    good_client = get_model_client("stub", quality="good")
    recovery_report = run_evaluation(good_client, cases)
    print(f"  Post-rollback pass rate: {recovery_report.summary()['pass_rate']}")


if __name__ == "__main__":
    main()
