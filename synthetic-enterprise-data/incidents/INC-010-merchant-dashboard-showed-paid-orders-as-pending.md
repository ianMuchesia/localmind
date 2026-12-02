---
id: INC-010
title: Merchant dashboard showed paid orders as PENDING
type: incident
version: 1
updated: 2026-04-22
status: current
---

# Merchant dashboard showed paid orders as PENDING

**Severity:** SEV-3 · **Date:** 2026-04-22 · **Status:** closed

## Summary

A finance report query ran for 40 minutes on the read replica and blocked replication. The replica fell up to 20 minutes behind. The merchant-dashboard, which reads from the replica, showed successful payments as PENDING.

## Impact

About 300 merchants saw wrong statuses for up to 40 minutes. Some shops refused to hand over goods although the customer had paid. Customers' apps showed the correct status, because the app reads from the primary.

## Timeline (EAT)

- 11:05 Monthly report query starts on the replica.
- 11:15 Replication lag passes 30 seconds; alert fires but is acknowledged as "probably temporary".
- 11:40 Merchants call support.
- 11:45 The report query is cancelled. Lag returns to normal at 11:48.

## Root cause

Long queries on a PostgreSQL replica can pause the replay of changes from the primary. The report had grown with the data and nobody had checked its run time. The alert was acknowledged without action.

## Fix

Cancelled the report query (RUN-012).

## Follow-up actions

- Reports run on a separate reporting copy, not the replica used by the merchant-dashboard (planned).
- Replica queries longer than 5 minutes are cancelled automatically (done).
- The merchant-dashboard shows "data may be delayed" when lag is above 30 seconds (done).
