---
id: RUN-014
title: Putting the API in maintenance mode
type: runbook
version: 2
updated: 2026-05-12
status: current
---

# Putting the API in maintenance mode

## Switching on

1. Announce the maintenance at least 24 hours before (status page, app banner, merchant email).
2. At the start time: `kpctl gateway maintenance on --message "Planned maintenance until 03:00 EAT"`.
3. All API calls now return HTTP 503 with **KP-5030**. PartnerNet callbacks are **not** blocked: callback-receiver is excluded from maintenance mode so that we do not lose results.

## Switching off

1. `kpctl gateway maintenance off`.
2. Check that the api-gateway returns normal responses: `curl https://api.kibokopay.example/health`.
3. Update the status page.

## Safety check

Since INC-012, kpctl asks for an end time when switching on and sends a reminder to the on-call engineer 15 minutes after that time if maintenance is still on.
