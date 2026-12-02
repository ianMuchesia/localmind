---
id: INC-015
title: PartnerNet outage: top-ups failing with KP-3001
type: incident
version: 1
updated: 2026-06-22
status: current
---

# PartnerNet outage: top-ups failing with KP-3001

**Severity:** SEV-2 · **Date:** 2026-06-22 · **Status:** closed

## Summary

PartnerNet had a 2-hour outage in their own systems. Our requests to them timed out after 10 seconds, so new top-ups and withdrawals failed immediately with KP-3001 (PartnerNet timeout).

## Impact

Top-ups and withdrawals were unavailable for 2 hours. Send-money and merchant payments inside Kiboko Pay kept working normally.

## Timeline (EAT)

- 12:10 partner-connector success rate drops to 20%.
- 12:15 Engineers check `kpctl partner status` (RUN-020): PartnerNet's status API is also down.
- 12:20 App banner: "Top-ups are delayed".
- 14:05 PartnerNet recovers.

## Root cause

An outage inside PartnerNet. Nothing was wrong on our side.

## Fix

None needed on our side. We did not restart any services, as recommended in RUN-020.

## Follow-up actions

- Show the top-up banner automatically when PartnerNet success rate is below 50% (planned).
- Explain KP-3001 clearly to support (done; SUP-011).
