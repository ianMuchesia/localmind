---
id: INC-017
title: 3,000 withdrawals stuck after the pending-sweeper hit its per-run limit
type: incident
version: 1
updated: 2026-07-03
status: current
---

# 3,000 withdrawals stuck after the pending-sweeper hit its per-run limit

**Severity:** SEV-3 · **Date:** 2026-07-03 · **Status:** closed

## Summary

After a PartnerNet callback delay, about 3,000 withdrawals were PENDING. The pending-sweeper handles at most 500 transactions per run, so clearing the backlog took over an hour even with the new 5-minute schedule.

## Impact

Users waited up to 70 minutes for withdrawals. Their money was held, not lost.

## Timeline (EAT)

- 18:00 to 18:20 PartnerNet delays callbacks.
- 18:30 Sweeper starts settling 500 per run every 5 minutes.
- 18:45 Engineers consider raising the limit but PartnerNet asks us not to exceed 100 status requests per second.
- 19:40 Backlog cleared.

## Root cause

The 500-per-run limit protects PartnerNet's status API. It was a reasonable trade-off, but nobody had calculated how long a large backlog takes to clear.

## Fix

None; the sweeper cleared the backlog at its normal pace.

## Follow-up actions

- Document the limit and the expected clearing time in RUN-009 (done).
- Agree a temporary higher limit with PartnerNet for large backlogs (in discussion).
