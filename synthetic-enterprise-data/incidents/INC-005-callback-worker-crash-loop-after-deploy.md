---
id: INC-005
title: callback-worker crash loop after deploy
type: incident
version: 1
updated: 2026-02-27
status: current
---

# callback-worker crash loop after deploy

**Severity:** SEV-2 · **Date:** 2026-02-27 · **Status:** closed

## Summary

A new version of callback-worker crashed on every callback that had no `metadata` field. The pods restarted again and again (CrashLoopBackOff), the `callbacks.incoming` queue grew to 18,000 messages, and top-ups stayed PENDING.

## Impact

Top-ups and withdrawals were delayed for 50 minutes. Callbacks were not lost: they waited in the queue because callback-receiver kept accepting them.

## Timeline (EAT)

- 16:10 callback-worker 3.9.0 deployed.
- 16:14 Pods start crashing. Queue length grows.
- 16:21 CallbackQueueBacklog alert fires.
- 16:35 The engineer restarts callback-worker twice; it keeps crashing.
- 16:48 Rollback to 3.8.4 (RUN-002).
- 17:00 Queue drains back to normal.

## Root cause

Version 3.9.0 read `metadata.channel` without checking that `metadata` exists. Some PartnerNet callbacks (top-ups made by USSD) have no metadata at all. The test data only contained callbacks with metadata.

## Fix

Rolled back. Version 3.9.1 added the missing check and tests with real callback examples.

## Follow-up actions

- Restarting does not fix a code bug: roll back first when pods crash right after a deploy (added to RUN-003).
- Keep a library of real (anonymised) callback examples for tests (done).
- The queue design worked: no callbacks were lost.
