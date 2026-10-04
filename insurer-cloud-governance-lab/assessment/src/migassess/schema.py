"""The workload data contract.

Every field a workload record may contain is declared once in FIELDS. The
validator, the CSV importer/exporter, and the docs all read this table, so a
field's rules live in exactly one place.

Levels:
  required     - missing value is an ERROR (record cannot be assessed)
  recommended  - missing value is a WARNING (assessment continues, confidence drops)
  optional     - missing value is fine
"""

from __future__ import annotations

from dataclasses import dataclass

# The assessment date is fixed so results are reproducible. Deadlines are
# compared against this date, never against "today".
ASSESSMENT_DATE = "2026-10-01"

ID_PATTERN = r"^WL-\d{3}$"

ENUMS: dict[str, tuple[str, ...]] = {
    "business_criticality": (
        "mission_critical",      # outage stops revenue or regulatory obligations
        "business_critical",     # outage causes significant customer/business impact
        "business_operational",  # outage degrades internal work
        "administrative",        # outage is an inconvenience
    ),
    "lifecycle_status": ("active", "maintenance_only", "sunset_planned"),
    "hosting_platform": (
        "vmware_vm",
        "physical_server",
        "mainframe",
        "midrange_unix",
        "vendor_hosted",
    ),
    "os_family": ("linux", "windows", "aix", "solaris", "zos", "vendor_managed"),
    "os_support_status": ("supported", "extended_support", "end_of_life"),
    "storage_type": ("block_san", "file_nas", "local_disk", "none"),
    "db_engine": ("none", "postgresql", "mysql", "sqlserver", "oracle", "db2", "other"),
    "licensing_model": (
        "open_source",
        "commercial_byol_eligible",     # vendor terms allow running on AWS
        "commercial_cloud_restricted",  # vendor terms restrict or forbid cloud use
        "subscription_saas",
        "custom_inhouse",
    ),
    "compatibility_constraint": (
        "hardware_dongle",
        "fixed_ip_allowlist",
        "low_latency_to_onprem",
        "non_x86_architecture",
        "vendor_certification_required",
        "unsupported_os",
    ),
    "data_classification": ("public", "internal", "confidential", "restricted"),
    "change_appetite": ("low", "medium", "high"),
    "cost_basis": ("synthetic_allocation", "invoice", "estimate"),
}


@dataclass(frozen=True)
class Field:
    path: str            # dotted path, e.g. "cpu.peak_util_pct"
    kind: str            # str | int | float | bool | date | enum | list
    level: str           # required | recommended | optional
    enum: str | None = None       # key into ENUMS for kind="enum" or list items
    minimum: float | None = None
    maximum: float | None = None
    description: str = ""


FIELDS: tuple[Field, ...] = (
    # Identity and ownership
    Field("workload_id", "str", "required", description="Unique ID, format WL-###"),
    Field("name", "str", "required"),
    Field("owner.team", "str", "required", description="Team accountable for the workload"),
    Field("owner.accountable_role", "str", "required", description="Role, not a person's name"),
    Field("business_criticality", "enum", "required", enum="business_criticality"),
    Field("lifecycle_status", "enum", "required", enum="lifecycle_status"),
    # Platform
    Field("hosting.platform", "enum", "required", enum="hosting_platform"),
    Field("os.family", "enum", "required", enum="os_family"),
    Field("os.version", "str", "recommended"),
    Field("os.support_status", "enum", "recommended", enum="os_support_status"),
    # Utilization (percentages are 0-100 over the observation window)
    Field("cpu.vcpus", "int", "recommended", minimum=1, maximum=448),
    Field("cpu.avg_util_pct", "float", "recommended", minimum=0, maximum=100),
    Field("cpu.peak_util_pct", "float", "recommended", minimum=0, maximum=100),
    Field("memory.gb", "float", "recommended", minimum=0.5, maximum=24576),
    Field("memory.avg_util_pct", "float", "recommended", minimum=0, maximum=100),
    Field("memory.peak_util_pct", "float", "recommended", minimum=0, maximum=100),
    Field("utilization.observation_days", "int", "recommended", minimum=1, maximum=730,
          description="How many days of monitoring the utilization figures cover"),
    # Storage
    Field("storage.size_gb", "float", "recommended", minimum=0),
    Field("storage.type", "enum", "recommended", enum="storage_type"),
    Field("storage.annual_growth_pct", "float", "recommended", minimum=-100, maximum=1000),
    # Database
    Field("database.engine", "enum", "required", enum="db_engine"),
    Field("database.version", "str", "optional"),
    Field("database.size_gb", "float", "optional", minimum=0),
    # Traffic
    Field("traffic.avg_tps", "float", "recommended", minimum=0,
          description="Average transactions per second"),
    Field("traffic.peak_tps", "float", "recommended", minimum=0),
    Field("traffic.peak_period", "str", "optional", description="e.g. 'Q4 renewals'"),
    Field("traffic.egress_gb_month", "float", "recommended", minimum=0,
          description="Data sent out to users/partners per month; drives transfer cost"),
    Field("traffic.inbound_connections_90d", "int", "recommended", minimum=0,
          description="Distinct inbound connections in the last 90 days; retirement evidence"),
    # Dependencies
    Field("dependencies.workloads", "list", "required",
          description="IDs of in-scope workloads this workload calls"),
    Field("dependencies.external", "list", "optional",
          description="Out-of-scope systems (partners, SaaS, on-prem services)"),
    # Licensing and compatibility
    Field("licensing.model", "enum", "required", enum="licensing_model"),
    Field("licensing.notes", "str", "optional"),
    Field("compatibility.constraints", "list", "optional", enum="compatibility_constraint"),
    Field("compatibility.source_code_available", "bool", "recommended"),
    Field("compatibility.saas_alternative_available", "bool", "recommended"),
    # Data and resilience
    Field("data.classification", "enum", "required", enum="data_classification"),
    Field("data.residency", "str", "recommended", description="e.g. 'US-only'"),
    Field("resilience.availability_target_pct", "float", "recommended", minimum=90, maximum=99.999),
    Field("resilience.rto_hours", "float", "recommended", minimum=0),
    Field("resilience.rpo_minutes", "float", "recommended", minimum=0),
    # Current cost baseline (annual, USD). Synthetic assumptions, not invoices.
    Field("cost.basis", "enum", "required", enum="cost_basis"),
    Field("cost.compute_usd", "float", "recommended", minimum=0),
    Field("cost.storage_usd", "float", "recommended", minimum=0),
    Field("cost.licensing_usd", "float", "recommended", minimum=0),
    Field("cost.operations_labor_usd", "float", "recommended", minimum=0),
    Field("cost.facilities_usd", "float", "recommended", minimum=0,
          description="Allocated power, space, cooling, network"),
    # Migration context
    Field("migration.deadline", "date", "recommended"),
    Field("migration.deadline_driver", "str", "optional"),
    Field("migration.change_appetite", "enum", "recommended", enum="change_appetite",
          description="Owner's appetite for application change during migration"),
    Field("notes", "str", "optional"),
)

FIELDS_BY_PATH: dict[str, Field] = {f.path: f for f in FIELDS}

COST_FIELDS = tuple(f.path for f in FIELDS if f.path.startswith("cost.") and f.kind == "float")
