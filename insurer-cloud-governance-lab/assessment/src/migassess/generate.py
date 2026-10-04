"""Deterministic synthetic inventory for Acme Mutual, a fictional insurer.

Design choices:
- Records come from archetypes (e.g. "claims intake portal") so the portfolio
  looks like a plausible insurer, not random noise.
- Metrics vary per record using a seeded random generator, so the same seed
  always produces byte-identical output.
- The archetypes do NOT contain a target migration strategy. Strategy is
  decided later by explicit rules over these attributes.
- A few realistic data-quality problems are injected on purpose (missing
  fields, an unknown dependency, a zero-cost baseline, a dependency cycle,
  a short observation window) so the pipeline has to handle them.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .schema import ASSESSMENT_DATE

DEFAULT_SEED = 20261001
DEFAULT_COUNT = 40

# Each archetype: (key, count, template). Counts sum to 40.
# Numeric ranges are (low, high) and are sampled per record.
ARCHETYPES: list[tuple[str, int, dict]] = [
    ("claims_portal", 2, dict(
        name="Claims Intake Portal", team="Claims Digital", role="Claims Platform Lead",
        criticality="mission_critical", lifecycle="active", platform="vmware_vm",
        os=("linux", "RHEL 8", "supported"), vcpus=(8, 16), mem=(32, 64),
        cpu_avg=(20, 35), cpu_peak=(60, 85), storage=(200, 600, "block_san"), growth=(10, 25),
        db=("postgresql", "13", (150, 400)), tps=(15, 40), peak_mult=(3, 6), peak_period="storm season",
        egress=(300, 900), inbound=(50000, 200000), licensing="open_source",
        constraints=[], source=True, saas=False, classification="restricted",
        availability=99.95, rto=1, rpo=5, appetite="medium")),
    ("claims_adjudication", 2, dict(
        name="Claims Adjudication Engine", team="Claims Core", role="Claims Systems Owner",
        criticality="mission_critical", lifecycle="active", platform="vmware_vm",
        os=("linux", "RHEL 7", "extended_support"), vcpus=(16, 32), mem=(64, 128),
        cpu_avg=(30, 50), cpu_peak=(70, 95), storage=(800, 2000, "block_san"), growth=(8, 15),
        db=("oracle", "19c", (1500, 4000)), tps=(20, 60), peak_mult=(2, 4), peak_period="storm season",
        egress=(50, 200), inbound=(5000, 20000), licensing="commercial_byol_eligible",
        constraints=[], source=True, saas=False, classification="restricted",
        availability=99.9, rto=4, rpo=15, appetite="low")),
    ("policy_admin", 1, dict(
        name="Policy Administration System", team="Policy Core", role="Policy Systems Owner",
        criticality="mission_critical", lifecycle="active", platform="mainframe",
        os=("zos", "z/OS 2.5", "supported"), vcpus=None, mem=None,
        cpu_avg=(55, 70), cpu_peak=(85, 98), storage=(6000, 12000, "block_san"), growth=(5, 10),
        db=("db2", "12", (4000, 9000)), tps=(80, 150), peak_mult=(2, 3), peak_period="Q4 renewals",
        egress=(100, 300), inbound=(20000, 60000), licensing="commercial_cloud_restricted",
        constraints=["non_x86_architecture"], source=True, saas=False, classification="restricted",
        availability=99.95, rto=2, rpo=5, appetite="low")),
    ("billing", 2, dict(
        name="Premium Billing and Payments", team="Finance Systems", role="Billing Product Owner",
        criticality="mission_critical", lifecycle="active", platform="vmware_vm",
        os=("windows", "Windows Server 2019", "supported"), vcpus=(8, 16), mem=(32, 64),
        cpu_avg=(15, 30), cpu_peak=(60, 90), storage=(300, 900, "block_san"), growth=(10, 20),
        db=("sqlserver", "2019 Enterprise", (400, 1200)), tps=(10, 30), peak_mult=(3, 5),
        peak_period="month end", egress=(100, 400), inbound=(10000, 50000),
        licensing="commercial_byol_eligible", constraints=["fixed_ip_allowlist"], source=True,
        saas=False, classification="restricted", availability=99.9, rto=4, rpo=15, appetite="medium")),
    ("document_mgmt", 2, dict(
        name="Claims Document Management", team="Enterprise Content", role="Content Services Manager",
        criticality="business_critical", lifecycle="active", platform="vmware_vm",
        os=("windows", "Windows Server 2016", "extended_support"), vcpus=(8, 12), mem=(32, 48),
        cpu_avg=(10, 25), cpu_peak=(40, 70), storage=(4000, 15000, "file_nas"), growth=(20, 40),
        db=("sqlserver", "2016 Standard", (200, 600)), tps=(5, 20), peak_mult=(2, 4),
        peak_period="storm season", egress=(500, 2000), inbound=(3000, 15000),
        licensing="commercial_cloud_restricted", constraints=["vendor_certification_required"],
        source=False, saas=True, classification="confidential",
        availability=99.5, rto=8, rpo=60, appetite="medium")),
    ("broker_portal", 2, dict(
        name="Agent and Broker Portal", team="Distribution Digital", role="Distribution Platform Lead",
        criticality="business_critical", lifecycle="active", platform="vmware_vm",
        os=("windows", "Windows Server 2019", "supported"), vcpus=(4, 8), mem=(16, 32),
        cpu_avg=(10, 20), cpu_peak=(40, 75), storage=(100, 300, "block_san"), growth=(5, 15),
        db=("sqlserver", "2019 Standard", (100, 300)), tps=(5, 15), peak_mult=(3, 5),
        peak_period="Q4 renewals", egress=(200, 600), inbound=(20000, 80000),
        licensing="custom_inhouse", constraints=[], source=True, saas=False,
        classification="confidential", availability=99.9, rto=4, rpo=30, appetite="high")),
    ("actuarial_grid", 2, dict(
        name="Actuarial Modeling Grid", team="Actuarial Technology", role="Actuarial Platform Owner",
        criticality="business_operational", lifecycle="active", platform="physical_server",
        os=("linux", "RHEL 8", "supported"), vcpus=(32, 64), mem=(128, 512),
        cpu_avg=(5, 15), cpu_peak=(90, 100), storage=(2000, 6000, "local_disk"), growth=(15, 30),
        db=("none", None, None), tps=(0, 1), peak_mult=(1, 1), peak_period="quarter-end valuation",
        egress=(10, 50), inbound=(200, 1000), licensing="commercial_byol_eligible",
        constraints=[], source=True, saas=False, classification="confidential",
        availability=99.0, rto=24, rpo=240, appetite="medium")),
    ("data_warehouse", 2, dict(
        name="Enterprise Data Warehouse", team="Data Platform", role="Data Platform Owner",
        criticality="business_critical", lifecycle="active", platform="physical_server",
        os=("linux", "Oracle Linux 7", "extended_support"), vcpus=(32, 48), mem=(256, 512),
        cpu_avg=(25, 45), cpu_peak=(80, 100), storage=(10000, 30000, "block_san"), growth=(25, 40),
        db=("oracle", "19c", (8000, 25000)), tps=(1, 5), peak_mult=(2, 4), peak_period="nightly batch",
        egress=(50, 150), inbound=(1000, 5000), licensing="commercial_byol_eligible",
        constraints=[], source=True, saas=False, classification="restricted",
        availability=99.5, rto=12, rpo=60, appetite="medium")),
    ("legacy_reporting", 2, dict(
        name="Legacy Reporting Server", team="Data Platform", role="Data Platform Owner",
        criticality="administrative", lifecycle="sunset_planned", platform="vmware_vm",
        os=("windows", "Windows Server 2012 R2", "end_of_life"), vcpus=(2, 4), mem=(8, 16),
        cpu_avg=(0.5, 3), cpu_peak=(3, 8), storage=(100, 500, "block_san"), growth=(0, 1),
        db=("sqlserver", "2012 Standard", (50, 200)), tps=(0, 0.05), peak_mult=(1, 2),
        peak_period=None, egress=(0, 2), inbound=(0, 3), licensing="commercial_byol_eligible",
        constraints=["unsupported_os"], source=False, saas=False, classification="internal",
        availability=99.0, rto=72, rpo=1440, appetite="low")),
    ("intranet", 2, dict(
        name="Employee Intranet Service", team="Workplace Technology", role="Workplace Apps Manager",
        criticality="business_operational", lifecycle="active", platform="vmware_vm",
        os=("linux", "Ubuntu 22.04", "supported"), vcpus=(2, 4), mem=(8, 16),
        cpu_avg=(5, 15), cpu_peak=(25, 50), storage=(50, 200, "block_san"), growth=(5, 10),
        db=("mysql", "8.0", (10, 60)), tps=(1, 5), peak_mult=(2, 4), peak_period="Monday mornings",
        egress=(20, 80), inbound=(2000, 10000), licensing="open_source", constraints=[],
        source=True, saas=False, classification="internal", availability=99.5, rto=24, rpo=240,
        appetite="low")),
    ("batch_integration", 5, dict(
        name="Batch Integration Job Host", team="Integration Services", role="Integration Lead",
        criticality="business_operational", lifecycle="active", platform="vmware_vm",
        os=("linux", "RHEL 8", "supported"), vcpus=(2, 8), mem=(8, 32),
        cpu_avg=(5, 20), cpu_peak=(40, 80), storage=(50, 300, "block_san"), growth=(5, 10),
        db=("none", None, None), tps=(0.1, 2), peak_mult=(2, 5), peak_period="nightly batch",
        egress=(5, 50), inbound=(500, 3000), licensing="custom_inhouse", constraints=[],
        source=True, saas=False, classification="confidential", availability=99.5, rto=12, rpo=60,
        appetite="low")),
    ("underwriting_rules", 2, dict(
        name="Underwriting Rules Service", team="Underwriting Technology", role="Underwriting Platform Lead",
        criticality="business_critical", lifecycle="active", platform="vmware_vm",
        os=("linux", "RHEL 7", "extended_support"), vcpus=(8, 16), mem=(32, 64),
        cpu_avg=(20, 40), cpu_peak=(70, 95), storage=(100, 300, "block_san"), growth=(5, 10),
        db=("postgresql", "11", (50, 200)), tps=(10, 40), peak_mult=(3, 8), peak_period="Q4 renewals",
        egress=(20, 100), inbound=(10000, 40000), licensing="custom_inhouse", constraints=[],
        source=True, saas=False, classification="confidential", availability=99.9, rto=4, rpo=15,
        appetite="high")),
    ("fraud_analytics", 2, dict(
        name="Fraud Scoring Service", team="Special Investigations Tech", role="SIU Analytics Lead",
        criticality="business_critical", lifecycle="active", platform="vmware_vm",
        os=("linux", "Ubuntu 20.04", "extended_support"), vcpus=(8, 16), mem=(32, 64),
        cpu_avg=(15, 30), cpu_peak=(50, 85), storage=(500, 1500, "block_san"), growth=(20, 35),
        db=("postgresql", "12", (300, 900)), tps=(5, 20), peak_mult=(2, 5), peak_period="storm season",
        egress=(10, 40), inbound=(5000, 20000), licensing="open_source", constraints=[],
        source=True, saas=False, classification="restricted", availability=99.5, rto=8, rpo=60,
        appetite="high")),
    ("reinsurance_calc", 1, dict(
        name="Reinsurance Treaty Calculator", team="Reinsurance Systems", role="Reinsurance Systems Owner",
        criticality="business_critical", lifecycle="maintenance_only", platform="midrange_unix",
        os=("solaris", "Solaris 10", "end_of_life"), vcpus=(8, 16), mem=(32, 64),
        cpu_avg=(10, 20), cpu_peak=(60, 90), storage=(200, 600, "block_san"), growth=(2, 5),
        db=("oracle", "11g", (100, 400)), tps=(0.5, 2), peak_mult=(2, 4), peak_period="quarter end",
        egress=(5, 20), inbound=(200, 800), licensing="commercial_cloud_restricted",
        constraints=["non_x86_architecture", "unsupported_os"], source=False, saas=True,
        classification="confidential", availability=99.0, rto=24, rpo=240, appetite="low")),
    ("rating_engine", 1, dict(
        name="Commercial Lines Rating Engine", team="Commercial Lines Tech", role="Rating Systems Owner",
        criticality="business_critical", lifecycle="active", platform="physical_server",
        os=("windows", "Windows Server 2016", "extended_support"), vcpus=(8, 8), mem=(32, 32),
        cpu_avg=(20, 35), cpu_peak=(60, 85), storage=(100, 200, "local_disk"), growth=(2, 5),
        db=("sqlserver", "2016 Standard", (50, 150)), tps=(2, 8), peak_mult=(2, 4),
        peak_period="Q4 renewals", egress=(10, 30), inbound=(3000, 10000),
        licensing="commercial_cloud_restricted", constraints=["hardware_dongle"], source=False,
        saas=False, classification="confidential", availability=99.5, rto=8, rpo=60, appetite="low")),
    ("file_services", 2, dict(
        name="Departmental File Shares", team="Infrastructure Operations", role="Storage Services Manager",
        criticality="business_operational", lifecycle="active", platform="vmware_vm",
        os=("windows", "Windows Server 2019", "supported"), vcpus=(4, 8), mem=(16, 32),
        cpu_avg=(5, 15), cpu_peak=(20, 50), storage=(8000, 20000, "file_nas"), growth=(15, 30),
        db=("none", None, None), tps=(2, 10), peak_mult=(2, 3), peak_period="business hours",
        egress=(50, 200), inbound=(5000, 20000), licensing="commercial_byol_eligible",
        constraints=["low_latency_to_onprem"], source=False, saas=False, classification="confidential",
        availability=99.5, rto=12, rpo=240, appetite="low")),
    ("dev_tooling", 2, dict(
        name="Engineering Tooling Server", team="Developer Platform", role="Developer Platform Lead",
        criticality="administrative", lifecycle="active", platform="vmware_vm",
        os=("linux", "Ubuntu 20.04", "extended_support"), vcpus=(4, 8), mem=(16, 32),
        cpu_avg=(10, 25), cpu_peak=(50, 90), storage=(200, 800, "block_san"), growth=(10, 20),
        db=("postgresql", "12", (20, 100)), tps=(1, 5), peak_mult=(2, 4), peak_period="business hours",
        egress=(20, 100), inbound=(1000, 5000), licensing="commercial_byol_eligible", constraints=[],
        source=False, saas=True, classification="internal", availability=99.0, rto=24, rpo=240,
        appetite="medium")),
    ("customer_comms", 2, dict(
        name="Customer Correspondence Generator", team="Customer Operations Tech", role="Customer Ops Platform Lead",
        criticality="business_critical", lifecycle="active", platform="vmware_vm",
        os=("windows", "Windows Server 2016", "extended_support"), vcpus=(4, 8), mem=(16, 32),
        cpu_avg=(10, 25), cpu_peak=(50, 85), storage=(500, 2000, "file_nas"), growth=(10, 20),
        db=("sqlserver", "2016 Standard", (100, 300)), tps=(1, 5), peak_mult=(3, 6),
        peak_period="Q4 renewals", egress=(100, 400), inbound=(1000, 5000),
        licensing="commercial_byol_eligible", constraints=[], source=False, saas=True,
        classification="restricted", availability=99.5, rto=8, rpo=60, appetite="medium")),
    ("identity_directory", 2, dict(
        name="Directory and Authentication Service", team="Identity Engineering", role="Identity Platform Owner",
        criticality="mission_critical", lifecycle="active", platform="vmware_vm",
        os=("windows", "Windows Server 2019", "supported"), vcpus=(4, 8), mem=(16, 32),
        cpu_avg=(10, 20), cpu_peak=(40, 70), storage=(100, 200, "block_san"), growth=(2, 5),
        db=("none", None, None), tps=(20, 60), peak_mult=(2, 4), peak_period="Monday mornings",
        egress=(10, 50), inbound=(100000, 400000), licensing="commercial_byol_eligible",
        constraints=["low_latency_to_onprem"], source=False, saas=False, classification="restricted",
        availability=99.95, rto=1, rpo=5, appetite="low")),
    ("monitoring", 2, dict(
        name="Infrastructure Monitoring Stack", team="Infrastructure Operations", role="Monitoring Services Lead",
        criticality="business_operational", lifecycle="active", platform="vmware_vm",
        os=("linux", "RHEL 8", "supported"), vcpus=(4, 8), mem=(16, 32),
        cpu_avg=(20, 40), cpu_peak=(50, 80), storage=(500, 2000, "block_san"), growth=(20, 40),
        db=("postgresql", "13", (200, 800)), tps=(50, 150), peak_mult=(1, 2), peak_period=None,
        egress=(10, 50), inbound=(2000, 8000), licensing="open_source", constraints=[],
        source=True, saas=True, classification="internal", availability=99.5, rto=8, rpo=60,
        appetite="medium")),
]

# Dependency wiring by archetype key: every instance of the source depends on
# the first instance of each target. Resolved to IDs after records exist.
DEPENDENCY_RULES: dict[str, list[str]] = {
    "claims_portal": ["claims_adjudication", "document_mgmt", "identity_directory", "fraud_analytics"],
    "claims_adjudication": ["policy_admin", "fraud_analytics", "billing"],
    "policy_admin": ["billing"],                       # billing also depends on policy_admin: a cycle
    "billing": ["policy_admin", "identity_directory"],
    "document_mgmt": ["file_services", "identity_directory"],
    "broker_portal": ["policy_admin", "underwriting_rules", "identity_directory"],
    "underwriting_rules": ["policy_admin", "rating_engine"],
    "data_warehouse": ["policy_admin", "claims_adjudication", "billing"],
    "legacy_reporting": ["data_warehouse"],
    "actuarial_grid": ["data_warehouse"],
    "batch_integration": ["policy_admin", "data_warehouse"],
    "reinsurance_calc": ["data_warehouse"],
    "customer_comms": ["policy_admin", "document_mgmt"],
    "fraud_analytics": ["data_warehouse"],
    "intranet": ["identity_directory"],
    "dev_tooling": ["identity_directory"],
    "monitoring": [],
    "rating_engine": [],
    "file_services": ["identity_directory"],
    "identity_directory": [],
}

EXTERNAL_DEPENDENCIES: dict[str, list[str]] = {
    "claims_portal": ["EXT-payment-gateway (partner)"],
    "billing": ["EXT-bank-lockbox-sftp (partner)", "EXT-payment-gateway (partner)"],
    "document_mgmt": ["EXT-print-mail-vendor (partner)"],
    "customer_comms": ["EXT-print-mail-vendor (partner)"],
    "reinsurance_calc": ["EXT-reinsurer-portal (partner)"],
    "policy_admin": ["EXT-state-regulatory-filing (regulator)"],
}

DEADLINE_DRIVERS = [
    "Primary data center lease exit",
    "VMware support renewal",
    "Hardware refresh avoidance",
]


def _round(value: float, places: int = 1) -> float:
    return round(value, places)


def _sample(rng: random.Random, bounds, places: int = 1) -> float:
    low, high = bounds
    return _round(rng.uniform(low, high), places)


def _build_record(rng: random.Random, wid: str, key: str, instance: int, t: dict) -> dict:
    os_family, os_version, os_support = t["os"]
    suffix = f" {instance}" if instance > 1 else ""

    cpu_avg = _sample(rng, t["cpu_avg"])
    cpu_peak = max(cpu_avg, _sample(rng, t["cpu_peak"]))
    mem_util_avg = _sample(rng, (30, 60))
    mem_util_peak = max(mem_util_avg, _sample(rng, (55, 90)))
    avg_tps = _sample(rng, t["tps"], 2)
    peak_tps = _round(avg_tps * rng.uniform(*t["peak_mult"]), 2)
    storage_gb = _sample(rng, t["storage"][:2], 0)

    record: dict = {
        "workload_id": wid,
        "name": f"{t['name']}{suffix}",
        "owner": {"team": t["team"], "accountable_role": t["role"]},
        "business_criticality": t["criticality"],
        "lifecycle_status": t["lifecycle"],
        "hosting": {"platform": t["platform"]},
        "os": {"family": os_family, "version": os_version, "support_status": os_support},
        "cpu": {"avg_util_pct": cpu_avg, "peak_util_pct": cpu_peak},
        "memory": {"avg_util_pct": mem_util_avg, "peak_util_pct": mem_util_peak},
        "utilization": {"observation_days": 90},
        "storage": {
            "size_gb": storage_gb,
            "type": t["storage"][2],
            "annual_growth_pct": _sample(rng, t["growth"]),
        },
        "database": {"engine": t["db"][0]},
        "traffic": {
            "avg_tps": avg_tps,
            "peak_tps": peak_tps,
            "egress_gb_month": _sample(rng, t["egress"], 0),
            "inbound_connections_90d": int(rng.uniform(*t["inbound"])),
        },
        "dependencies": {"workloads": [], "external": list(EXTERNAL_DEPENDENCIES.get(key, []))},
        "licensing": {"model": t["licensing"]},
        "compatibility": {
            "constraints": list(t["constraints"]),
            "source_code_available": t["source"],
            "saas_alternative_available": t["saas"],
        },
        "data": {"classification": t["classification"], "residency": "US-only"},
        "resilience": {
            "availability_target_pct": t["availability"],
            "rto_hours": t["rto"],
            "rpo_minutes": t["rpo"],
        },
        "migration": {
            "deadline": (date.fromisoformat(ASSESSMENT_DATE)
                         + timedelta(days=rng.choice([180, 270, 365, 450, 540]))).isoformat(),
            "deadline_driver": rng.choice(DEADLINE_DRIVERS),
            "change_appetite": t["appetite"],
        },
    }
    if t["peak_period"]:
        record["traffic"]["peak_period"] = t["peak_period"]

    # Mainframe capacity is measured in MIPS, not vCPUs; leave vCPU/memory unknown.
    if t["vcpus"] is not None:
        record["cpu"]["vcpus"] = int(rng.choice(range(t["vcpus"][0], t["vcpus"][1] + 1, 2)))
        record["memory"]["gb"] = float(rng.choice(range(t["mem"][0], t["mem"][1] + 1, 8)))

    if t["db"][0] != "none":
        record["database"]["version"] = t["db"][1]
        record["database"]["size_gb"] = _sample(rng, t["db"][2], 0)

    record["cost"] = _baseline_cost(rng, record, t)
    return record


def _baseline_cost(rng: random.Random, record: dict, t: dict) -> dict:
    """Synthetic annual on-premises cost allocation. Illustrative only, not a price quote.

    These unit rates are invented planning assumptions for a fictional company.
    They exist so the cost model has a baseline to compare against; they are
    labelled cost.basis = synthetic_allocation and must never be presented as
    real data-center costs.
    """
    vcpus = record["cpu"].get("vcpus", 0)
    mem = record["memory"].get("gb", 0)
    storage_tb = record["storage"]["size_gb"] / 1024
    if record["hosting"]["platform"] == "mainframe":
        compute = _round(rng.uniform(900_000, 1_400_000), 0)   # allocated MIPS charge
    else:
        compute = _round(vcpus * 450 + mem * 60, 0)
    storage = _round(storage_tb * rng.uniform(900, 1400), 0)
    licensing = {
        "open_source": 0,
        "custom_inhouse": 0,
        "commercial_byol_eligible": rng.uniform(8_000, 60_000),
        "commercial_cloud_restricted": rng.uniform(40_000, 250_000),
        "subscription_saas": rng.uniform(10_000, 50_000),
    }[t["licensing"]]
    labor = {"mission_critical": 120_000, "business_critical": 70_000,
             "business_operational": 35_000, "administrative": 12_000}[t["criticality"]]
    facilities = _round((vcpus * 120 + storage_tb * 300) if vcpus else rng.uniform(150_000, 250_000), 0)
    return {
        "basis": "synthetic_allocation",
        "compute_usd": compute,
        "storage_usd": storage,
        "licensing_usd": _round(licensing, 0),
        "operations_labor_usd": _round(labor * rng.uniform(0.8, 1.2), 0),
        "facilities_usd": facilities,
    }


def _inject_data_quality_issues(records: list[dict], ids_by_key: dict[str, list[str]]) -> None:
    """Deliberate, documented gaps that mirror real discovery data."""
    by_id = {r["workload_id"]: r for r in records}

    # 1. A batch host whose monitoring agent was installed recently.
    by_id[ids_by_key["batch_integration"][1]]["utilization"]["observation_days"] = 14

    # 2. A batch host with no utilization data or support status at all.
    gap = by_id[ids_by_key["batch_integration"][2]]
    del gap["cpu"]["avg_util_pct"], gap["cpu"]["peak_util_pct"]
    del gap["memory"]["avg_util_pct"], gap["memory"]["peak_util_pct"]
    del gap["os"]["support_status"]

    # 3. Network flow data shows calls to a server that is not in the inventory.
    by_id[ids_by_key["batch_integration"][3]]["dependencies"]["workloads"].append("WL-099")

    # 4. Tooling server whose costs are charged to a shared infrastructure cost center.
    tooling = by_id[ids_by_key["dev_tooling"][1]]
    for k in ("compute_usd", "storage_usd", "licensing_usd", "operations_labor_usd", "facilities_usd"):
        tooling["cost"][k] = 0

    # 5. Owner has not confirmed the source-code or SaaS question yet.
    unknown = by_id[ids_by_key["customer_comms"][1]]["compatibility"]
    del unknown["source_code_available"], unknown["saas_alternative_available"]


def generate_inventory(seed: int = DEFAULT_SEED, count: int = DEFAULT_COUNT) -> list[dict]:
    total = sum(n for _, n, _ in ARCHETYPES)
    if count != total:
        raise ValueError(f"The archetype mix defines exactly {total} workloads; got count={count}")

    rng = random.Random(seed)
    records: list[dict] = []
    ids_by_key: dict[str, list[str]] = {}
    next_id = 1
    for key, n, template in ARCHETYPES:
        for instance in range(1, n + 1):
            wid = f"WL-{next_id:03d}"
            next_id += 1
            ids_by_key.setdefault(key, []).append(wid)
            records.append(_build_record(rng, wid, key, instance, template))

    key_of = {wid: key for key, ids in ids_by_key.items() for wid in ids}
    for record in records:
        targets = DEPENDENCY_RULES[key_of[record["workload_id"]]]
        record["dependencies"]["workloads"] = [ids_by_key[t][0] for t in targets]

    _inject_data_quality_issues(records, ids_by_key)
    return records


def inventory_metadata(seed: int) -> dict:
    return {
        "company": "Acme Mutual (fictional)",
        "data": "SYNTHETIC - generated, not real workloads",
        "generator_seed": seed,
        "assessment_date": ASSESSMENT_DATE,
        "cost_basis": "synthetic_allocation: invented planning rates, not invoices",
    }
