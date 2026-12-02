---
id: SUP-006
title: Merchant says payment not received but customer shows success
type: support
version: 1
updated: 2026-04-28
status: current
---

# Merchant says payment not received but customer shows success

## The situation

The customer's app shows `SUCCESS`, but the shop's merchant-dashboard shows nothing or `PENDING`.

## Why it happens

- The merchant-dashboard reads from the read replica, which can be a few seconds or, rarely, minutes behind (DB-007).
- The merchant's own system did not receive our webhook (API-013).

## What to do

1. Check the transaction in the support console (it reads the primary, so it is correct).
2. If it is `SUCCESS`, the shop has been paid. Tell the merchant to refresh after one minute.
3. If the dashboard shows "data may be delayed", there is replication lag; tell level 2.
4. If webhooks are failing, point the merchant to "Undelivered events" in their dashboard.
