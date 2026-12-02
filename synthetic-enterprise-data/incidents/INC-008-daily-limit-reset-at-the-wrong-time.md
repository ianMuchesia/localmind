---
id: INC-008
title: Daily limit reset at the wrong time
type: incident
version: 1
updated: 2026-04-01
status: current
---

# Daily limit reset at the wrong time

**Severity:** SEV-3 · **Date:** 2026-04-01 · **Status:** closed

## Summary

A code change made the daily sending limit reset at midnight UTC (03:00 EAT) instead of midnight EAT. Users who had reached their limit in the evening could not send money until 03:00 and got KP-2002 (daily limit reached) after midnight.

## Impact

About 1,400 users were blocked for up to 3 hours after midnight over 4 nights before the bug was found.

## Timeline (EAT)

- 28 March wallet-service 7.2.0 deployed with a refactor of the limit code.
- 29 to 31 March Small number of support tickets about KP-2002 after midnight.
- 1 April 09:00 A support lead groups the tickets and escalates.
- 1 April 13:00 Bug found and fixed in 7.2.1.

## Root cause

The refactor replaced a helper that used East Africa Time with a standard function that uses UTC. Database times are UTC (DB-001), but the daily limit is defined in EAT. No test covered the hours between 00:00 and 03:00 EAT.

## Fix

Deployed 7.2.1, which uses EAT for `daily_reset_at`.

## Follow-up actions

- Add tests that run at fixed times around midnight EAT (done).
- Support: escalate when 5 or more tickets show the same error code in a week (done; SUP-013).
