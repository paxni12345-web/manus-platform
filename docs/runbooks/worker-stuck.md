# Runbook: Stuck Worker / Hung Tasks

**Scope**: Tasks remaining in `queued` or `running` without progress, Redis Streams pending entries (`PEL`), stale distributed locks (`task_lock`), or Dead-Letter Queue (`DLQ`) build-up.

---

## 1. Symptoms & Alert Triggers

- Alerts from `infra/alerts/rules.yml` / `infra/grafana/dashboards/agent_overview.json`:
  - `TaskQueueLagHigh` (`redis_stream_pending_tasks > 50` or `redis_stream_lag_seconds > 120`) or `HighTaskErrorRate` (> 10%).
  - Tasks remain in `status = 'running'` with `last_heartbeat_at` older than **45 seconds** (heartbeat writes every `10s` via `apps/worker/heartbeat.py`).
  - Increasing entries in the Redis Dead-Letter Queue (`apps/worker/queue/dead_letter.py`).
  - Users report SSE streams stalled at the same `seq` without `task_done` or `task_failed`.

---

## 2. Quick Triage (Read-Only)

### A. Check API, Worker, and Queue Health

```bash
# 1. API & dependency readiness (db, redis, s3, search)
curl -fsS "${API_BASE_URL:-http://localhost:8000}/readyz"

# 2. Check worker container/process logs (Docker Compose or Lightning supervisor)
docker compose -f infra/docker-compose.yml ps worker
docker compose -f infra/docker-compose.yml logs --tail=100 worker
```

### B. Inspect Stale Tasks in PostgreSQL

Connect to PostgreSQL (via `manus_readonly` or admin session):

```sql
-- Running tasks with stale heartbeats (> 45s)
SELECT id, user_id, mode, status, sandbox_id, created_at, last_heartbeat_at
FROM tasks
WHERE status = 'running'
  AND (last_heartbeat_at IS NULL OR last_heartbeat_at < NOW() - INTERVAL '45 seconds')
ORDER BY last_heartbeat_at NULLS FIRST
LIMIT 50;

-- Old queued tasks waiting for a worker slot
SELECT id, mode, status, created_at
FROM tasks
WHERE status = 'queued'
  AND created_at < NOW() - INTERVAL '2 minutes'
ORDER BY created_at ASC
LIMIT 50;
```

### C. Inspect Redis Streams, Consumer Group PEL, Locks, and DLQ

```bash
# Inspect stream groups & pending entries (PEL)
redis-cli -u "$REDIS_URL" XINFO GROUPS task.stream
redis-cli -u "$REDIS_URL" XPENDING task.stream workers - + 20

# Inspect active distributed task locks & remaining TTL
redis-cli -u "$REDIS_URL" --scan --pattern "task_lock:*" | head -n 30

# Inspect Dead-Letter Queue length & latest failure payloads
redis-cli -u "$REDIS_URL" XLEN task.dlq
redis-cli -u "$REDIS_URL" XREVRANGE task.dlq + - COUNT 5
```

*(Confirm exact stream/lock prefixes in `apps/worker/queue/redis_streams.py`, `dead_letter.py`, and `apps/worker/task_lock.py` if customized.)*

---

## 3. Root Causes & Remediation

### Case 1: Worker Crashed (`SIGKILL` / OOM) Leaving Orphaned PEL + Stale Heartbeat

1. Verify `apps/worker/recovery.py` is running—normally it scans `task_repo.find_stale_running(older_than=45s)` and `XAUTOCLAIM` reclaims idle PEL messages.
2. If all workers crashed or OOM-killed:
   - Check container exit code (`OOMKilled` -> lower worker concurrency or increase worker RAM).
   - Restart the worker gracefully:
     ```bash
     docker compose -f infra/docker-compose.yml up -d --no-deps worker
     ```
   - On startup, `XAUTOCLAIM` + `recovery.py` loads the latest row in `checkpoints` (`packages/agent_core/checkpointer.py`) and skips completed steps using `idempotency_key` (`packages/agent_core/idempotency.py`, `steps` table) without re-executing side effects.

### Case 2: Task Hung on Long Sandbox Command or Deadlock

1. Inspect the task's latest events and steps (check `scripts/replay_task.py --help` for CLI options):
   ```bash
   .venv/bin/python scripts/replay_task.py --help
   ```
   Or query `steps` for the latest `status = 'running'` step.
2. Verify sandbox health (`GET /v1/admin/sandboxes` or `docker ps` if local Docker). Note that normal tool timeouts (`shell_exec` `120s`, `deploy_site` `180s`, `spawn_subagent` `600s`) and Cost Guard `max_seconds` (`1800s` default) will abort stuck commands automatically.
3. If the task must be terminated immediately:
   ```bash
   curl -X POST "${API_BASE_URL:-http://localhost:8000}/v1/admin/tasks/<TASK_ID>/kill" \
     -H "Authorization: Bearer $ADMIN_TOKEN"
   ```
   This transitions the task, triggers cooperative cancellation, and tears down its sandbox.

### Case 3: Split-Brain or Stuck Redis `task_lock`

- `apps/worker/task_lock.py` uses Redis locks with fencing tokens + atomic `UPDATE ... WHERE status = from_status` in `task_repo.py`.
- Only delete a `task_lock:<task_id>` key manually **after** confirming no live worker holds it (check worker logs and `last_heartbeat_at` > 60s old).

### Case 4: Poison Messages in DLQ (`task.dlq`)

1. Read the error metadata in `XREVRANGE task.dlq + - COUNT 10`.
2. Common causes: malformed `QueueEnvelope`, missing migration, or non-retryable validation failure.
3. Fix the underlying deployment/data bug before replaying any DLQ envelope, or mark unrecoverable tasks `failed` cleanly and notify affected users.

### Case 5: Tasks Waiting on User > 24h (`waiting_user`)

- `apps/worker/reaper_job.py` automatically expires stale approvals and `ask_user` prompts older than 24 hours. If `waiting_user` tasks accumulate, confirm `reaper_job` is healthy in worker logs.

---

## 4. Verification

1. Confirm `XPENDING` count drains back near `0` and queue lag normalizes in `infra/grafana/dashboards/agent_overview.json`.
2. Verify `events` for recovered tasks have contiguous `seq` (`1..N`) with no duplicates or gaps (`UNIQUE(task_id, seq)`).
3. Verify resumed tasks complete cleanly (`status = 'done'`) and deliverables are accessible via `GET /v1/tasks/{id}/files`.

---

## 5. Escalation

If `worker` repeatedly crashes on a specific task or Redis Streams fails to acknowledge messages, export the forensic bundle (check `scripts/export_events.py --help` for arguments):

```bash
.venv/bin/python scripts/export_events.py --help
```

Follow [Incident Response](incident-response.md) to escalate to `SEV-2` (or `SEV-1` if all workers are down).
