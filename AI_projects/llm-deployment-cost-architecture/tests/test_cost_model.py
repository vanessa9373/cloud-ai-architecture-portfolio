import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cost_model import (
    ManagedApiAssumptions,
    SelfHostedAssumptions,
    WorkloadProfile,
    compare,
    estimate_managed_api_cost,
    estimate_self_hosted_cost,
)


def base_workload():
    return WorkloadProfile(monthly_requests=500_000, avg_input_tokens=300, avg_output_tokens=300)


def test_annual_request_and_token_math():
    w = base_workload()
    assert w.annual_requests == 6_000_000
    assert w.annual_input_tokens == 1_800_000_000
    assert w.annual_output_tokens == 1_800_000_000


def test_managed_api_cost_scales_linearly_with_price():
    w = base_workload()
    cheap = ManagedApiAssumptions(price_input_per_mtok=1.0, price_output_per_mtok=1.0)
    expensive = ManagedApiAssumptions(price_input_per_mtok=2.0, price_output_per_mtok=2.0)
    cheap_total = estimate_managed_api_cost(w, cheap).total
    expensive_total = estimate_managed_api_cost(w, expensive).total
    assert expensive_total == cheap_total * 2


def test_managed_api_includes_support_overhead_only_when_nonzero():
    w = base_workload()
    no_overhead = ManagedApiAssumptions(price_input_per_mtok=1.0, price_output_per_mtok=1.0)
    with_overhead = ManagedApiAssumptions(price_input_per_mtok=1.0, price_output_per_mtok=1.0, annual_support_overhead=500)
    assert "support_overhead" not in estimate_managed_api_cost(w, no_overhead).line_items
    breakdown = estimate_managed_api_cost(w, with_overhead)
    assert breakdown.line_items["support_overhead"] == 500
    assert breakdown.total == estimate_managed_api_cost(w, no_overhead).total + 500


def test_self_hosted_cost_includes_all_line_items():
    w = base_workload()
    assumptions = SelfHostedAssumptions(
        gpu_instance_hourly_rate=1.0,
        gpu_instance_count=2,
        gpu_utilization_hours_per_year=8760,
        engineering_fte_fraction=0.35,
        fully_loaded_engineer_annual_cost=140_000,
        storage_annual_cost=1_200,
        monitoring_annual_cost=2_400,
        contingency_rate=0.05,
    )
    breakdown = estimate_self_hosted_cost(w, assumptions)
    assert breakdown.line_items["gpu_compute"] == round(1.0 * 2 * 8760, 2)
    assert breakdown.line_items["engineering_mlops"] == 49_000.0
    assert breakdown.total > breakdown.line_items["gpu_compute"] + breakdown.line_items["engineering_mlops"]


def test_compare_identifies_cheaper_option_and_multiple():
    w = base_workload()
    managed = ManagedApiAssumptions(price_input_per_mtok=0.8, price_output_per_mtok=4.0)
    self_hosted = SelfHostedAssumptions(
        gpu_instance_hourly_rate=1.006,
        gpu_instance_count=2,
        gpu_utilization_hours_per_year=8760,
        engineering_fte_fraction=0.35,
        fully_loaded_engineer_annual_cost=140_000,
        storage_annual_cost=1_200,
        monitoring_annual_cost=2_400,
    )
    comparison = compare(w, managed, self_hosted)
    assert comparison.cheaper == "Managed API"
    assert comparison.cost_multiple > 1.0
    assert comparison.savings == round(comparison.self_hosted.total - comparison.managed.total, 2)


def test_zero_requests_does_not_divide_by_zero():
    w = WorkloadProfile(monthly_requests=0, avg_input_tokens=300, avg_output_tokens=300)
    managed = ManagedApiAssumptions(price_input_per_mtok=1.0, price_output_per_mtok=1.0)
    breakdown = estimate_managed_api_cost(w, managed)
    assert breakdown.per_request(w.annual_requests) == 0.0
