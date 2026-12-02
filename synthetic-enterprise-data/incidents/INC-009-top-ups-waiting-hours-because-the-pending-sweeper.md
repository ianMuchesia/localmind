---
id: INC-009
title: Top-ups waiting hours because the pending-sweeper ran only once an hour
type: incident
version: 1
updated: 2026-04-14
status: current
---

# Top-ups waiting hours because the pending-sweeper ran only once an hour

**Severity:** SEV-2 · **Date:** 2026-04-14 · **Status:** closed

## Summary

During a short PartnerNet callback outage, about 6,500 top-ups stayed PENDING. PartnerNet had stopped retrying, so only the pending-sweeper could settle them. At that time the sweeper ran once an hour and only picked transactions older than 30 minutes, so some users waited almost 2 hours for money that had already left their PartnerNet account.

## Impact

6,500 users waited between 30 minutes and 1 hour 55 minutes. Support received over 900 calls, many angry.

## Timeline (EAT)

- 13:00 to 13:25 PartnerNet's callback system has an outage on their side.
- 13:30 PartnerNet stops retrying the callbacks it could not deliver.
- 14:00 Hourly sweeper run settles some transactions (limit 500 per run).
- 15:00 Next sweeper run. Engineers start running it by hand.
- 15:25 All transactions settled.

## Root cause

The trigger was PartnerNet's outage. The long wait was ours: the sweeper's schedule (every 60 minutes, only transactions older than 30 minutes) was designed when callbacks were very reliable, and nobody revisited it as traffic grew.

## Fix

Ran the sweeper by hand several times.

## Follow-up actions

- Run the pending-sweeper every 5 minutes for transactions older than 10 minutes (done 1 July 2026; ARCH-006).
- Document manual sweeper runs (RUN-009, done).
