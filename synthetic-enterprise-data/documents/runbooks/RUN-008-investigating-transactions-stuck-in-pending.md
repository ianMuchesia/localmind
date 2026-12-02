---
id: RUN-008
title: Investigating transactions stuck in PENDING
type: runbook
version: 3
updated: 2026-10-12
status: current
---

# Investigating transactions stuck in PENDING

## When to use this

- The PendingTooLong alert fires (more than 200 transactions PENDING for over 15 minutes).
- Support reports several users whose top-up or withdrawal is stuck.

Remember: send-money and merchant payments are never PENDING. Only top-ups and withdrawals wait for PartnerNet.

## Step 1: how big is it?

On the read replica:

```sql
SELECT type, count(*) FROM transactions
WHERE status = 'PENDING' AND created_at < now() - interval '10 minutes'
GROUP BY type;
```

## Step 2: find where the chain is broken

Walk the callback path from the outside in:

1. **Is PartnerNet up?** Check their status API (RUN-020). If PartnerNet is down, there is nothing to fix on our side; post a banner and wait.
2. **Are callbacks arriving?** Look at the ingress logs for `POST /partnernet`. No requests at all can mean a DNS problem (INC-006), an expired certificate (INC-018), or PartnerNet not sending.
3. **Are callbacks rejected?** Check the error codes on the dashboard: KP-4012 (signature, RUN-006), KP-4013 (unknown transaction), HTTP 502 at the ingress (INC-004).
4. **Are callbacks stuck after the receiver?** If rows appear in the `callbacks` table but `processed_at` is empty, look at the queue and callback-worker (RUN-003, RUN-016).

## Step 3: fix the cause, then clean up

After the cause is fixed, run the pending-sweeper by hand (RUN-009) to settle transactions whose callbacks were lost.

## Do not

- Do not change transaction status by hand in the database (POL-002).
- Do not tell customers their money is lost. PENDING transactions are always settled: by callback, by sweeper, or after 24 hours as FAILED/REVERSED.
