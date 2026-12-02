---
id: DB-002
title: The callbacks table
type: database
version: 2
updated: 2026-09-21
status: current
---

# The callbacks table

## What it stores

Every callback that PartnerNet sends us, exactly as received, after the signature check passed.

## Main columns

| Column | Meaning |
|---|---|
| `id` | row ID |
| `partner_ref` | PartnerNet's reference for the transaction |
| `result` | `succeeded` or `failed` |
| `received_at` | when callback-receiver got it |
| `processed_at` | when callback-worker finished it (empty = not yet processed) |
| `raw_body` | the full JSON body |

## How duplicates are detected

There is a unique index on (`partner_ref`, `result`). If PartnerNet sends the same callback again, the insert fails and callback-receiver answers **KP-4021** (duplicate callback). The transaction is not changed twice.

## Finding callbacks that were received but never processed

```sql
SELECT partner_ref, received_at FROM callbacks
WHERE processed_at IS NULL AND received_at < now() - interval '5 minutes';
```
If this returns many rows, callback-worker is probably down or the queue is stuck (see RUN-003 and RUN-016).

## Retention

Rows older than 90 days are moved to the archive table by the nightly cleanup job (DB-006).
