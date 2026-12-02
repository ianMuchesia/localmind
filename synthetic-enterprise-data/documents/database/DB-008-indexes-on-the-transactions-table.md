---
id: DB-008
title: Indexes on the transactions table
type: database
version: 2
updated: 2026-06-02
status: current
---

# Indexes on the transactions table

## Why indexes matter

Without the right index, the database reads the whole `transactions` table (millions of rows) to answer a simple question. That makes APIs slow and can time out.

## Important indexes

| Index | Used by |
|---|---|
| `(status, created_at)` | pending-sweeper and the "stuck top-ups" query |
| `(user_id, created_at DESC)` | `GET /v2/transactions` list in the app |
| `(partner_ref)` unique | callback-worker lookup |

## Rule

Every migration that changes `transactions` must keep these indexes. CI runs a check that fails the build if one is missing (added after INC-013).
