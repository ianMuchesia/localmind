---
id: API-004
title: Pay merchant endpoint
type: api
version: 1
updated: 2026-06-18
status: current
---

# Pay merchant endpoint

## Endpoint

`POST /v2/payments/merchant`

```json
{"merchant_code": "SHOP4821", "amount": 820}
```

## What happens

The money moves from the user's wallet to the merchant's wallet immediately, like send-money. Then we notify the merchant through their webhook (API-013).

## Responses

Same as send-money (KP-2001, KP-2002). Unknown merchant code returns **KP-2003**.
