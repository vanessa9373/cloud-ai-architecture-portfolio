# Phase 1: Foundation and workload data contract

## A. What we are building and why
A reproducible repository and the **data contract** for the assessment: a schema for workload
records, a deterministic generator for 40 synthetic workloads, JSON and CSV import, and a validator that
separates *unusable* data (errors) from *incomplete* data (warnings).

Why first: every later output (7R recommendations, waves, cost) is only as good as its input. If you
can't say exactly which fields are known, missing or contradictory, you can't defend a recommendation.

## B. Concepts in plain English
- **Schema / data contract:** an agreement on which fields exist, their types, allowed values, and which
  are mandatory. Ours lives in one table (`FIELDS` in `schema.py`).
- **Required vs. recommended:** required = can't assess without it (for example data classification).
  Recommended = can assess, but with less confidence (for example CPU peak).
- **Unknown ≠ zero:** a missing CPU value isn't 0% CPU. We never fill gaps with guesses.
- **Deterministic generation:** a seeded random generator gives identical output every run, so anyone can
  reproduce your results and the tests stay stable.
- **Referential integrity:** a dependency must point to a workload that exists. If it doesn't, that's
  an unknown dependency (a real migration risk: you might move an app and break a caller you didn't know about).
- **Exit codes:** 0 = fine, 1 = data invalid, 2 = command couldn't run. Scripts and CI depend on these.

## C. Inputs and prerequisites
Python ≥ 3.11 (we use Homebrew 3.13), git, no AWS access, no cost.

## D. Files
| File | Role |
|---|---|
| `assessment/src/migassess/schema.py` | Field table, enums, fixed assessment date |
| `assessment/src/migassess/io.py` | JSON/CSV load and save, flatten/unflatten dotted paths |
| `assessment/src/migassess/validate.py` | Type coercion, per-record and cross-record checks |
| `assessment/src/migassess/generate.py` | 20 insurer archetypes → 40 workloads, dependency wiring, seeded data gaps |
| `assessment/src/migassess/cli.py` | `generate`, `validate`, `convert` commands |
| `assessment/tests/test_phase1.py` | 20 acceptance tests |
| `data/synthetic/workloads.{json,csv}` | Generated inventory (committed so reviewers needn't run code) |
| `evidence/phase-1/*` | Captured test output, validation report, checksums |
| `Makefile` | `setup`, `test`, `generate`, `validate`, `evidence` |

Read the code in this order: `schema.py` → `validate.py` → `generate.py` → `cli.py` → tests.

## E. Commands (run from the repository root, `insurer-cloud-governance-lab/`)
```bash
make setup        # once: creates .venv with python3.13 and installs the package
make test         # 20 tests
make generate     # writes data/synthetic/workloads.json and .csv
make validate     # validates both files
make evidence     # writes evidence/phase-1/

# Try the CLI directly
.venv/bin/migassess validate data/synthetic/workloads.json --format json | head -30
.venv/bin/migassess validate data/synthetic/workloads.csv
```

## F. Expected output
```
Records:  40
Valid:    40
Errors:   0
Warnings: 12
WARNINGS by code:
  MISSING_RECOMMENDED        9
  SHORT_OBSERVATION_WINDOW   1
  UNKNOWN_DEPENDENCY         1
  ZERO_COST_BASELINE         1
Result: PASS (warnings reduce confidence later)
```
The 12 warnings are **deliberate** (see `_inject_data_quality_issues` in `generate.py`):
WL-005 mainframe has no vCPU/memory figures · WL-021 has 14 days of monitoring · WL-022 has no utilization
and no OS support status · WL-023 calls unknown `WL-099` · WL-034 has zero cost (charged to another cost
center) · WL-036 owner hasn't answered the source-code and SaaS questions.

## G. Verification and evidence (measured 2026-10-02)
- `evidence/phase-1/pytest.txt`: `20 passed`
- `evidence/phase-1/validation-report.json`: 40 records, 0 errors, 12 warnings
- `evidence/phase-1/checksums.txt`: SHA-256 of the JSON is `ce9ae0c5…69b3`. Regenerating with the default
  seed produced the identical hash (AC-01).
- CSV round trip yields records identical to JSON (AC-02, test `test_csv_round_trip_preserves_records`).

**Do it yourself (break things on purpose):**
1. Copy `data/synthetic/workloads.json` to `/tmp/bad.json`. Change WL-002's `workload_id` to `WL-001`.
   Run validate. Expect exit code 1 and two `DUPLICATE_ID` errors. Explain why *both* are flagged.
2. Set a `cpu.peak_util_pct` lower than its `avg_util_pct`. Which code appears?
3. Rename `cpu.vcpus` to `cpu.vcpu` in one record. What happens, and why is silently ignoring it dangerous?

## H. Common errors
| Symptom | Cause | Fix |
|---|---|---|
| `make: python3.13: No such file` | Homebrew Python not on PATH | `brew install python@3.13` or edit `setup` target |
| `ModuleNotFoundError: migassess` | Package not installed in venv | `make setup` |
| Exit code 2 with "Unsupported file type" | `.xlsx` or other extension | Export to CSV first |
| Excel "fixes" `WL-001` or dates in the CSV | Spreadsheet auto-formatting | Import columns as text |

## I. Trade-offs and alternatives
- **pydantic / JSON Schema** would give less code and standard tooling, but would hide the rules we need to explain (ADR-002).
- **pandas** for CSV: heavy, and it infers types silently. We want explicit coercion errors.
- **Faker-style fully random data:** realistic-looking but meaningless portfolios. Archetypes give
  coherent dependencies (portal → adjudication → policy admin).
- **Real discovery tools** (AWS Application Discovery Service, Migration Evaluator): the right choice for a real
  customer. Our schema mirrors the kind of data they produce, but this lab doesn't integrate them.

## J. Cost and cleanup
$0. Cleanup: `make clean` (keeps data and evidence). Removing `.venv/` deletes the local environment.

## K. Hiring-manager explanation (≈30 s, spoken)
"Before recommending any migration strategy I built the data contract for a 40-application
synthetic insurance portfolio. Each workload has around 50 fields: ownership, utilization, licensing, data
classification, recovery targets and cost assumptions. The validator separates data we can't use, like
duplicate IDs or an average above the peak, from data that's just incomplete. Incomplete data doesn't
stop the run. It lowers confidence later. The generator is deterministic, so anyone can reproduce my
results, and 20 tests cover the edge cases."

## L. Check your understanding
1. Why is an unknown dependency a warning but a self-dependency an error? Give the business consequence of each.
2. A workload's costs sum to zero. Why can't we report a savings *percentage* for it, and what *can* we report?
3. Why does the validator use a fixed assessment date instead of today's date? What would break otherwise?

**Explain-back task:** in your own words, explain what `schema.py` does, why it belongs here, what
happens when it's wrong (fails), how we'd detect that, and who should own it in a real migration program.
I'll correct anything imprecise.
