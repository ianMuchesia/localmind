---
id: DB-010
title: Database backups and restore
type: database
version: 1
updated: 2026-08-15
status: current
---

# Database backups and restore

## Backups

- Full backup every night at **01:00 EAT**.
- Continuous copy of the write-ahead log, so we can restore to any minute in the last **7 days**.
- Backups are stored in a separate data centre.

## Restore drills

Every three months we restore last night's backup into a test environment and check that the app works on it. The last drill took 48 minutes.

## How to restore

See RUN-015. Only the on-call database engineer and the head of infrastructure may start a production restore.
