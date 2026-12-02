---
id: DB-001
title: The transactions table
type: database
version: 3
updated: 2026-07-09
status: current
---

# The transactions table

## What it stores

One row for every payment: send money, pay merchant, top-up and withdrawal.

## Main columns

| Column | Meaning |
|---|---|
| `id` | our transaction ID, for example `tx_8f3k2` |
| `type` | `send`, `merchant`, `topup`, `withdraw` |
| `amount` | amount in shillings |
| `status` | `PENDING`, `SUCCESS`, `FAILED`, `REVERSED` |
| `error_code` | for example `KP-3001`, empty when successful |
| `partner_ref` | PartnerNet's reference, only for top-ups and withdrawals |
| `created_at`, `updated_at` | timestamps in UTC |

## Rules

- Only payments-service, callback-worker and pending-sweeper may change `status`.
- Nobody changes `status` by hand in the database (see POL-002).
- Times are stored in UTC. The app shows them in East Africa Time (EAT, UTC+3).

## Useful query: stuck top-ups

```sql
SELECT id, partner_ref, created_at FROM transactions
WHERE status = 'PENDING' AND type = 'topup'
  AND created_at < now() - interval '10 minutes'
ORDER BY created_at;
```
Run it on the read replica, not the primary.
