---
id: RUN-010
title: Handling OTP SMS delays
type: runbook
version: 2
updated: 2026-06-03
status: current
---

# Handling OTP SMS delays

## Symptoms

- The OtpSmsDelay alert fires (median SMS delivery time above 60 seconds for 10 minutes).
- Many **KP-1003** (OTP expired) errors: users receive the code after it has already expired.
- Support gets many "I did not receive the code" calls.

## Steps

1. Check SMSBridge's status page and delivery report in the notification-service dashboard. Look at delivery time per mobile network: if only one network is slow, the problem is between SMSBridge and that network.
2. If SMSBridge is slow for more than 10 minutes, switch OTP messages to the backup SMS route: `kpctl config set notification-service sms.otp_route=backup`. The backup route costs more, so switch back when the main route recovers.
3. Do **not** make OTP codes live longer than 5 minutes as a quick fix. Longer codes are less safe, and the security team must approve such a change.
4. Tell support so they can explain the delay to users.

## After

Switch back: `kpctl config set notification-service sms.otp_route=main`. Note both switch times in the incident channel.
