---
id: POL-002
title: Manual changes to transaction status
type: policy
version: 2
updated: 2026-07-15
status: current
supersedes: SUP-007
---

# Manual changes to transaction status

## Rule

**Nobody changes the status of a transaction by hand**: not in the database, not in the support console. Only payments-service, callback-worker and the pending-sweeper may change a status.

The "Force complete" button was removed from the support console on 15 July 2026.

## Why

- A customer's SMS can be fake. Marking a top-up SUCCESS based on a screenshot gave free money to fraudsters several times in 2025.
- The pending-sweeper asks PartnerNet directly and gives the true final status within minutes.
- Manual changes break the link between our records and PartnerNet's records.

## What to do instead

Escalate stuck transactions (SUP-013). Engineering can run the sweeper for a single transaction (RUN-009).

## Exceptions

Only with written approval from the head of operations **and** the head of engineering, logged in `audit_log`.

This policy replaces all older guidance, including the 2025 support FAQ.
