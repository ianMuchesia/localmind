---
id: INC-014
title: Friday deploy broke callbacks for merchants with non-English names
type: incident
version: 1
updated: 2026-06-12
status: current
---

# Friday deploy broke callbacks for merchants with non-English names

**Severity:** SEV-1 · **Date:** 2026-06-12 · **Status:** closed

## Summary

callback-receiver 2.7.0 was deployed on Friday at 17:30. It returned HTTP 500 for callbacks whose metadata contained non-ASCII characters (for example merchant names with accents or Swahili punctuation). Most engineers had already left, and the problem was only understood on Saturday morning.

## Impact

About 7% of callbacks failed for 15 hours. 9,800 transactions were PENDING; the pending-sweeper settled most of them, but weekend support queues were very long.

## Timeline (EAT)

- Fri 17:30 callback-receiver 2.7.0 deployed.
- Fri 17:40 HTTP 500 on some callbacks. Gateway error rate stays below the alert threshold.
- Fri 21:00 PendingTooLong alert fires. The on-call engineer restarts callback-receiver; no change.
- Sat 08:30 Second engineer finds the error `UnicodeEncodeError` in logs.
- Sat 08:45 Rollback to 2.6.3. Failures stop.

## Root cause

Version 2.7.0 changed how the request body was logged and used a text encoding that fails on non-ASCII characters; the exception made the whole request fail. Tests had only English test data. The Friday-evening timing meant slow detection and a tired, alone on-call engineer.

## Fix

Rolled back to 2.6.3. Fixed version 2.7.1 deployed on Tuesday.

## Follow-up actions

- No production deploys on Friday after 15:00 EAT without approval (done; POL-001).
- Test data includes non-English names (done).
- Logging must never make a request fail (done).
