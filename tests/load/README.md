# Chaos & Load Testing Runbook

Targeted verification guide for chaos resilience tests (`tests/chaos/`) and Locust load simulations (`tests/load/locustfile.py`).

## 1. Chaos Resilience Suite (`pytest -m chaos`)

Runs completely offline using SQLite (`aiosqlite`), `FakeRedis`, `FakeProvider`, and mocked LLM transport failures:

```bash
.venv/bin/pytest --import-mode=importlib -m chaos tests/chaos -v
```

Covered failure modes:
- `test_kill_worker.py`: Abrupt mid-task worker death -> Redis lease TTL expiry + DB heartbeat timeout -> `StaleTaskRecovery` enqueues `task.resume` at latest checkpoint + `XAUTOCLAIM` pending stream recovery.
- `test_kill_sandbox.py`: Abrupt container termination -> `SandboxProviderError` -> lease cleanup, new sandbox provision, workspace snapshot restoration, and fault-isolated `SandboxReaper` sweeps.
- `test_redis_down.py`: Simulated Redis socket outages -> rate limiter error/fallback behavior & recovery, plus gapless SSE `Last-Event-ID` DB backfill recovery.
- `test_llm_outage.py`: Primary 503/timeout outage -> retry + `CircuitBreaker` open/half-open/closed lifecycle + `FallbackChain` failover, graceful total outage handling, and 4xx non-trip isolation.

## 2. Locust Load Profiles (`tests/load/locustfile.py`)

Set target API URL and bearer token:

```bash
export MANUS_API_TOKEN="<valid-jwt-or-api-key>"
```

### Local Smoke Profile (20 users, 1 minute)

```bash
.venv/bin/locust -f tests/load/locustfile.py \
  --host http://127.0.0.1:8000 \
  --headless -u 20 -r 5 -t 1m
```

### Staging Target Profile (200 concurrent users, 5 minutes)

```bash
.venv/bin/locust -f tests/load/locustfile.py \
  --host https://staging-api.example.com \
  --headless -u 200 -r 20 -t 5m \
  --csv /tmp/manus_load_200u
```

## 3. Pass Criteria (SLO Budgets)

| Endpoint / Operation | Target p95 Latency | Max Error Rate | Notes |
| --- | --- | --- | --- |
| `GET /healthz` | <= 50 ms | 0.0% | Unauthenticated liveness check |
| `POST /v1/tasks` | <= 300 ms | < 0.5% | Enqueues Redis Stream job only |
| `GET /v1/tasks/{id}` | <= 150 ms | < 0.5% | Keyset/indexed Postgres lookup |
| `GET /v1/tasks/{id}/events` | <= 250 ms TTFT | < 1.0% | First SSE frame / backfill |
| `GET /v1/tasks/{id}/files` | <= 200 ms | < 0.5% | Metadata list query |
