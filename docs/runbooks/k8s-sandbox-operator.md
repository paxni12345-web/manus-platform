# Runbook: Kubernetes Sandbox Operator

Use this runbook when `sandbox-operator` (`packages/sandbox/operator/`) stalls, leaves orphaned pods in `manus-sandboxes`, or fails to replenish the warm sandbox pool.

## 1. Symptoms & Alerts

- **Operator stuck / reconciliation lag**: `SandboxClaim` CRDs stay in `Pending` and tasks time out with `SANDBOX_UNAVAILABLE`.
- **Orphaned pods**: Pods `sbx-*` remain `Running` or `Succeeded` beyond `SANDBOX_HARD_TTL_SECONDS` (`14400s` / 4h).
- **Warm pool empty**: `PoolController` (`packages/sandbox/operator/pool_controller.py`) reports `current_ready < min_ready` and new tasks incur cold-start latency.

## 2. Quick Triage

```bash
# 1. Check operator pod health and recent logs
kubectl -n manus get pods -l app=sandbox-operator
kubectl -n manus logs -l app=sandbox-operator --tail=200

# 2. Inspect SandboxClaim CRDs and sandbox pods
kubectl -n manus-sandboxes get sandboxclaims
kubectl -n manus-sandboxes get pods -l manus.ai/sandbox-id

# 3. Check warm pool pods and ResourceQuota usage
kubectl -n manus-sandboxes get pods -l manus.ai/pool
kubectl -n manus-sandboxes describe resourcequota
```

## 3. Remediation

### A. Operator Stuck / Leader Election Hang
1. Check if the operator is blocked on Kubernetes API rate limits or deadlocked on a finalizer.
2. Restart the operator deployment:
   ```bash
   kubectl -n manus rollout restart deployment/sandbox-operator
   kubectl -n manus rollout status deployment/sandbox-operator
   ```

### B. Orphaned Sandbox Pods
1. The reaper (`packages/sandbox/operator/reaper.py`) deletes pods whose `ttlSeconds` or `expires_at` has elapsed.
2. If pods are stuck in `Terminating` due to a finalizer or unresponsive kubelet:
   ```bash
   kubectl -n manus-sandboxes delete pod <pod-name> --grace-period=30
   ```
3. Verify associated `NetworkPolicy` (`netpol-<id>`) and `SandboxClaim` (`claim-<id>`) are also cleaned up.

### C. Warm Pool Not Replenishing
1. Check `ResourceQuota` and node capacity (`kubectl describe nodes | grep -A5 Allocated`).
2. Verify `gvisor` `RuntimeClass` is healthy on worker nodes (`kubectl get runtimeclass gvisor`).
3. Confirm `PoolConfig` bounds (`min_ready`, `max_ready`) in `infra/helm/sandbox-operator/values.yaml` and check `OperatorMetrics` (`pool_ready`, `pool_desired`) for scaling pressure.
