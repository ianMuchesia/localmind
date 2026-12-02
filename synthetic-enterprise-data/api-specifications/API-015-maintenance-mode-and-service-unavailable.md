---
id: API-015
title: Maintenance mode and service unavailable
type: api
version: 1
updated: 2026-05-12
status: current
---

# Maintenance mode and service unavailable

## What clients see

During maintenance, the api-gateway answers every request with HTTP 503 and **KP-5030**, plus a `Retry-After` header.

## Status page

The current state is shown on the public status page. The app shows a banner "Kiboko Pay is under maintenance" when it receives KP-5030.

## Not the same as KP-5003

KP-5003 (HTTP 429) means one client sends too many requests. KP-5030 (HTTP 503) means the whole service is unavailable.

How to switch maintenance mode on and off: RUN-014.
