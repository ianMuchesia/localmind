---
id: RUN-012
title: Handling high database replication lag
type: runbook
version: 1
updated: 2026-08-15
status: current
---

# Handling high database replication lag

## Symptoms

- Alert DatabaseReplicationLag (replica more than 30 seconds behind).
- Merchants say the dashboard shows payments as PENDING while customers see SUCCESS (DB-007).

## Steps

1. Check the lag: `kpctl db lag`.
2. Find long-running queries on the replica: `kpctl db top --replica`. Reports running for many minutes are the usual cause (INC-010).
3. Cancel the long query if it is a report: `kpctl db cancel <pid> --replica`. Tell the owner of the report.
4. If there is no long query, check the network between primary and replica and the disk on the replica.

## Important

The mobile app reads from the primary, so customers always see the correct status. High lag affects reports and the merchant-dashboard only. Do not move app reads to the replica as a "fix".
