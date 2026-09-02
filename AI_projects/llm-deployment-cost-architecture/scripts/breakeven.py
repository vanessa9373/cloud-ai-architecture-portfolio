#!/usr/bin/env python3
"""Finds the monthly-request volume at which self-hosting becomes cheaper
than the managed API, holding all other assumptions from scenarios.py fixed.

Self-hosted cost is mostly fixed (compute is sized for peak capacity, not
billed per request) while managed cost scales linearly with volume — so
there's a crossover point. This binary-searches for it.

Usage: python scripts/breakeven.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cost_model import WorkloadProfile, estimate_managed_api_cost, estimate_self_hosted_cost
from src.scenarios import BASE_WORKLOAD, MANAGED_API_ASSUMPTIONS, SELF_HOSTED_ASSUMPTIONS


def cost_gap(monthly_requests: int) -> float:
    """managed_cost - self_hosted_cost; negative once managed is more expensive."""
    workload = WorkloadProfile(
        monthly_requests=monthly_requests,
        avg_input_tokens=BASE_WORKLOAD.avg_input_tokens,
        avg_output_tokens=BASE_WORKLOAD.avg_output_tokens,
    )
    managed = estimate_managed_api_cost(workload, MANAGED_API_ASSUMPTIONS).total
    self_hosted = estimate_self_hosted_cost(workload, SELF_HOSTED_ASSUMPTIONS).total
    return self_hosted - managed  # positive => managed still cheaper


def find_breakeven(low: int = 1, high: int = 100_000_000) -> int | None:
    if cost_gap(high) > 0:
        return None  # self-hosted's fixed costs dominate so much it never crosses in range

    while high - low > 1:
        mid = (low + high) // 2
        if cost_gap(mid) > 0:
            low = mid
        else:
            high = mid
    return high


def main() -> None:
    breakeven = find_breakeven()
    print(f"Base scenario: {BASE_WORKLOAD.monthly_requests:,} requests/month")
    print(f"  Managed API cost:   ${estimate_managed_api_cost(BASE_WORKLOAD, MANAGED_API_ASSUMPTIONS).total:,.2f}/year")
    print(f"  Self-hosted cost:   ${estimate_self_hosted_cost(BASE_WORKLOAD, SELF_HOSTED_ASSUMPTIONS).total:,.2f}/year")
    print()
    if breakeven is None:
        print("Self-hosting does not become cheaper within the searched range (up to 100M requests/month)")
        print("under these engineering/compute assumptions — its fixed costs (engineering time, HA")
        print("redundancy) dominate regardless of volume. Self-hosting starts to compete only if those")
        print("fixed costs shrink relative to a much larger inference bill (e.g. many more GPUs already")
        print("amortized across other workloads).")
    else:
        print(f"Breakeven volume: ~{breakeven:,} requests/month")
        print("Below this, the managed API is cheaper; above it, self-hosting's largely-fixed cost base wins.")


if __name__ == "__main__":
    main()
