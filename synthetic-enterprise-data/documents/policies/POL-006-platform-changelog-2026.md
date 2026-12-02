---
id: POL-006
title: Platform changelog 2026
type: policy
version: 8
updated: 2026-11-20
status: current
---

# Platform changelog 2026

Important changes to how Kiboko Pay works, newest first.

- **18 Nov 2026**: kpctl refuses configuration files for the wrong environment (after INC-025).
- **5 Nov 2026**: `Idempotency-Key` header mandatory for all money-moving API calls (API-014).
- **3 Oct 2026**: nightly cleanup job safety check (DB-006).
- **20 Aug 2026**: all deployments and restarts through `kpctl`; namespace `payments` retired, everything runs in `kp-core`. Old `kubectl` runbooks are superseded.
- **15 Jul 2026**: manual status changes forbidden; "Force complete" removed (POL-002).
- **1 Jul 2026**: pending-sweeper runs every 5 minutes for transactions older than 10 minutes (was every 60 minutes, older than 30 minutes).
- **30 May 2026**: session idle timeout reduced from 30 to 15 minutes.
- **16 Mar 2026**: API rate limit raised from 100 to 300 requests per minute.
