---
id: INC-004
title: Large callbacks failing with HTTP 502 at the ingress
type: incident
version: 1
updated: 2026-02-17
status: current
---

# Large callbacks failing with HTTP 502 at the ingress

**Severity:** SEV-2 · **Date:** 2026-02-17 · **Status:** closed

## Summary

After an ingress configuration change, callbacks larger than 8 KB were rejected by the ingress proxy with HTTP 502 before reaching callback-receiver. Small callbacks worked, so the overall error rate stayed low and no alert fired for over an hour.

## Impact

About 3.8% of callbacks failed, mostly merchant withdrawals with large metadata. Around 1,200 transactions stayed PENDING for up to 3 hours. PartnerNet's 3 retries also failed, so these were settled only by the pending-sweeper.

## Timeline (EAT)

- 09:05 Platform team deploys a new ingress configuration template.
- 09:12 HTTP 502 responses on `/partnernet` start.
- 10:40 The on-call engineer notices that only callbacks above 8 KB fail.
- 11:30 The proxy buffer size is found to have changed from 16 KB to 8 KB in the new template.
- 11:47 Buffer size restored to 16 KB. Failures stop.

## Root cause

The new ingress template silently reduced the proxy buffer size from 16 KB to 8 KB. Merchant withdrawal callbacks carry metadata up to 12 KB (API-009). Our synthetic monitoring only sent small test callbacks, and the alert was based on the overall error rate, which stayed under the threshold.

## Fix

Restored the 16 KB buffer. Ran the pending-sweeper by hand to settle stuck transactions.

## Follow-up actions

- `kpctl diff` must show ingress changes clearly (done; RUN-001 says to read it).
- Synthetic monitoring sends one large (12 KB) callback every 5 minutes (still open; see ARCH-008 known gap).
- Alert on HTTP 502 at `/partnernet` separately from the overall error rate (done).
