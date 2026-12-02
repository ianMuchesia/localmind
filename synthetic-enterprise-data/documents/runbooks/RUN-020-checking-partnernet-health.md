---
id: RUN-020
title: Checking PartnerNet health
type: runbook
version: 1
updated: 2026-04-18
status: current
---

# Checking PartnerNet health

## Their status API

partner-connector exposes PartnerNet's health on our side: `kpctl partner status`. It shows:

- request success rate in the last 15 minutes
- average response time
- whether PartnerNet's own status API answers

## Reading it

- Success rate below 90% or response time above 5 seconds: PartnerNet is struggling. Expect **KP-3001** (timeouts) on top-ups and withdrawals.
- Status API not answering: the pending-sweeper cannot settle anything until it returns.

## What to do when PartnerNet is down

We cannot fix their side. Post an app banner ("Top-ups are delayed"), tell support, and contact the PartnerNet operations desk. Do not restart our services; it does not help and can make the backlog worse.
