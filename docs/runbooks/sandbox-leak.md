# Runbook: Sandbox Leak & Orphaned Containers / VMs

**Scope**: Sandboxes remaining alive past idle/hard TTLs (`900s` / `14400s`), orphan containers/VMs present in the provider (`docker`, `e2b`, `fly`) without an active DB task, or host disk/memory exhaustion from sandbox workspaces.

---

## 1. Symptoms & Alert Triggers

- Alerts from `infra/alerts/rules.yml` / `infra/grafana/dashboards/sandbox.json`:
  - `orphan` sandbox count > 0.
  - Active sandbox count significantly exceeds `(running tasks + SANDBOX_WARM_POOL_SIZE)`.
  - `SandboxCreateFailureSpike` (> 5% `sandbox_create_errors_total` ratio) or `SANDBOX_UNAVAILABLE` (`503`) errors appear.
  - Host disk usage > 85% or container memory pressure on Docker sandbox hosts.

---

## 2. Quick Triage (Read-Only)

### A. Inspect Admin API & Database Records

```bash
# Admin inspection endpoint
curl -fsS "${API_BASE_URL:-http://localhost:8000}/v1/admin/sandboxes" \
  -H "Authorization: Bearer $ADMIN_TOKEN" | jq .
```

Query PostgreSQL `sandboxes` joined with `tasks`:

```sql
-- Sandboxes not marked deleted whose TTL has expired or whose task is terminal
SELECT s.id, s.task_id, s.provider, s.external_id, s.status,
       s.created_at, s.last_activity_at, s.expires_at, t.status AS task_status
FROM sandboxes s
LEFT JOIN tasks t ON t.id = s.task_id
WHERE s.status <> 'deleted'
  AND (
    s.expires_at < NOW()
    OR t.status IN ('done', 'failed', 'cancelled')
  )
ORDER BY s.created_at ASC
LIMIT 100;
```

### B. Inspect Provider Runtime Directly

For **`SANDBOX_PROVIDER=docker`**:

```bash
docker ps -a --filter "ancestor=${SANDBOX_DOCKER_IMAGE:-manus-sandbox:latest}" \
  --format "table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.CreatedAt}}"
docker system df
```

For **`e2b`** / **`fly`**: inspect running instances via the respective provider CLI (`fly machines list -a "$FLY_APP_NAME"` or E2B dashboard/API).

### C. Dry-Run the Cleanup Script

`scripts/cleanup_sandboxes.py` defaults to **dry-run mode** and compares provider instances against the `sandboxes` table:

```bash
.venv/bin/python scripts/cleanup_sandboxes.py
```

---

## 3. Remediation

### Step 1: Check the Background Reaper

`packages/sandbox/reaper.py` (invoked periodically by `apps/worker/reaper_job.py`) enforces:
- **Idle TTL (`SANDBOX_IDLE_TTL_SECONDS=900`, 15 min)**: snapshots `/workspace` (`tar+zstd` -> S3) and transitions to `stopped`.
- **Hard TTL (`SANDBOX_HARD_TTL_SECONDS=14400`, 4 hours)**: deletes the sandbox permanently.

Check worker logs for reaper exceptions (e.g., S3 snapshot timeouts or provider API rate limits). Restart the worker if `reaper_job` stalled.

### Step 2: Reclaim Orphan Sandboxes Safely

1. Review the dry-run output of `scripts/cleanup_sandboxes.py` carefully so you do not remove healthy warm-pool sandboxes (`SANDBOX_WARM_POOL_SIZE=2` by default in `packages/sandbox/pool.py`).
2. Run cleanup against confirmed orphans (check `.venv/bin/python scripts/cleanup_sandboxes.py --help` for the confirm/execute flag that disables default dry-run mode, or remove stale Docker containers manually):
   ```bash
   .venv/bin/python scripts/cleanup_sandboxes.py --help
   ```
3. For manual Docker emergency cleanup of containers older than 4 hours:
   ```bash
   docker ps -q --filter "ancestor=${SANDBOX_DOCKER_IMAGE:-manus-sandbox:latest}" \
     | xargs -r docker inspect --format '{{.Id}} {{.Created}}'
   # Stop/remove only verified expired/orphan IDs:
   docker rm -f <CONTAINER_ID>
   ```

### Step 3: Reclaim Disk & Stale Networks (Docker)

If sandbox disk exhaustion occurred (`tests/security/test_resource_exhaustion.py` scenarios or large temp files):

```bash
docker container prune -f --filter "until=4h"
docker volume prune -f
```

Never delete the `manus_sandbox_net` bridge while active tasks are running.

---

## 4. Verification

1. Re-run `.venv/bin/python scripts/cleanup_sandboxes.py` -> `0` orphans reported.
2. Confirm `infra/grafana/dashboards/sandbox.json` shows `active_sandboxes <= active_tasks + SANDBOX_WARM_POOL_SIZE`.
3. Submit a smoke task (or run `tests/integration/test_sandbox_docker_roundtrip.py` in staging) to verify sandbox creation latency returns to normal (`< 3s` from warm pool).

---

## 5. Prevention & Follow-Up

- Audit `packages/sandbox/resource_limits.py` (`disk_mb=4096`, `pids_limit=128`, `memory_mb=1024`).
- Confirm `SANDBOX_IDLE_TTL_SECONDS` (`900`) and `SANDBOX_HARD_TTL_SECONDS` (`14400`) are not overridden to overly long values in `.env`.
- Verify `packages/sandbox/snapshot.py` excludes `node_modules/` and large caches so idle snapshots do not stall the reaper.
