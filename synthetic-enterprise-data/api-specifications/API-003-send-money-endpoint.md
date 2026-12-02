---
id: API-003
title: Send money endpoint
type: api
version: 2
updated: 2026-06-18
status: current
---

# Send money endpoint

## Endpoint

`POST /v2/payments/send`

```json
{"to_phone": "+254711000000", "amount": 1500, "note": "lunch"}
```

Send the header `Idempotency-Key` with a unique value per payment (see API-014).

## Responses

- HTTP 200 `{"transaction_id": "tx_...", "status": "SUCCESS"}`
- **KP-2001**: not enough balance
- **KP-2002**: daily limit reached
- **KP-2003**: recipient not found (the phone number has no Kiboko Pay account)

Send-money never returns PENDING (see ARCH-002).
