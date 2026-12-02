---
id: RUN-015
title: Restoring the database from backup
type: runbook
version: 1
updated: 2026-08-15
status: current
---

# Restoring the database from backup

## Who may do this

Only the on-call database engineer together with the head of infrastructure. A production restore means downtime and possibly losing recent data.

## Decide first

- Can the problem be fixed without a restore (for example by undoing one bad change)? Restores are the last option.
- Which point in time? We can restore to any minute in the last 7 days (DB-010).

## Steps (summary)

1. Put the API in maintenance mode (RUN-014).
2. Stop callback-worker and pending-sweeper so nothing writes to the database.
3. `kpctl db restore --to "2026-08-14T22:10:00Z" --target new-primary`.
4. Check the restored database: row counts, latest transactions, and a test login.
5. Switch the services to the new primary, start the workers, and switch maintenance off.
6. Run the pending-sweeper to settle anything that happened during the gap.

The last restore drill took 48 minutes from start to finish.
