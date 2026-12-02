---
id: INC-002
title: Users logged out and login errors after a Redis restart
type: incident
version: 1
updated: 2026-01-20
status: current
---

# Users logged out and login errors after a Redis restart

**Severity:** SEV-3 · **Date:** 2026-01-20 · **Status:** closed

## Summary

During routine maintenance a Redis node was restarted at 14:00, in the middle of the day. All users were logged out at once. The app showed a generic "Something went wrong" message instead of asking users to log in again.

## Impact

About 60,000 active users were logged out. Login traffic was 9 times higher than normal for 20 minutes. Some users thought their accounts were hacked and called support.

## Timeline (EAT)

- 14:00 Infrastructure team restarts the Redis node to apply an update.
- 14:01 All sessions disappear. The app receives HTTP 401 on every call.
- 14:02 Support starts receiving calls.
- 14:20 Login traffic returns to normal.

## Root cause

Redis holds all login sessions, so a restart ends every session. The restart was done during peak hours because nobody had written down that it logs everyone out. The app treated the unexpected 401 as a crash and showed a generic error.

## Fix

No technical fix was needed; users logged in again. The app was later changed to show "Please log in again".

## Follow-up actions

- Redis restarts only between 02:00 and 05:00 EAT (RUN-017, done).
- App: show a clear login screen when the session disappears (done in app version 5.3).
