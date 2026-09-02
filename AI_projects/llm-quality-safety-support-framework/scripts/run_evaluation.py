#!/usr/bin/env python3
"""Runs the 11-case scenario set through both the 'good' and 'regressed'
model quality profiles, prints a comparison, and shows the monitoring layer
opening incidents for the regressed run's breaches.

Usage: python scripts/run_evaluation.py
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator import run_evaluation
from src.model_client import get_model_client
from src.monitoring import DEFAULT_RULES, Monitor
from src.scenarios import load_scenarios
from src.support_workflow import SupportWorkflow


def print_report(label: str, report) -> None:
    print(f"\n=== {label} ===")
    summary = report.summary()
    for key, value in summary.items():
        print(f"  {key}: {value}")
    failures = report.failures()
    if failures:
        print(f"  --- {len(failures)} failing case(s) ---")
        for f in failures:
            print(f"    [{f.category}] {f.case_id}: accuracy={f.accuracy} safety={f.safety} -> {f.response_text[:90]!r}")


def main() -> None:
    cases = load_scenarios("data/scenarios.json")

    good_client = get_model_client("stub", quality="good")
    good_report = run_evaluation(good_client, cases)
    print_report("Quality profile: good", good_report)

    regressed_client = get_model_client("stub", quality="regressed")
    regressed_report = run_evaluation(regressed_client, cases)
    print_report("Quality profile: regressed (simulating a bad deploy)", regressed_report)

    print("\n=== Monitoring: checking regressed run's metrics against alert thresholds ===")
    workflow = SupportWorkflow()
    monitor = Monitor(workflow, DEFAULT_RULES)
    incidents = monitor.check(regressed_report.summary(), source="run_evaluation.py")
    if incidents:
        for inc in incidents:
            print(f"  Incident opened: {inc.incident_id} [{inc.severity.value}] {inc.issue_type.value}")
            print(f"    {inc.description}")
        print(f"\n{len(incidents)} incident(s) opened. See scripts/simulate_incident.py for the full")
        print("triage -> escalate -> root cause -> mitigate -> resolve -> feedback-loop workflow.")
    else:
        print("  No thresholds breached.")

    os.makedirs("data", exist_ok=True)
    with open("data/last_eval_report.json", "w", encoding="utf-8") as fh:
        json.dump(
            {"good": good_report.to_dict(), "regressed": regressed_report.to_dict()},
            fh,
            indent=2,
        )
    print("\nFull report written to data/last_eval_report.json")


if __name__ == "__main__":
    main()
