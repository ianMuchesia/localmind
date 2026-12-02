---
id: SUP-002
title: Customer did not receive the OTP SMS
type: support
version: 2
updated: 2026-06-03
status: current
---

# Customer did not receive the OTP SMS

## What the customer says

"The app asks for a code but I never got the SMS" or "the code says expired" (KP-1003).

## What to check

1. Is there an SMS delay incident? Check the incident channel and the OtpSmsDelay alert (RUN-010).
2. Is the phone number correct in the user's profile?
3. Did the user request several codes? Only the newest one works; older codes give KP-1004.

## What to tell the customer

- Wait 1 minute, then press "Resend code". At most 3 resends per 15 minutes.
- Use the newest code only.
- Codes expire after 5 minutes.

## Never

Never ask the customer to read the code to you, and never read a code to them. Support cannot see codes anyway (they are stored as a hash).
