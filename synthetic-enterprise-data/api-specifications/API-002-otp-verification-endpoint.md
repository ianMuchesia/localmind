---
id: API-002
title: OTP verification endpoint
type: api
version: 2
updated: 2026-05-30
status: current
---

# OTP verification endpoint

## Endpoint

`POST /v2/auth/otp/verify` with body `{"phone": "+2547...", "code": "482913"}`.

## Responses

- HTTP 200 with an access token: code correct.
- **KP-1003**: the code expired (codes live 5 minutes).
- **KP-1004**: wrong code. After 3 wrong codes, the user must request a new one.

## Asking for a new code

`POST /v2/auth/otp/resend`. At most 3 resends per 15 minutes per phone number; more returns **KP-5003** (rate limit).
