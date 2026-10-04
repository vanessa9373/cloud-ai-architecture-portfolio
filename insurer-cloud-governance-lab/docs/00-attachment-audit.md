# Audit of the original project outline

**Status of the input:** the outline was referenced in the brief but **no file was attached** and the
project directory was empty (checked 2026-10-02). This audit therefore covers the claim *patterns*
the brief asked us to examine. When the real outline is supplied, re-run this audit line by line
against it and record each finding in the table at the bottom.

Rule used throughout: a statement is accepted only if it is backed by (a) current official
documentation, (b) code in this repo that implements it, or (c) evidence captured in `evidence/`.

Sources were opened on 2026-10-02. Documentation changes, so re-check before deploying.

---

## 1. Control Tower vs. AWS Organizations

**Typical claim:** "Terraform deploys a Control Tower landing zone" when the code only contains
`aws_organizations_organization`, `aws_organizations_organizational_unit` and
`aws_organizations_policy`.

**Finding:** those resources create an organization, OUs and policies. That is **not** Control Tower.
Control Tower is a separate service that sets up shared accounts, an organization CloudTrail trail,
AWS Config, and managed controls. In Terraform it uses its own resource,
`aws_controltower_landing_zone`, which takes a landing zone `manifest_json` and a `version`.

- Terraform resource: <https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/controltower_landing_zone>
- Control Tower prerequisites (Config, CloudTrail, IAM Identity Center interactions): <https://docs.aws.amazon.com/controltower/latest/userguide/getting-started-prereqs.html>

**Correction:** say "AWS Organizations-based landing zone built with Terraform" unless
`aws_controltower_landing_zone` (or a console or API launch) is actually used. See ADR-001 for why this lab
uses Organizations.

## 2. Trusted access does not configure the service

**Typical claim:** adding `cloudtrail.amazonaws.com` to `aws_service_access_principals` "enables
centralized logging" or "enables GuardDuty across the org."

**Finding:** trusted access lets a service create service-linked roles and act in member accounts.
You still have to configure the service itself, for example by creating the organization trail or
registering a delegated administrator. AWS also strongly recommends enabling trusted access from the
*trusted service's* console or API, not from the Organizations API, so the service can initialise itself:

> "We strongly recommend that, when the option is available, you enable and disable trusted access by
> using only the trusted service's console, or its AWS CLI or API operation equivalents."
> <https://docs.aws.amazon.com/organizations/latest/userguide/orgs_integrate_services.html>

**Correction:** list trusted access and service configuration as two separate steps, and check each
one separately. For example, `aws cloudtrail get-trail-status` must show `IsLogging: true`.

## 3. Policy names vs. enforced behaviour

**Typical problem:** a policy called `RequireEncryption` or `EnforceKMS` whose statements don't
do that. Examples are an Allow statement inside an SCP (which grants nothing), a condition key that
doesn't exist for that action, or a deny that only covers one API out of several.

**Finding:** SCPs never grant permissions:

> "SCPs do not grant permissions to the IAM users and IAM roles in your organization. No permissions
> are granted by an SCP." <https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html>

**Correction:** every control in Phase 5 has a test that is expected to succeed, a test that is expected to fail, and captured
evidence. A policy name is only accepted if the deny test proves it.

## 4. S3 default encryption vs. "require the header" bucket policies

**Typical claim:** "the bucket has default KMS encryption *and* a bucket policy that denies
`PutObject` without `x-amz-server-side-encryption`, so every object is encrypted."

**Finding:** these two controls conflict. Since 5 January 2023, S3 encrypts every new object with at least
SSE-S3 ([default encryption FAQ](https://docs.aws.amazon.com/AmazonS3/latest/userguide/default-encryption-faq.html)).
A client that relies on bucket default encryption sends **no** encryption header. A policy that denies
when the header is absent (for example `Null: {"s3:x-amz-server-side-encryption-aws-kms-key-id": "true"}`,
the example in the [SSE-KMS guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html))
therefore **rejects uploads that default encryption would have handled correctly**. The same guide notes
that a client can "specify the KMS key by using the header *or* rely on your default bucket
encryption configuration."

**Correction:** make default encryption (SSE-KMS with a customer managed key and S3 Bucket Keys) the main
control. If you also want a bucket policy, deny only requests that *explicitly ask for a different
encryption type*, meaning the header is present **and** not `aws:kms`. Do not deny requests just because
the header is missing. Test both a PutObject without headers and a PutObject with `--sse AES256`.

## 5. "Allows AES256" does not enforce KMS

`AES256` is the header value for **SSE-S3** (S3-managed keys). A policy that accepts
`AES256 OR aws:kms` enforces "some server-side encryption". It does not enforce KMS. SSE-S3 gives you
no customer-controlled key policy, no key-level CloudTrail audit of decrypts, and no way to revoke
access by disabling a key. Name the control after what it actually enforces.

## 6. EBS encryption policy: what it covers and what it misses

**Finding:**
- EBS encryption-by-default is a **per-Region account setting**, and it "has no effect on existing EBS
  volumes or snapshots" ([EBS docs](https://docs.aws.amazon.com/ebs/latest/userguide/encryption-by-default.html)).
  Enabling it in one Region in one account doesn't cover other Regions or accounts.
- An SCP that denies `ec2:CreateVolume` / `ec2:RunInstances` when `ec2:Encrypted` is false covers
  **new** volumes only. The condition has to be scoped to the `volume` resource in `RunInstances`, or it
  evaluates against resources (instance, network interface) where the key doesn't exist.
- Gaps: existing unencrypted volumes and snapshots, shared or public unencrypted snapshots and AMIs,
  someone calling `ec2:DisableEbsEncryptionByDefault`, Regions you didn't enable, and the management account.
- A detective control (an AWS Config rule, or a script in the lab) is needed to *find* unencrypted resources
  that already exist.

**Correction for this lab:** no EC2 is planned, so an EBS SCP would protect nothing we can test.
It moves to the enterprise design. That keeps us from claiming a control we can't verify.

## 7. SCP scope, inheritance, exceptions, management account

From the [SCP user guide](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html):

- SCPs affect member accounts only: "They have no effect on users or roles in the management account."
  Any claim that an SCP protects the management account is wrong.
- An action must be allowed at **every** level from the root down to the account. A deny at any level wins.
- SCPs **do** restrict a member account's root user. They do **not** restrict service-linked roles.
- SCPs don't restrict principals from *other* organizations that access your resources through resource
  policies. That is what resource control policies (RCPs) are for.
- AWS recommends testing on an OU before attaching to the root. This lab uses a `Sandbox` OU first.
- Exceptions written with `aws:PrincipalArn` conditions are a bypass path. Keep them few, name them
  specifically, and log them.

## 8. Region restrictions and global services

A region-deny SCP must exempt global services, which are served from `us-east-1`. AWS's example lists
`iam:*`, `organizations:*`, `route53:*`, `cloudfront:*`, `sts:*`, `support:*` and others, and warns that it
"might not include all of the latest global AWS services or operations." STS can be removed from the
exemption list only if you use Regional STS endpoints. KMS and ACM need exempting for `us-east-1`
when used with CloudFront.
([SCP general examples](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps_examples_general.html))

**Correction:** use `aws:RequestedRegion` with a `NotAction` exemption list that is versioned in the repo.
Test that a global call such as `iam:ListRoles` still works and that an EC2 describe call in a
disallowed Region is denied. Record the exemption list as a known limitation that needs review.

## 9. Moving a database to RDS: replatform, not refactor

AWS Prescriptive Guidance gives this exact example under **replatform**: "you might replatform a
Microsoft SQL Server database to Amazon RDS for SQL Server."
([migration strategies](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-guide/migration-strategies.html))
It becomes **refactor** when the application architecture changes, for example breaking up a monolith,
splitting tables because of data residency, or converting engines with large code changes. An engine
change (Oracle to PostgreSQL) sits between the two, so record the reasoning instead of forcing a label.

## 10. Migration logic that uses only CPU, OS or dependency count

**Finding:** rules like "≤4 vCPU → rehost" or "Windows → replatform" ignore licensing (cloud-restricted
licences, hardware dongles), architecture (z/OS, Solaris SPARC), lifecycle (sunset-planned apps should
be retired), business appetite for change, data classification and residency, RTO/RPO, and deadlines.
AWS lists these drivers explicitly. For example, *retain* covers compliance, unresolved dependencies,
mainframe or non-x86 platforms, and recent investment. *Retire* uses utilisation plus "no inbound
connection in 90 days" as evidence.

**Correction:** the Phase 2 rules engine evaluates all seven strategies for each workload. Each
recommendation lists the inputs and rules that fired, and missing inputs lower the confidence level.

## 11. Cost estimates without a pricing basis

**Typical claim:** "$X per core per month" or "35% savings" with no Region, date, instance type,
purchase option, or explanation of how service levels compare.

**Finding:** unsupported. A defensible estimate states the Region, currency, pricing date and source,
resource configuration, hours, purchase model (On-Demand vs. Savings Plans), storage and transfer volumes,
licensing (licence included vs. BYOL), and whether the target matches the current resilience level. For
example, comparing a single on-prem server against Multi-AZ RDS is not like for like.

**Correction:** Phase 3 builds an explicit, versioned cost model with low, expected and high scenarios,
portfolio totals (not averaged percentages), negative savings allowed, and every output labelled
**projected**.

## 12. Savings and approval-time claims without evidence

Statements like "reduced costs 40%" or "cut approval time from 2 weeks to 2 days" need billing data
or measured before-and-after timings. In a synthetic lab neither exists. **Remove them.** Replace them with
*what the lab measured*, for example "validation of 40 workloads runs in under 1 second; 20 tests
pass" or "guardrail deny test returned AccessDenied at 14:02 UTC, evidence in `evidence/phase-5/`".

## 13. Employment attribution

Lab work must not be described as work done for any employer. This repo uses **Acme Mutual
(fictional)**, synthetic data only, and contains no employer names. Recommendation: name the
public GitHub repository neutrally, for example `insurer-cloud-governance-lab`. The local parent folder
name is fine because it isn't published.

---

## Line-by-line table (fill in when the outline is supplied)

| # | Outline statement | Verdict (correct / incorrect / unsupported / incomplete) | Evidence or source | Fix |
|---|---|---|---|---|
| 1 | | | | |
