---
id: INC-007
title: Users received two SMS for one top-up
type: incident
version: 1
updated: 2026-03-24
status: current
---

# Users received two SMS for one top-up

**Severity:** SEV-3 · **Date:** 2026-03-24 · **Status:** closed

## Summary

After a database migration, duplicate PartnerNet callbacks were processed twice instead of being rejected with KP-4021. The wallet was protected by a second check, so no money was added twice, but users got two "top-up successful" SMS messages.

## Impact

About 2% of top-ups (around 3,000) produced duplicate SMS for 2 days. Some users thought they had been charged twice.

## Timeline (EAT)

- 22 March 23:00 Migration 0057 recreates the `callbacks` table indexes.
- 23 March Support sees some "two messages" complaints but treats them as SMS provider issues.
- 24 March 10:15 An engineer notices KP-4021 responses dropped to zero, which is unusual.
- 24 March 11:30 The unique index on (`partner_ref`, `result`) is found missing.
- 24 March 12:05 Index recreated. Duplicates are rejected again with KP-4021.

## Root cause

Migration 0057 dropped and recreated indexes but forgot the unique index that detects duplicate callbacks (DB-002). Without it, duplicates were inserted and sent to callback-worker. wallet-service's own check (one credit per transaction) prevented double money, but notifications were sent twice.

## Fix

Recreated the unique index. Sent an explanatory SMS to affected users.

## Follow-up actions

- CI checks that required indexes exist after migrations (done; DB-008).
- Alert when duplicate (KP-4021) responses drop to zero for a whole day, because some duplicates are always expected (done).
