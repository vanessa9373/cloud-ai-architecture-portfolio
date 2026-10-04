# Insurer Cloud Governance and Migration Assessment Lab

A portfolio lab for **Acme Mutual, a fictional insurer** preparing to assess 40 synthetic workloads
for migration to AWS. It combines a multi-account governance foundation (AWS Organizations,
SCPs, centralized CloudTrail) with a Python assessment pipeline (validation, dependencies,
advisory 7R recommendations, waves, projected costs).

> **Honesty labels.** All data is synthetic. Nothing here describes work for any employer.
> Costs are **projections** from stated assumptions, never realized savings. A deployed resource
> isn't "compliant" or "production-ready". Only captured evidence in `evidence/` counts as verified.

## Current status
Phase 1 (local data contract) is **verified**. Cloud phases are designed but **not deployed**.
See [docs/progress.md](docs/progress.md).

## Quick start (local, no AWS needed)
```bash
make setup      # Python 3.13 venv + package
make test       # 20 tests
make generate   # data/synthetic/workloads.{json,csv}
make validate
```

## Repository layout
```
assessment/            Python package `migassess` (CLI + tests)
data/synthetic/        Generated 40-workload inventory (JSON + CSV)
docs/                  Audit, architecture, roadmap, decisions, phase guides
evidence/              Captured outputs that back every "verified" claim
terraform/             (Phase 4+) infrastructure as code
```

## Docs
1. [Audit of the original outline](docs/00-attachment-audit.md)
2. [Architecture and acceptance criteria](docs/01-architecture.md)
3. [Roadmap, prerequisites, cleanup](docs/02-roadmap.md)
4. [Decisions and assumptions](docs/03-decisions-and-assumptions.md)
5. [Phase 1 guide](docs/phases/phase-1.md)
