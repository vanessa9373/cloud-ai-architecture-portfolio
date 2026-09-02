---
title: Incident Response Runbook
classification: internal
department: Engineering
---
Severity is classified SEV1 through SEV4. SEV1 means full production outage or a customer-data
exposure; SEV2 means a major feature is down for a large subset of customers; SEV3 means a minor
feature is degraded; SEV4 is a cosmetic or low-impact issue.

On declaring a SEV1 or SEV2, the on-call engineer must page the incident commander within 5 minutes
and open a dedicated incident channel. A status page update must be published within 15 minutes of
declaration.

The incident commander owns communication and timeline tracking; they do not personally debug the
issue. Engineers pulled into the incident report status every 15 minutes until mitigation.

After mitigation, a postmortem is required within 5 business days for SEV1 and SEV2 incidents. The
postmortem must include a timeline, root cause, contributing factors, and at least one action item
with an owner and due date. Blameless language is required; the postmortem is not a performance
review input.
