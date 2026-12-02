---
id: API-006
title: Withdrawal endpoint
type: api
version: 2
updated: 2026-07-09
status: current
---

# Withdrawal endpoint

## Endpoint

`POST /v2/withdrawals` with body `{"amount": 1000}`.

## What happens

1. The amount is moved from `balance` to `held` in the wallet.
2. The request goes to PartnerNet. Status is `PENDING`.
3. Callback "succeeded": held money is removed, status `SUCCESS`.
4. Callback "failed", or still PENDING after 24 hours: held money goes back to `balance`, status `REVERSED`.

## Errors

KP-2001 (not enough balance), KP-3001, KP-3002.
