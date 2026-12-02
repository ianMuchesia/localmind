---
id: INC-016
title: Many accounts locked after an app update
type: incident
version: 1
updated: 2026-06-29
status: current
---

# Many accounts locked after an app update

**Severity:** SEV-2 · **Date:** 2026-06-29 · **Status:** closed

## Summary

Android app version 5.6.0 sent the login request twice when the network was slow. If the user typed a wrong PIN once, it counted as two wrong PINs. Many users reached 5 wrong PINs much faster and were locked with KP-1002.

## Impact

About 5,500 accounts were locked in 3 days. Support had to unlock them one by one, which overloaded the support team.

## Timeline (EAT)

- 26 June Android 5.6.0 released.
- 27 to 28 June KP-1002 errors 6 times higher than normal. Support unlocks accounts manually.
- 29 June 10:00 A support lead escalates: "too many lockouts to be users' fault".
- 29 June 15:00 Engineers find the double request in the app's retry code.
- 29 June 18:00 Android 5.6.1 released. Locked accounts unlocked in bulk with an audited script.

## Root cause

The app's network library retried login requests automatically on timeout. Login is not safe to repeat, because each wrong PIN counts. The server had no protection against the same login request arriving twice.

## Fix

Released 5.6.1 without automatic retry for login. Bulk unlock with an audit_log entry per account.

## Follow-up actions

- auth-service ignores a second identical login request within 2 seconds (done).
- RUN-011: many lockouts at once means a bug, escalate (done).
