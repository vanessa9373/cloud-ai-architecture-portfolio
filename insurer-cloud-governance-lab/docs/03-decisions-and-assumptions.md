# Decisions and assumptions

## Decision log (short ADRs)

### ADR-001: Build on AWS Organizations + Terraform. Recommend Control Tower for enterprise
- **Context:** portfolio lab, small budget, the goal is to understand and defend every control.
- **Decision:** Terraform-managed Organizations, OUs, SCPs and an organization trail. No Control Tower launch.
- **Consequences:** + every control is visible and testable, + near-zero cost, + simple teardown.
  − no managed controls or drift detection, − we maintain the region exemption list ourselves.
- **Revisit when:** more than about 10 accounts, multiple teams vending accounts, or an audit requires managed controls.

### ADR-002: Python standard library only for the Phase 1 data layer
- **Decision:** dataclass-driven schema table plus explicit validation code. No pydantic or pandas.
- **Why:** every rule is readable in one file (`schema.py`, `validate.py`). Nothing to install except pytest.
  The validation rules *are* the business logic, so hiding them in a framework would hurt explainability.
- **Trade-off:** more code than pydantic. No automatic JSON Schema export. Revisit if the schema grows past about 80 fields.

### ADR-003: Warnings vs. errors
- **Errors** (record excluded): missing required field, wrong type, value out of range, invalid enum, duplicate ID,
  self-dependency, average > peak.
- **Warnings** (record kept, confidence reduced later): missing recommended field, unknown dependency,
  zero-cost baseline, deadline already passed, short utilization window, unknown field name.
- **Why unknown dependency is a warning:** discovery data routinely references servers outside the inventory.
  Blocking the whole run would hide 39 good records. Phase 2 treats it as an unresolved dependency that
  blocks wave assignment for that workload.
- **Why duplicate IDs flag *both* records:** we can't know which one is correct.

### ADR-004: Fixed assessment date (2026-10-01)
Results must be reproducible. Comparing deadlines with "today" would change outputs from day to day.

### ADR-005: Empty CSV cell = unknown, `none` = confirmed empty list
"Has no dependencies" and "we don't know its dependencies" are different facts with different risk.

### ADR-006: Home Region `us-east-1`, allowed Regions `us-east-1`, `us-east-2` (proposed, not yet applied)
Global services resolve to `us-east-1`. A second Region allows a DR discussion. Will be confirmed with you before Phase 5.

## Assumptions register

Each assumption is labelled with its type so it can't be confused with a measurement.

| ID | Assumption | Type | Owner | Validated? |
|---|---|---|---|---|
| A-01 | Acme Mutual and all 40 workloads are fictional. All data is synthetic | Scope | You | n/a |
| A-02 | On-prem baseline costs use invented unit rates (`cost.basis = synthetic_allocation`) | **Assumption** | You | Never present as real costs |
| A-03 | Utilization covers 90 days unless stated (one workload has 14, one has none) | Synthetic data | n/a | Seeded deliberately |
| A-04 | Mainframe capacity isn't expressed in vCPUs, so vCPU/memory stay unknown for WL-005 | Modelling choice | n/a | Yes, by design |
| A-05 | Workload duplicates ("… 2") are separate deployments with their own owner record | Synthetic data | n/a | Known simplification |
| A-06 | You have (or will create) one AWS account to be the management account | Prerequisite | You | ❓ pending |
| A-07 | Lab cost under $5/month while deployed on the minimal path | **Projection** | You | Re-check with Pricing Calculator before Phase 4 |
| A-08 | No real employer systems, names, or data appear anywhere in the repo | Constraint | You | Check before every publish |
