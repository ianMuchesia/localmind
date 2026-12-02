---
id: API-008
title: List transactions
type: api
version: 2
updated: 2026-06-02
status: current
---

# List transactions

## Endpoint

`GET /v2/transactions?limit=20&cursor=...`

## Paging

Results are newest first. The response contains `next_cursor`; pass it as `cursor` to get the next page. `limit` is at most 100.

## Performance

Uses the index `(user_id, created_at DESC)`. If this endpoint becomes slow, check that the index exists (see DB-008 and INC-013).
