---
id: POL-001
title: Deployment and change freeze policy
type: policy
version: 2
updated: 2026-06-19
status: current
---

# Deployment and change freeze policy

## Rules

1. All production deploys go through `kpctl` (RUN-001).
2. Every deploy needs one approving review and green CI.
3. **No production deploys on Friday after 15:00 EAT, on weekends, or on public holidays**, unless approved by the head of engineering or it is the fix for an active incident.
4. A change freeze applies from 20 December to 3 January.
5. Rollbacks are always allowed and need no approval.

## Why

Most of our worst incidents started with a change made when few people were around to notice problems (INC-014).
