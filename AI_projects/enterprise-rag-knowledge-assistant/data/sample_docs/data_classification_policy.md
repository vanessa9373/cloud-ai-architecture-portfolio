---
title: Data Classification and Handling Policy
classification: confidential
department: Security
---
All company data must be classified into one of four tiers: Public, Internal, Confidential, or
Restricted. Public data may be shared outside the company without approval. Internal data is for
employee use only and must not be shared externally. Confidential data includes financial
projections, unreleased product plans, and vendor contracts, and requires manager approval to
share even internally outside the owning team. Restricted data includes customer PII, payment
card data, and authentication secrets, and may only be accessed by employees with an explicit
need-to-know, logged and reviewed quarterly.

Any system that stores or processes Confidential or Restricted data must use encryption at rest
(AES-256 or equivalent) and in transit (TLS 1.2+). Access to Restricted data requires multi-factor
authentication and is audit-logged with a 1-year retention minimum.

A request to export Restricted data outside company-managed systems must be approved by both the
data owner's manager and the Security team, and is logged as a sensitive action.
