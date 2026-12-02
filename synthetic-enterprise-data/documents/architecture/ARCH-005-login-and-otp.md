---
id: ARCH-005
title: Login, PIN and OTP flow
type: architecture
version: 2
updated: 2026-05-30
status: current
---

# Login, PIN and OTP flow

## Normal login

1. The user types their phone number and 4-digit PIN in the app.
2. The app calls `POST /v2/auth/login`. auth-service checks the PIN.
   - Wrong PIN: **KP-1001**.
   - After 5 wrong PINs in a row the account is locked: **KP-1002**. Only support can unlock it (see RUN-011).
3. If the PIN is right, auth-service returns an access token. The token is valid for 60 minutes.
4. auth-service stores the session in Redis.

## New phone: OTP check

If the user logs in from a phone we have not seen before, we also send a one-time code (OTP) by SMS.

1. auth-service creates a 6-digit code and stores it in the `otp_codes` table.
2. notification-service sends the SMS through SMSBridge, our SMS provider.
3. The user types the code in the app (`POST /v2/auth/otp/verify`).
   - The code is valid for **5 minutes**. After that: **KP-1003** (OTP expired).
   - Wrong code: **KP-1004**. After 3 wrong codes the user must request a new one.

## Sessions

A session ends when the user logs out, or after **15 minutes without any activity** (idle timeout). The app then asks for the PIN again.

## Things that often go wrong

- SMS arrives late because SMSBridge is slow, so the code expires before the user types it (KP-1003).
- Users type an old code from a previous SMS (KP-1004).
