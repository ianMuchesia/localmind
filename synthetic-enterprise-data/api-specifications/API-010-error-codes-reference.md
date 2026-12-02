---
id: API-010
title: Error codes reference
type: api
version: 4
updated: 2026-09-21
status: current
---

# Error codes reference

Every error response has the shape `{"error_code": "KP-xxxx", "message": "..."}`.

## Login (1xxx)

- **KP-1001** wrong PIN
- **KP-1002** account locked after 5 wrong PINs
- **KP-1003** OTP expired (older than 5 minutes)
- **KP-1004** OTP wrong

## Payments (2xxx)

- **KP-2001** not enough balance
- **KP-2002** daily limit reached
- **KP-2003** recipient or merchant not found

## PartnerNet (3xxx)

- **KP-3001** PartnerNet did not answer in time
- **KP-3002** PartnerNet rejected the request

## Callbacks (4xxx)

- **KP-4012** callback signature invalid. The secret does not match. Not a duplicate.
- **KP-4013** callback for an unknown transaction. The partner_ref is not in our database.
- **KP-4021** duplicate callback. Already processed; harmless.

Careful: KP-4012 and KP-4021 look alike but mean very different things.

## Platform (5xxx)

- **KP-5003** rate limit exceeded (HTTP 429)
- **KP-5030** service unavailable, usually maintenance (HTTP 503)

Careful: KP-5003 means "you are sending too many requests"; KP-5030 means "we are down".
