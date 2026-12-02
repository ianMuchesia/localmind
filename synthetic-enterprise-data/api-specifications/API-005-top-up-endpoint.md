---
id: API-005
title: Top-up endpoint
type: api
version: 2
updated: 2026-07-09
status: current
---

# Top-up endpoint

## Endpoint

`POST /v2/topups` with body `{"amount": 2000}`.

## Response

HTTP 202 `{"transaction_id": "tx_...", "status": "PENDING"}`. The final result comes later (see ARCH-003). The app should poll `GET /v2/transactions/{id}` every 5 seconds for up to 2 minutes, then show "We will notify you".

## Errors

- **KP-3001**: PartnerNet did not answer in 10 seconds.
- **KP-3002**: PartnerNet rejected the request (for example the user's PartnerNet account has no money).
