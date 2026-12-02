---
id: INC-024
title: Callbacks rejected as unknown transaction (KP-4013) at busy times
type: incident
version: 1
updated: 2026-11-02
status: current
---

# Callbacks rejected as unknown transaction (KP-4013) at busy times

**Severity:** SEV-3 · **Date:** 2026-11-02 · **Status:** closed

## Summary

At busy times some callbacks arrived before payments-service had finished saving the transaction. callback-receiver looked up the transaction, did not find it, and answered KP-4013 (unknown transaction). Do not confuse this with KP-4012 (bad signature) or KP-4021 (duplicate).

## Impact

About 0.5% of top-ups at peak hours were rejected at first. PartnerNet's retry 30 seconds later usually succeeded, so most users only saw a short delay.

## Timeline (EAT)

- Late October KP-4013 appears in small numbers during evening peaks.
- 2 November 18:30 KP-4013 spike to 3% during a promotion.
- 2 November 21:00 Cause found: transaction saved after PartnerNet already answered.

## Root cause

partner-connector sent the request to PartnerNet before payments-service committed the database transaction. PartnerNet is sometimes faster than our database commit at peak load.

## Fix

callback-receiver now retries the lookup for up to 3 seconds before answering KP-4013. payments-service commits before calling PartnerNet.

## Follow-up actions

- Commit before calling external partners (done).
- Messages in the dead-letter queue with "transaction not found" are safe to replay (RUN-005, done).
