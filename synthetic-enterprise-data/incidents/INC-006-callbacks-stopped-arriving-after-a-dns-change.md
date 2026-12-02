---
id: INC-006
title: Callbacks stopped arriving after a DNS change
type: incident
version: 1
updated: 2026-03-11
status: current
---

# Callbacks stopped arriving after a DNS change

**Severity:** SEV-1 · **Date:** 2026-03-11 · **Status:** closed

## Summary

A DNS change for our callback domain was applied with a mistake. PartnerNet could not resolve `callbacks.kibokopay.example` and no callbacks reached us at all for 2 hours 40 minutes. There were no errors on our side, because nothing arrived.

## Impact

Every top-up and withdrawal in that period stayed PENDING: about 21,000 transactions. All were settled later by the pending-sweeper. This was the largest PENDING backlog of the year.

## Timeline (EAT)

- 07:50 The network team moves DNS records to a new provider.
- 08:00 Callback traffic drops to zero. No error alerts fire.
- 08:45 PendingTooLong alert fires.
- 09:10 The engineer sees no requests at all on `/partnernet` in the ingress logs.
- 10:05 PartnerNet confirms DNS lookups for our callback domain fail.
- 10:20 Missing DNS record added. Callbacks resume at 10:40 (DNS caches had to expire).

## Root cause

The callback domain's record was missed when copying records to the new DNS provider. Our alerts watched errors, not the absence of traffic, so silence looked healthy.

## Fix

Added the record. Ran the pending-sweeper several times (500 per run) to clear the backlog.

## Follow-up actions

- New alert: no callbacks received for 10 minutes during the day (done).
- DNS changes must include a checklist of all public names, checked from outside our network (done).
- RUN-008 now starts with "Are callbacks arriving at all?" (done).
