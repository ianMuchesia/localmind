---
id: INC-025
title: Staging configuration deployed to production
type: incident
version: 1
updated: 2026-11-18
status: current
---

# Staging configuration deployed to production

**Severity:** SEV-1 · **Date:** 2026-11-18 · **Status:** closed

## Summary

A production deploy of partner-connector used the staging configuration file by mistake. partner-connector sent all requests to PartnerNet's test environment, which rejected them. All top-ups and withdrawals failed with KP-3002 (PartnerNet rejected the request) for 25 minutes.

## Impact

About 4,000 top-up and withdrawal attempts failed. No money moved, so nothing needed to be reversed.

## Timeline (EAT)

- 11:00 partner-connector deploy with the wrong values file.
- 11:02 KP-3002 rate goes to 100%.
- 11:10 GatewayErrorRate does not fire (KP-3002 is a 4xx-style business error).
- 11:20 Support escalates. Engineer sees the test URL in the config.
- 11:25 Rollback (RUN-002).

## Root cause

`kpctl deploy` accepted any values file, and the staging and production files had similar names. Alerts did not cover business errors like KP-3002.

## Fix

Rolled back to the previous version with production configuration.

## Follow-up actions

- kpctl refuses a values file whose environment does not match the cluster (done).
- Alert when KP-3002 is above 20% for 5 minutes (done).
