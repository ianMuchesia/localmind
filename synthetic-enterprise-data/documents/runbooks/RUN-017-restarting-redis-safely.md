---
id: RUN-017
title: Restarting Redis safely
type: runbook
version: 1
updated: 2026-03-30
status: current
---

# Restarting Redis safely

## What happens when Redis restarts

Redis holds login sessions. A restart logs out every user: they must type their PIN again. No money data is in Redis, so nothing financial is lost. OTP rate-limit counters also reset.

## When it is allowed

Only in the low-traffic window between 02:00 and 05:00 EAT, unless Redis is already broken.

## Steps

1. Announce in `#incidents` (users will be logged out).
2. `kpctl redis restart --confirm`.
3. Watch the login rate: expect a spike of logins in the next 30 minutes. That is normal.

After INC-002, the app shows "Please log in again" instead of a generic error when its session disappears.
