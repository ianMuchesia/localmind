---
id: INC-012
title: Maintenance mode left on for 40 minutes after planned work
type: incident
version: 1
updated: 2026-05-08
status: current
---

# Maintenance mode left on for 40 minutes after planned work

**Severity:** SEV-2 · **Date:** 2026-05-08 · **Status:** closed

## Summary

After planned database maintenance, the engineer forgot to switch off maintenance mode. For 40 minutes after the announced end time, every API call returned HTTP 503 with KP-5030.

## Impact

The app was unusable for all users for 40 extra minutes (03:00 to 03:40 EAT). Traffic was low because of the hour, but early-morning merchants could not take payments.

## Timeline (EAT)

- 01:00 Maintenance mode switched on as planned.
- 02:45 Database work finishes.
- 03:00 Announced end time. Maintenance mode still on.
- 03:35 A merchant calls the support night line.
- 03:40 Maintenance mode switched off.

## Root cause

Switching maintenance mode off was a manual step with no reminder. The engineer finished the database work, wrote notes, and went to sleep.

## Fix

Switched maintenance mode off.

## Follow-up actions

- `kpctl gateway maintenance on` requires an end time and reminds the on-call engineer 15 minutes after it (done; RUN-014).
- Planned maintenance needs two people (done).
