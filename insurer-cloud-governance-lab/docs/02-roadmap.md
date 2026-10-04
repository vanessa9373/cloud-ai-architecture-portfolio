# Phased roadmap, prerequisites, and cleanup

Each phase ends with **working outputs + verification evidence** before the next begins.
Cloud phases (4–7) require your explicit go-ahead before any `terraform apply` or account change.

| Phase | Builds | Runs where | Cost | Exit evidence |
|---|---|---|---|---|
| **1. Foundation and data contract** | Repo, schema, 40-workload generator, JSON/CSV import, validation | Local | $0 | `evidence/phase-1/` (tests, validation report, checksums) |
| **2. Assessment engine** | Dependency graph and cycle detection, 7R rule evaluation, confidence, overrides, waves | Local | $0 | Tests and a per-workload decision trace |
| **3. Cost model and reports** | Explicit cost model (low, expected, high), pricing-input file, CSV/JSON exports, readiness and risk report, executive summary | Local | $0 | Reproducible report and cost assumptions register |
| **4. Terraform foundation** | State backend, OUs, accounts (or imports), Identity Center permission sets, `fmt`/`validate`/`plan`. Local SCP simulation | Local, then AWS on approval | ~$0 | Reviewed plan output. Post-apply `describe-organization` and OU listings |
| **5. Guardrails** | Region allow-list, logging protection, deny-leave-org, least-privilege workload role, exception and rollback process | Sandbox OU first, then Workloads | $0 | ALLOW and DENY test transcripts per control |
| **6. Central logging** | Log-archive bucket and KMS key, org trail, retention, audit read role | AWS | ~$1–2/mo | Dev-account event found in central bucket |
| **7. Representative workload and failure exercise** | Claim API (idempotent create, upload, status), structured logs, metric, injected S3 permission failure, recovery, reconciliation | Dev account | cents | Timestamped run log and incident timeline |
| **8. Deliverables and interview prep** | Discovery brief, ADRs, risk register, runbook, RCA, wave plan, one-page summary, talk tracks | Local | $0 | Docs match implementation. Mastery checks |

## Prerequisites

| Item | Needed by | Status on this machine (checked 2026-10-02) |
|---|---|---|
| Python ≥ 3.11 | Phase 1 | ✅ Homebrew 3.13.12 used for `.venv` (system 3.9.6 is too old and is not used) |
| Git | Phase 1 | ✅ installed. Repo initialised, no commits yet |
| Terraform ≥ 1.10 (S3 native state locking with `use_lockfile`) | Phase 4 | ⚠️ 1.5.7 installed (old Homebrew core formula). Latest is 1.16.x. Upgrade via `brew tap hashicorp/tap && brew install hashicorp/tap/terraform`, or use OpenTofu |
| AWS CLI v2 | Phase 4 | ✅ 2.34.11 |
| Valid AWS credentials | Phase 4 | ❌ `default` profile returns `InvalidClientTokenId` (stale or deleted access key). Plan: switch to IAM Identity Center (`aws configure sso`) and remove the old static key from `~/.aws/credentials` |
| A dedicated AWS account to act as the lab's management account | Phase 4 | ❓ Your answer needed |
| Unique email per new member account (plus-addressing works with many providers) | Phase 4 | ❓ |
| AWS Budgets alert | Before Phase 4 | ❓ |

## Minimal lab vs. expanded enterprise design

| | Minimal lab (we build) | Expanded enterprise (designed, documented) |
|---|---|---|
| Landing zone | Organizations + Terraform | Control Tower or Landing Zone Accelerator, Account Factory (AFT) |
| Accounts | Management, Log Archive, Security Audit, Dev, Prod | Plus Infrastructure/Network, Shared Services, per-team workload accounts, Sandbox per developer |
| Identity | Identity Center built-in directory | External IdP (SAML/SCIM), ABAC, just-in-time elevated access |
| Logging | Org trail, management events, SSE-KMS, versioning, deny-delete bucket policy, lifecycle | Plus S3 Object Lock (compliance mode), data events for sensitive buckets, CloudTrail Lake or SIEM, log-integrity validation monitoring |
| Detection | Trail status checks and a CloudWatch metric | GuardDuty, Security Hub, Config aggregator, IAM Access Analyzer (delegated admin = Audit) |
| Network | None (serverless workload, no VPC) | Transit Gateway hub, centralized egress and inspection, Route 53 Resolver |
| Single-account fallback | Local SCP simulation plus single-account trail. **Cannot prove** cross-account isolation, SCP inheritance or org-trail delivery | n/a |

## Cleanup principles

- `terraform destroy` removes resources **Terraform created in AWS**. It does **not** close accounts
  unless `close_on_deletion = true`. By default, deleting an `aws_organizations_account` resource only
  *removes the account from the organization*, which can fail or leave a standalone account that you
  still own ([provider docs](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/organizations_account)).
  Lab accounts will carry `prevent_destroy` and be closed through a **separate, deliberate** procedure.
- Closed member accounts show as `CLOSED` for up to 90 days before permanent closure
  ([Organizations docs](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_accounts_close.html)).
  Closure is subject to quotas. Review
  [What you need to know before closing your account](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-closing.html)
  first.
- The log-archive bucket is protected *on purpose*. Teardown order: stop the trail, remove the
  deny-delete statement (an audited change), empty the versioned bucket, schedule KMS key deletion
  (7–30 day waiting period), then destroy.
- Leaving the organization in place costs nothing. Deleting the organization requires removing all
  member accounts first.
- Each cloud phase ends with a **cleanup verification** listing: no running trails you don't intend
  to keep, no KMS keys pending except scheduled, no API endpoints, empty buckets or none.
