# Runbook: Database Migration & Safe Rollback

**Scope**: Running and rolling back PostgreSQL schema migrations using Alembic (`packages/db/migrations/`) across Docker Compose, Lightning AI Studio, and Render.

---

## 1. Migration Architecture

- **Alembic Config**: `packages/db/migrations/alembic.ini`
- **Async Environment**: `packages/db/migrations/env.py` (reads `DATABASE_URL` from `packages/config/settings.py`, enables `compare_type=True`)
- **Models Registry**: `packages/db/models/__init__.py`
- **Core Revisions**: `0001_core_tables.py` through `0008_rls_policies.py`
- **Startup Integration**: `infra/scripts/migrate_and_start.sh` executes `alembic upgrade head` **only** when `RUN_MIGRATIONS=true` (`api` service sets `true`; `worker` sets `RUN_MIGRATIONS=false` so workers never race on DDL).

---

## 2. Pre-Migration Checklist

1. **Follow Expand-and-Contract for Zero-Downtime**:
   - **Never** rename/drop columns or tighten `NOT NULL` constraints in the same release as application code removal.
   - Release 1: add nullable column / new index (`CREATE INDEX CONCURRENTLY`), deploy app writing both/reading safely.
   - Release 2: backfill data in batches, enforce constraints, drop legacy column.
2. **Verify Current Revision & Branching**:
   ```bash
   .venv/bin/alembic -c packages/db/migrations/alembic.ini current
   .venv/bin/alembic -c packages/db/migrations/alembic.ini heads
   ```
   Ensure there is exactly **one** head revision.
3. **Preview Generated SQL**:
   ```bash
   .venv/bin/alembic -c packages/db/migrations/alembic.ini upgrade head --sql > /tmp/migration_preview.sql
   cat /tmp/migration_preview.sql
   ```
   Check for full-table locks (`ALTER TABLE` without `lock_timeout` on hot tables like `events`, `steps`, `tasks`, `usage_ledger`).
4. **Take a Backup Snapshot Before Production Changes**:
   ```bash
   pg_dump --format=custom --no-owner --dbname="$DATABASE_URL_SYNC" --file="backup_$(date -u +%Y%m%dT%H%M%SZ).dump"
   ```
   *(On Render Managed Postgres, verify an automated/manual checkpoint exists before deploying.)*

---

## 3. Execution Procedures

### Local & Docker Compose

```bash
# Preferred Makefile target
make migrate

# Or inside running compose stack
docker compose -f infra/docker-compose.yml exec api \
  alembic -c packages/db/migrations/alembic.ini upgrade head
```

### Lightning AI Studio

`infra/lightning/start.sh` runs migrations via `infra/scripts/migrate_and_start.sh` before booting API/Worker, or manually:

```bash
.venv/bin/alembic -c packages/db/migrations/alembic.ini upgrade head
```

### Render Cloud

`infra/render/render.yaml` starts the API service via `infra/scripts/migrate_and_start.sh` (`RUN_MIGRATIONS=true` on `api`, `RUN_MIGRATIONS=false` on `worker`), or runs a pre-deploy migration command before traffic cutover.

---

## 4. Post-Migration Verification

1. **Confirm Revision**:
   ```bash
   .venv/bin/alembic -c packages/db/migrations/alembic.ini current
   ```
2. **Check API Readiness**:
   ```bash
   curl -fsS "${API_BASE_URL:-http://localhost:8000}/readyz"
   ```
3. **Verify Critical Invariants**:
   - `events` keeps `UNIQUE(task_id, seq)` (`0002_events.py`).
   - `audit_log` append-only trigger remains active (`0006_api_keys_audit.py`).
   - RLS policies remain enabled and `manus_app` role still has `NOBYPASSRLS` (`0008_rls_policies.py`, `infra/postgres/init.sql`).

---

## 5. Safe Rollback Procedure

> [!WARNING]
> Only run `alembic downgrade` when the migration has a lossless `downgrade()` function and no irreversible data transformation or column drop has occurred.

### Option A: Reversible Schema Change (`downgrade -1`)

1. Scale down/pause `worker` and roll back `api` application image to the previous version first (so running code does not query dropped columns).
2. Run a single-step downgrade:
   ```bash
   .venv/bin/alembic -c packages/db/migrations/alembic.ini downgrade -1
   ```
3. Verify `alembic current` and `/readyz`, then resume `worker`.

### Option B: Destructive / Failed Data Migration (PITR / Backup Restore)

1. Stop `api` and `worker` writes immediately to prevent split data writes.
2. Restore the pre-migration `pg_dump` backup or Managed Postgres Point-in-Time Recovery (PITR) snapshot.
3. Re-deploy the previous application release and verify `alembic current` matches the restored schema.
