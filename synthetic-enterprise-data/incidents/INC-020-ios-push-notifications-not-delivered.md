---
id: INC-020
title: iOS push notifications not delivered
type: incident
version: 1
updated: 2026-08-28
status: current
---

# iOS push notifications not delivered

**Severity:** SEV-3 · **Date:** 2026-08-28 · **Status:** closed

## Summary

The certificate that lets notification-service send push notifications to iPhones expired. iOS users stopped receiving push messages for 2 days. SMS notifications kept working.

## Impact

iOS users (about 30% of users) received no push notifications for 2 days. Android was not affected.

## Timeline (EAT)

- 26 August Push certificate expires.
- 27 August A few tickets about "no notifications on iPhone".
- 28 August 11:00 Mobile team confirms push failures in notification-service logs.
- 28 August 12:30 New certificate uploaded.

## Root cause

The push certificate was not included in the certificate expiry alerts (INC-018 follow-up covered TLS certificates only).

## Fix

Uploaded a new push certificate.

## Follow-up actions

- Include push certificates in the expiry alert (done).
- Alert when push delivery success rate drops below 90% (done).
