---
id: DB-009
title: Database migrations
type: database
version: 1
updated: 2026-04-22
status: current
---

# Database migrations

## How we change the database

All changes to tables go through migration files in the `migrations/` folder of each service. A migration file has a number, for example `0042_add_partner_ref_index.sql`.

## Steps

1. Write the migration and test it on your laptop with `make migrate`.
2. Open a merge request. CI runs all migrations on a fresh database.
3. When the service is deployed with `kpctl deploy`, migrations run first. If a migration fails, the deploy stops.

## Rules

- Never edit a migration that already ran in production. Write a new one.
- Large tables: add indexes with `CREATE INDEX CONCURRENTLY` so the table is not locked.
- Every migration needs a way back (a "down" step) or a written reason why not.
