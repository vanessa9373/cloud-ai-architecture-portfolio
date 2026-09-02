"""Parameterized cost model comparing a managed LLM API against self-hosting
an open-weight model, for a given monthly request volume.

Every number below is a named, documented assumption (see `scenarios.py` for
the defaults) rather than a hardcoded total — change any assumption and the
comparison recomputes. Nothing here calls an external pricing API; it's a
transparent estimator meant to make the tradeoff *legible*, not a quote.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WorkloadProfile:
    """Traffic and token-shape assumptions, independent of which deployment
    option is serving them."""

    monthly_requests: int
    avg_input_tokens: int
    avg_output_tokens: int

    @property
    def annual_requests(self) -> int:
        return self.monthly_requests * 12

    @property
    def annual_input_tokens(self) -> int:
        return self.annual_requests * self.avg_input_tokens

    @property
    def annual_output_tokens(self) -> int:
        return self.annual_requests * self.avg_output_tokens


@dataclass(frozen=True)
class ManagedApiAssumptions:
    price_input_per_mtok: float   # $ per 1,000,000 input tokens
    price_output_per_mtok: float  # $ per 1,000,000 output tokens
    annual_support_overhead: float = 0.0  # e.g. a paid support tier, integration time


@dataclass(frozen=True)
class SelfHostedAssumptions:
    gpu_instance_hourly_rate: float   # $/hr for one inference-serving GPU instance
    gpu_instance_count: int           # instances kept running for capacity + HA
    gpu_utilization_hours_per_year: float  # hours/year instances are actually billed (8760 = always-on)
    engineering_fte_fraction: float   # fraction of one fully-loaded engineer's time on MLOps for this service
    fully_loaded_engineer_annual_cost: float
    storage_annual_cost: float        # model weights, vector index, logs
    monitoring_annual_cost: float     # observability/logging tooling
    contingency_rate: float = 0.05    # buffer for security/compliance/incident overhead


@dataclass
class CostBreakdown:
    label: str
    line_items: dict[str, float]

    @property
    def total(self) -> float:
        return round(sum(self.line_items.values()), 2)

    def per_request(self, annual_requests: int) -> float:
        return round(self.total / annual_requests, 6) if annual_requests else 0.0


def estimate_managed_api_cost(workload: WorkloadProfile, assumptions: ManagedApiAssumptions) -> CostBreakdown:
    input_cost = (workload.annual_input_tokens / 1_000_000) * assumptions.price_input_per_mtok
    output_cost = (workload.annual_output_tokens / 1_000_000) * assumptions.price_output_per_mtok

    line_items = {
        "inference_input_tokens": round(input_cost, 2),
        "inference_output_tokens": round(output_cost, 2),
    }
    if assumptions.annual_support_overhead:
        line_items["support_overhead"] = round(assumptions.annual_support_overhead, 2)

    return CostBreakdown(label="Managed API", line_items=line_items)


def estimate_self_hosted_cost(workload: WorkloadProfile, assumptions: SelfHostedAssumptions) -> CostBreakdown:
    compute_cost = (
        assumptions.gpu_instance_hourly_rate
        * assumptions.gpu_instance_count
        * assumptions.gpu_utilization_hours_per_year
    )
    engineering_cost = assumptions.engineering_fte_fraction * assumptions.fully_loaded_engineer_annual_cost

    subtotal = compute_cost + engineering_cost + assumptions.storage_annual_cost + assumptions.monitoring_annual_cost
    contingency = subtotal * assumptions.contingency_rate

    line_items = {
        "gpu_compute": round(compute_cost, 2),
        "engineering_mlops": round(engineering_cost, 2),
        "storage": round(assumptions.storage_annual_cost, 2),
        "monitoring": round(assumptions.monitoring_annual_cost, 2),
        "contingency": round(contingency, 2),
    }
    return CostBreakdown(label="Self-Hosted", line_items=line_items)


@dataclass
class Comparison:
    workload: WorkloadProfile
    managed: CostBreakdown
    self_hosted: CostBreakdown

    @property
    def cheaper(self) -> str:
        return self.managed.label if self.managed.total <= self.self_hosted.total else self.self_hosted.label

    @property
    def savings(self) -> float:
        return round(abs(self.managed.total - self.self_hosted.total), 2)

    @property
    def cost_multiple(self) -> float:
        low = min(self.managed.total, self.self_hosted.total)
        high = max(self.managed.total, self.self_hosted.total)
        return round(high / low, 2) if low else 0.0


def compare(
    workload: WorkloadProfile,
    managed_assumptions: ManagedApiAssumptions,
    self_hosted_assumptions: SelfHostedAssumptions,
) -> Comparison:
    return Comparison(
        workload=workload,
        managed=estimate_managed_api_cost(workload, managed_assumptions),
        self_hosted=estimate_self_hosted_cost(workload, self_hosted_assumptions),
    )
