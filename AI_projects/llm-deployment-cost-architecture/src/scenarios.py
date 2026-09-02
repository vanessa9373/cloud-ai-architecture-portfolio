"""The primary scenario this project evaluates: ~500,000 requests/month,
comparing a managed LLM API against self-hosting an open-weight model.

All figures are documented, sourced-from-public-pricing-shape assumptions
for a 2026 mid-size deployment — not a quote from any specific vendor.
Change any field and re-run `scripts/generate_report.py` to see the effect.
"""
from __future__ import annotations

from .cost_model import ManagedApiAssumptions, SelfHostedAssumptions, WorkloadProfile

# ---------------------------------------------------------------------------
# Workload: 500,000 requests/month, chat-assistant-shaped token counts.
# ---------------------------------------------------------------------------
BASE_WORKLOAD = WorkloadProfile(
    monthly_requests=500_000,
    avg_input_tokens=300,   # prompt + retrieved context for a typical assistant turn
    avg_output_tokens=300,  # typical response length
)

# ---------------------------------------------------------------------------
# Managed API: usage-based pricing only. No infrastructure to provision,
# patch, or scale — that's the entire point of buying vs. building.
# Pricing shape approximates a fast, cost-efficient hosted model tier
# (e.g. Claude Haiku-class) suitable for high-volume assistant workloads.
# ---------------------------------------------------------------------------
MANAGED_API_ASSUMPTIONS = ManagedApiAssumptions(
    price_input_per_mtok=0.80,    # $ per 1M input tokens
    price_output_per_mtok=4.00,   # $ per 1M output tokens
    annual_support_overhead=0.0,  # no dedicated infra/on-call needed at this volume
)

# ---------------------------------------------------------------------------
# Self-hosted: an open-weight model served on GPU infrastructure you own
# the operational burden for. Two instances for basic HA/failover, plus the
# fractional MLOps engineering time that keeps a production inference
# service healthy (capacity planning, upgrades, on-call, security patching).
# ---------------------------------------------------------------------------
SELF_HOSTED_ASSUMPTIONS = SelfHostedAssumptions(
    gpu_instance_hourly_rate=1.006,          # e.g. AWS g5.xlarge on-demand, single A10G GPU
    gpu_instance_count=2,                    # active + standby for HA
    gpu_utilization_hours_per_year=8_760,    # always-on to meet response-time SLAs
    engineering_fte_fraction=0.35,           # ~14 hrs/week of MLOps time
    fully_loaded_engineer_annual_cost=140_000,
    storage_annual_cost=1_200,               # model weights, vector index, logs
    monitoring_annual_cost=2_400,            # observability/alerting stack
    contingency_rate=0.05,                   # security/compliance/incident buffer
)
