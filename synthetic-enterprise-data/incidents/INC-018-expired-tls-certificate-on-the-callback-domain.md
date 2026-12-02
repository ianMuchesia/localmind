---
id: INC-018
title: Expired TLS certificate on the callback domain
type: incident
version: 1
updated: 2026-07-27
status: current
---

# Expired TLS certificate on the callback domain

**Severity:** SEV-1 · **Date:** 2026-07-27 · **Status:** closed

## Summary

The TLS certificate for `callbacks.kibokopay.example` expired at midnight. PartnerNet's systems refused to connect, so no callbacks reached us for 6 hours. From our side it looked like PartnerNet had simply stopped sending.

## Impact

About 11,000 top-ups and withdrawals stayed PENDING through the morning. The pending-sweeper settled them after the fix.

## Timeline (EAT)

- 00:00 Certificate expires.
- 00:00 to 06:00 No callbacks arrive. (The new "no callbacks" alert only works during the day.)
- 06:15 PendingTooLong alert fires as morning traffic grows.
- 06:40 PartnerNet reports TLS handshake failures.
- 07:05 New certificate installed. Callbacks resume.

## Root cause

The callback domain's certificate was the only one still renewed by hand. The automatic renewal system covered all other domains. The reminder email went to a former employee's address.

## Fix

Installed a new certificate and moved the domain to automatic renewal.

## Follow-up actions

- All certificates renewed automatically (done).
- Alert 14 days before any certificate expires (done).
- The "no callbacks" alert also runs at night, with a lower threshold (done).
