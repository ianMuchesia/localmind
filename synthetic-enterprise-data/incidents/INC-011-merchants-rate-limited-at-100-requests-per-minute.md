---
id: INC-011
title: Merchants rate-limited at 100 requests per minute again
type: incident
version: 1
updated: 2026-04-30
status: current
---

# Merchants rate-limited at 100 requests per minute again

**Severity:** SEV-3 · **Date:** 2026-04-30 · **Status:** closed

## Summary

An api-gateway configuration was rebuilt from an old template. The rate limit went back from 300 to 100 requests per minute. Busy merchants received HTTP 429 with KP-5003.

## Impact

About 40 large merchants had failed requests for 3 hours. Their own systems retried, which made the problem worse.

## Timeline (EAT)

- 09:00 api-gateway config regenerated during a gateway upgrade.
- 09:30 KP-5003 responses rise sharply.
- 11:50 Merchant team escalates complaints.
- 12:10 The limit is found to be 100/min. Restored to 300/min at 12:20.

## Root cause

The gateway upgrade used a configuration template copied from an old wiki page (the old rate-limit document, still online and marked superseded). The 300/min limit had been set in March 2026 directly in the live config and never added to the template.

## Fix

Set the limit back to 300 requests per minute.

## Follow-up actions

- Rate limits live in the Git configuration repository only, never edited live (done).
- Old documents marked superseded must link to their replacement (done).
