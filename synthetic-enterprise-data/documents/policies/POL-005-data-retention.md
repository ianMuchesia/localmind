---
id: POL-005
title: Data retention
type: policy
version: 1
updated: 2026-03-01
status: current
---

# Data retention

| Data | Kept for |
|---|---|
| OTP codes | 7 days |
| PartnerNet callbacks (raw) | 90 days in the main table, then archive for 2 years |
| Transactions | 7 years |
| audit_log | 7 years |
| Application logs | 30 days |
| Support chat transcripts | 2 years |

Deletion is done by the nightly cleanup job (DB-006) and the log system. Customer requests to delete their data go to the privacy team.
