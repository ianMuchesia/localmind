---
id: INC-019
title: Database primary ran out of disk space
type: incident
version: 1
updated: 2026-08-10
status: current
---

# Database primary ran out of disk space

**Severity:** SEV-1 · **Date:** 2026-08-10 · **Status:** closed

## Summary

The disk of the database primary filled up with write-ahead log files because the backup system stopped copying them. When the disk was full, the database stopped accepting writes. All payments failed for 25 minutes.

## Impact

All payment types failed for 25 minutes (gateway returned 5xx). Logins also failed because auth-service could not save login records.

## Timeline (EAT)

- 4 August The backup system's credentials expire. Write-ahead log files stop being copied and start piling up.
- 10 August 14:02 Disk reaches 100%. Writes fail.
- 14:04 GatewayErrorRate alert fires.
- 14:20 Cause found. Backup credentials renewed; old log files copied and removed.
- 14:27 Database accepts writes again.

## Root cause

The backup system's credentials expired and nobody noticed, because backup failures only created a ticket. The disk-usage alert at 75% also only created a ticket, which sat in a queue for two days.

## Fix

Renewed credentials, freed the disk.

## Follow-up actions

- Backup failures page the on-call engineer (done).
- Disk usage above 85% pages (done; 75% still creates a ticket).
- Credentials with an expiry date are tracked in one calendar (done).
