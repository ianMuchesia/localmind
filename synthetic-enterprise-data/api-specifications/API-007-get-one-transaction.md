---
id: API-007
title: Get one transaction
type: api
version: 1
updated: 2026-04-02
status: current
---

# Get one transaction

## Endpoint

`GET /v2/transactions/{id}`

## Response

```json
{"id": "tx_8f3k2", "type": "topup", "amount": 2000, "status": "PENDING",
 "error_code": null, "created_at": "2026-04-02T09:12:44Z"}
```

Reads from the primary database, so the status is always up to date. Returns HTTP 404 if the transaction does not belong to the logged-in user.
