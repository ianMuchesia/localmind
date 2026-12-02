---
id: RUN-004
title: Restarting callback-worker (old method)
type: runbook
version: 1
updated: 2025-02-11
status: superseded
---

# Restarting callback-worker (old method)

## When to use this

When callbacks are not being processed.

## Steps

1. Connect to the cluster: `kubectl config use-context prod-ke-1`.
2. List the pods: `kubectl get pods -n payments | grep callback-worker`.
3. Delete each pod: `kubectl delete pod <pod-name> -n payments`.
4. Kubernetes creates new pods automatically. Wait until they are `Running`.

## Notes

Delete the pods one by one, waiting for each new pod, so that callbacks are still processed.
