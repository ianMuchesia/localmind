---
id: DB-007
title: Read replica and replication lag
type: database
version: 1
updated: 2026-08-15
status: current
---

# Read replica and replication lag

## What the replica is

A copy of the primary database that follows it a little behind. Reports and the merchant-dashboard read from the replica so they do not slow down payments.

## Replication lag

Lag is how far behind the replica is. Normally under 1 second. An alert (DatabaseReplicationLag) fires above 30 seconds.

## What users see when lag is high

The merchant-dashboard shows old data. A payment that is already `SUCCESS` in the app can still show `PENDING` on the merchant-dashboard. The app itself reads from the primary, so the app is correct.

## Common causes of lag

- A very long report query on the replica (see INC-010).
- Heavy writes during big batch jobs.
- Network problems between primary and replica.

What to do: see RUN-012.
