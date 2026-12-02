---
id: ARCH-004
title: Callbacks - callback-receiver, queue and callback-worker
type: architecture
version: 3
updated: 2026-09-21
status: current
---

# Callbacks: callback-receiver, queue and callback-worker

## What a callback is

A callback is an HTTP request that PartnerNet sends **to us** when a top-up or withdrawal is finished. It says "transaction X succeeded" or "transaction X failed". We do not ask for it; PartnerNet calls our URL `https://callbacks.kibokopay.example/partnernet`.

## The path of a callback

1. **Ingress**: the request enters the cluster through the ingress proxy.
2. **callback-receiver** checks the request:
   - The signature header `X-PN-Signature` must match an HMAC of the body made with our shared secret. If not, it answers HTTP 401 with **KP-4012** (callback signature invalid).
   - The transaction ID must exist in our database. If not, it answers **KP-4013** (unknown transaction).
   - If we already processed this exact callback, it answers HTTP 200 with **KP-4021** (duplicate callback). This is normal: PartnerNet sometimes sends the same callback twice.
3. If the checks pass, callback-receiver puts the callback on the RabbitMQ queue `callbacks.incoming` and immediately answers HTTP 200.
4. **callback-worker** reads from `callbacks.incoming`, updates the transaction status and the wallet, and puts a message on the `notifications` queue.

## Why there is a queue in the middle

callback-receiver must answer PartnerNet quickly (within 5 seconds), otherwise PartnerNet treats it as failed and retries. Writing to the database can be slow at busy times. The queue lets us answer fast and do the slow work afterwards.

## Retries from PartnerNet

If PartnerNet does not get HTTP 200, it retries **3 times**: after 30 seconds, 2 minutes and 10 minutes. After the third failure it stops. From then on, only the pending-sweeper can fix the transaction.

## Things to watch

- Queue length of `callbacks.incoming` (normally under 50 messages).
- Rate of KP-4012 errors (normally zero; a spike usually means the shared secret changed).
