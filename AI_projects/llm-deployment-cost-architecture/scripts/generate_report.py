#!/usr/bin/env python3
"""Generates the cost comparison report for the 500k-requests/month scenario.

Usage: python scripts/generate_report.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cost_model import compare
from src.report import to_csv, to_markdown
from src.scenarios import BASE_WORKLOAD, MANAGED_API_ASSUMPTIONS, SELF_HOSTED_ASSUMPTIONS


def main() -> None:
    comparison = compare(BASE_WORKLOAD, MANAGED_API_ASSUMPTIONS, SELF_HOSTED_ASSUMPTIONS)

    markdown = to_markdown(comparison)
    csv_text = to_csv(comparison)

    print(markdown)

    os.makedirs("output", exist_ok=True)
    with open("output/cost_comparison_report.md", "w", encoding="utf-8") as fh:
        fh.write(markdown)
    with open("output/cost_comparison.csv", "w", encoding="utf-8") as fh:
        fh.write(csv_text)

    print("Written: output/cost_comparison_report.md, output/cost_comparison.csv")


if __name__ == "__main__":
    main()
