# Architecture: Acme Mutual (fictional) governance and migration assessment lab

> **Status legend** used in every doc: **Designed** (on paper) · **Implemented** (code exists) ·
> **Deployed** (running in AWS) · **Verified** (evidence captured in `evidence/`).
> As of Phase 1 the only Verified component is the local assessment data layer.

## 1. Corrected scope

**In scope (portfolio lab):**
1. A multi-account AWS foundation built on **AWS Organizations + Terraform**: OUs, accounts, a small set
   of tested SCPs, and an organization CloudTrail trail delivered to a protected log archive.
2. A local **Python CLI** that assesses 40 synthetic workloads: validation, dependency graph, advisory
   7R recommendations with confidence levels and overrides, migration waves, and a cost model with stated
   assumptions.
3. One **small representative workload** (synthetic claim intake) to test governance, logging and
   an injected failure plus recovery.
4. **TAM-style deliverables** built from measured lab facts.

**Out of scope (named so nobody assumes them):** a Control Tower launch (it's in the enterprise design only),
GuardDuty, Security Hub and AWS Config conformance packs, VPC/network landing zone, hybrid connectivity,
real migration tooling (MGN, DMS), real pricing contracts, any compliance certification, and production readiness.

## 2. Measurable acceptance criteria

| ID | Criterion | How it's measured | Phase |
|---|---|---|---|
| AC-01 | Inventory of exactly 40 synthetic workloads, regenerable byte-for-byte | Same seed gives the same SHA-256 | 1 |
| AC-02 | Import works for JSON and CSV with identical normalized results | Round-trip test | 1 |
| AC-03 | Invalid data is rejected with a specific code (duplicate ID, bad enum or type, contradictory values, self-dependency) | Unit tests | 1 |
| AC-04 | Missing data, unknown dependencies, zero-cost baselines and short observation windows produce warnings, not crashes | Unit tests and validation report | 1 |
| AC-05 | Dependency cycles are detected and reported with the members of each cycle | Unit test plus seeded cycle (WL-005 ↔ WL-006) | 2 |
| AC-06 | Every workload gets an evaluation of all 7 strategies, a recommendation, the rules that fired, and a confidence level | Report schema check | 2 |
| AC-07 | Human overrides need a reason and an author, and are shown next to the system recommendation | Unit test | 2 |
| AC-08 | Waves respect dependencies (no workload lands in a wave before something it depends on, cycles get grouped together) | Unit test | 2 |
| AC-09 | Cost model reports low, expected and high scenarios. Portfolio savings = Σbaseline − Σtarget. Negative savings allowed. Outputs labelled *projected* | Unit tests | 3 |
| AC-10 | Terraform passes `fmt -check`, `validate`, and a reviewed `plan` with no secrets in code or committed state | CI-style script | 4 |
| AC-11 | Each SCP has a captured ALLOW test and DENY test in a sandbox account | `evidence/phase-5/` | 5 |
| AC-12 | A workload API call made in the dev account appears in the log-archive bucket under `AWSLogs/<org-id>/<account-id>/` | Captured object key and event JSON | 6 |
| AC-13 | Claim API: create, retry with the same idempotency key (no duplicate), injected S3 permission failure detected, recovered, and reconciled | Timestamped run log | 7 |
| AC-14 | Cleanup leaves no billable resources (verified with Resource Explorer or CLI listings) | Cleanup evidence | 4–7 |

## 3. Architecture diagram (minimal lab)

```mermaid
flowchart TB
  subgraph LOCAL["Your laptop (no AWS cost)"]
    CLI["migassess CLI<br/>validate → graph → 7R → waves → cost → reports"]
    DATA[("40 synthetic workloads<br/>JSON / CSV")]
    TF["Terraform + AWS CLI<br/>(SSO short-lived creds)"]
    DATA --> CLI
  end

  subgraph ORG["AWS Organization: Acme Mutual lab"]
    MGMT["Management account<br/>Organizations · IAM Identity Center · billing<br/>⚠ SCPs do NOT apply here"]
    subgraph ROOT["Root"]
      subgraph SEC["Security OU"]
        LOG["Log Archive account<br/>S3 org-trail bucket (SSE-KMS, versioning,<br/>deny-delete policy, lifecycle)"]
        AUD["Security Audit account<br/>read-only cross-account roles,<br/>log investigation"]
      end
      subgraph SBX["Sandbox OU (controls tested here first)"]
        SBXA["(dev account moved here during SCP tests)"]
      end
      subgraph WL["Workloads OU"]
        subgraph DEVOU["Workloads/Dev OU"]
          DEV["Dev account<br/>representative claim API"]
        end
        subgraph PRDOU["Workloads/Prod OU"]
          PRD["Prod account<br/>(empty in lab; guardrail target)"]
        end
      end
    end
  end

  TF -->|"assume role via SSO"| MGMT
  MGMT -->|"organization trail<br/>(management events, all Regions)"| LOG
  DEV -. "API activity" .-> LOG
  PRD -. "API activity" .-> LOG
  AUD -->|"read-only (S3 Get/List, kms:Decrypt)"| LOG
  SCP["SCPs: region allow-list · protect logging · deny leaving org"] -.attached.-> WL
  SCP -.attached first.-> SBX
```

**Enterprise extension (designed only):** add an Infrastructure OU and account (shared networking,
Transit Gateway, DNS), a Control Tower landing zone or Landing Zone Accelerator, GuardDuty and
Security Hub with the Audit account as delegated admin, AWS Config aggregator, CloudTrail data events for
sensitive buckets, S3 Object Lock (compliance mode) on the log archive, and an external IdP federated to
IAM Identity Center.

## 4. Implementation path: Organizations + Terraform (not Control Tower)

| | Organizations + Terraform (chosen for the lab) | Control Tower landing zone |
|---|---|---|
| What you learn | Each primitive: OUs, SCPs, org trail, bucket and key policies | How to operate a managed service. Primitives are abstracted |
| Setup | Incremental, per phase, `plan` reviewed | One landing-zone launch that creates shared accounts, trail and Config |
| Ongoing cost | Near zero at lab scale (see §8) | Underlying services, especially **AWS Config** recording in every governed account and Region |
| Teardown | Terraform destroy plus a documented account-closure procedure | Decommission process. Accounts and Config still have to be cleaned up |
| Enterprise fit | Fine for small orgs. You maintain controls yourself | Preferred at scale: managed controls, drift detection, Account Factory |

**Decision:** build the lab on Organizations so every control is visible, testable and cheap. Present
Control Tower as the enterprise recommendation (ADR-001). In an interview, the honest line is: "I built
the primitives by hand so I understand what Control Tower automates. For a real insurer I'd recommend
Control Tower or Landing Zone Accelerator."

## 5. Accounts and ownership

| Account / OU | Purpose | Owner (role) | Human access | Notes |
|---|---|---|---|---|
| Management | Organizations, Identity Center, billing | Cloud Platform Lead | 1–2 admins via SSO, MFA. Root locked away | **No workloads.** SCPs don't apply here, so keep it nearly empty |
| Security OU / Log Archive | Immutable-intent store for org CloudTrail | Security Engineering | Almost none. Read-only for auditors | Bucket policy denies deletes. Object Lock in enterprise design |
| Security OU / Security Audit | Investigation and read-only review across accounts | Security Operations | SecurityAudit permission set | Separate from Log Archive so readers ≠ storage admins |
| Sandbox OU | Landing place for testing new SCPs | Cloud Platform Lead | Admin (lab only) | Controls are attached here before Workloads |
| Workloads / Dev | Representative workload, experiments | Claims Digital team | Developer permission set | Failure injection only here |
| Workloads / Prod | Shows prod-grade guardrails | Claims Digital team | Read-only by default. Deploys via pipeline role | Stays empty in the lab |
| Infrastructure (expanded) | Shared network, DNS | Network Engineering | Network admin set | Not created in the minimal lab |

**Account vs. OU:** an *account* is a hard boundary for resources, IAM, quotas and billing. An *OU* is a
folder of accounts used to apply policy to many accounts at once. Accounts isolate. OUs organise and
govern.

## 6. Access model

- **Humans:** IAM Identity Center users in groups, mapped to **permission sets** per account (for
  example `PlatformAdmin`, `Developer`, `SecurityAudit`, `ReadOnly`). A permission set is a template that
  Identity Center turns into an IAM role in each assigned account. Sign-in gives **temporary
  credentials** (`aws sso login`). No long-lived access keys.
- **Automation:** Terraform runs from your laptop using an SSO session in the management account, then
  assumes `OrganizationAccountAccessRole` (created automatically in accounts that Organizations creates)
  for member-account resources. Enterprise: a CI role federated through OIDC.
- **Workload:** the claim API runs under a least-privilege execution role limited to its own table,
  bucket prefix and log group.

**Policy types in one line each:**
- *Identity policy*: attached to a user or role. "This principal may do X."
- *Resource policy*: attached to a bucket, key or queue. "These principals may do X to me."
- *SCP*: attached to an OU or account. "Nobody in these member accounts may exceed this ceiling." It grants nothing.
- *Permissions boundary*: a ceiling on one role, often used so developers can create roles safely.
- *Effective permission* = allowed by identity or resource policy **AND** not denied by any SCP, boundary or explicit deny.

## 7. Recovery ("break-glass") access

1. The management account root user has a strong password and a **hardware or passkey MFA**. Credentials
   are stored offline and nobody uses them day to day.
2. One break-glass IAM role in the management account, assumable only with MFA, alarmed on use. Each
   use is logged and reviewed.
3. Member-account root users: created without a password by Organizations. Enterprise: use Organizations
   *centralized root access* management. (Verify feature availability when implementing Phase 4.)
4. Test it: record the date the procedure was last exercised. An untested break-glass path is an
   assumption, not a control.
5. If SCPs lock out member accounts, the fix comes from the **management account** (which SCPs don't
   affect): detach the policy from the OU. That's why the rollback path is defined before any attachment.

## 8. Cost drivers (lab)

| Driver | Expected magnitude | Source / note |
|---|---|---|
| Organizations, OUs, SCPs, Identity Center | No charge | Accounts cost nothing while idle |
| CloudTrail org trail, management events, first copy | No charge for the first copy to S3 | [CloudTrail pricing](https://aws.amazon.com/cloudtrail/pricing/): additional copies $2.00 / 100k events. Data events $0.10 / 100k |
| KMS customer managed key | $1/month per key, prorated hourly. 20,000 requests/month free tier | [KMS pricing](https://aws.amazon.com/kms/pricing/) |
| S3 log storage | Cents at lab volume | Lifecycle expiry set in Phase 6 |
| Claim API (Lambda, API Gateway, DynamoDB on-demand, S3) | Expected cents at test volume. Confirm in Pricing Calculator before Phase 7 | Phase 7 |
| **Traps avoided** | NAT Gateway, idle EC2/RDS, AWS Config recording everywhere, GuardDuty after the trial, CloudTrail data events on busy buckets | Not deployed in minimal lab |

Planning estimate (an assumption, not a measurement): **under $5/month while deployed** if you follow
the minimal path. Set an AWS Budgets alert before Phase 4.

## 9. Responsibility matrix (RACI)

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | Customer cloud platform team | Customer security | Customer app owners | TAM (advisory) |
|---|---|---|---|---|
| Org/OU design and SCP authoring | R/A | C | I | C (recommends patterns, reviews risk) |
| SCP deployment and rollback | R/A | C | I | I |
| Log archive retention and access | R | A | I | C |
| Workload inventory accuracy | C | I | R/A | C (flags data gaps) |
| 7R recommendation acceptance / override | C | C | R/A | C (explains rules, risks) |
| Cost model assumptions | R | I | C | C (pricing method, not prices as promises) |
| Incident response on workload | C | C | R/A | C (escalation path, coordination with AWS teams) |
| Executive status updates | C | C | C | R (drafts and coordinates), A = customer sponsor |

The TAM advises, coordinates and escalates. **The customer owns every change to its environment.**

## 10. Governance controls vs. compliance evidence

A *control* is a mechanism (an SCP that denies disabling the trail). *Evidence* is proof the control
worked over a period (a captured denied API call, a trail status history, a bucket policy diff with
reviewer and date). Deploying a control produces neither compliance nor evidence by itself. This lab
produces point-in-time evidence only. It makes no claim of ongoing compliance with any framework.
