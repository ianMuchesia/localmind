---
id: INC-021
title: Nightly cleanup job deleted fresh OTP codes
type: incident
version: 1
updated: 2026-09-30
status: current
---

# Nightly cleanup job deleted fresh OTP codes

**Severity:** SEV-3 · **Date:** 2026-09-30 · **Status:** closed

## Summary

A change to the nightly cleanup job made it calculate the 7-day cut-off in the wrong timezone and with the wrong sign. At 02:00 EAT it deleted all OTP codes, including codes sent seconds earlier. Users verifying a new phone at that time got KP-1003 or KP-1004.

## Impact

About 150 users trying to log in on a new phone between 02:00 and 02:05 EAT failed for 3 nights.

## Timeline (EAT)

- 27 September db-cleanup job updated.
- 28 to 30 September small KP-1003 spike at 02:00 every night.
- 30 September 09:30 An engineer notices the nightly pattern on the dashboard.
- 30 September 14:00 Bug fixed.

## Root cause

The new code computed `now() + interval '7 days'` in local time instead of `now() - interval '7 days'` in UTC. Every code was "older" than the cut-off. There was no safety check on the cut-off value.

## Fix

Fixed the calculation and added a safety check (DB-006).

## Follow-up actions

- The job refuses to run if the cut-off is less than 1 hour in the past (done).
- Night-time error spikes appear on the morning on-call review (done).
