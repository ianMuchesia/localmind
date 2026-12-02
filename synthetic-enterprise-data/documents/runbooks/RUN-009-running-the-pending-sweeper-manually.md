---
id: RUN-009
title: Running the pending-sweeper manually
type: runbook
version: 2
updated: 2026-07-09
status: current
---

# Running the pending-sweeper manually

## When to use this

The pending-sweeper runs every 5 minutes by itself. Run it by hand only after an incident, when many callbacks were lost and you want results faster, or to check one specific transaction.

## Steps

1. All PENDING older than 10 minutes: `kpctl jobs run pending-sweeper`.
2. One transaction: `kpctl jobs run pending-sweeper -- --tx tx_8f3k2`.
3. Read the job log. Each transaction ends with one of:
   - `settled SUCCESS` or `settled FAILED`
   - `still waiting` (the user has not confirmed on their phone yet)
   - `partner status unavailable` (PartnerNet's status API is down; try later)

## Limits

Each run handles at most 500 transactions. After a big incident, run it several times, a few minutes apart, so you do not overload PartnerNet's status API. (In INC-017, 3,000 stuck withdrawals took over an hour to settle because of this limit.)

## Logging

Write the run in `audit_log` with the ticket number.
