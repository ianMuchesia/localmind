---
id: INC-013
title: Transaction list in the app became very slow
type: incident
version: 1
updated: 2026-05-26
status: current
---

# Transaction list in the app became very slow

**Severity:** SEV-3 · **Date:** 2026-05-26 · **Status:** closed

## Summary

After a migration, the index `(user_id, created_at DESC)` on the transactions table was missing. `GET /v2/transactions` took 4 to 9 seconds instead of 80 milliseconds, and the database CPU was high.

## Impact

The "History" screen in the app was slow or timed out for most users for 5 hours. Payments themselves still worked.

## Timeline (EAT)

- 10:00 payments-service 4.11.0 deployed with migration 0063.
- 10:30 p99 response time of the list endpoint above 4 seconds.
- 14:20 Database engineer finds full table scans in the slow query log.
- 15:05 Index recreated with `CREATE INDEX CONCURRENTLY`.

## Root cause

Migration 0063 rebuilt the transactions table to add a column and did not recreate one of the indexes. Without it, every list request read millions of rows.

## Fix

Recreated the index (DB-008).

## Follow-up actions

- CI fails if required indexes are missing (done).
- Alert on p99 of the list endpoint (done).
