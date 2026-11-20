# Runbook: Cost Spike / Runaway Spend

**Scope**: Abnormal hourly/daily USD LLM spend, prompt cache hit-rate drops, runaway loops/subagents, or tenant quota bypasses.

---

## 1. Platform Cost Guard Baseline

Every task enforces Cost Guard limits (`packages/config/limits.py`, `packages/contracts/task.py:TaskBudget`, ADR-009):
- **Default task budget**: **`$1.00 USD` / `80 steps` / `1800s (30 minutes)`**
- **Warning thresholds**: `BudgetWarning` event emitted at **`80%`** and **`95%`**
- **Hard stop**: Execution terminates cleanly at **`100%`** (`packages/agent_core/budget.py`, `packages/observability/cost_tracker.py`)
- **Subagent limits**: `MAX_SUBAGENT_DEPTH = 2`, `MAX_SUBAGENT_PARALLEL = 4` (costs roll up into parent task)
- **Loop guard**: `packages/agent_core/loop_detector.py` halts repeated identical or alternating `A-B-A-B` tool calls (`>= 3`)

---

## 2. Quick Triage (Find the Source)

### A. Check Grafana & Alerts

Inspect `infra/grafana/dashboards/cost.json` and `infra/alerts/rules.yml` (`AbnormalLLMCostSpike` — `llm_cost_usd_total` exceeding `$25/h` or `3x` the 24h hourly baseline):
- Cost per task / user / model
- `cache_read_tokens` vs `tokens_in` ratio (cache hit drop multiplies input cost up to 10x on Anthropic)

### B. Query `usage_ledger` and `tasks` in PostgreSQL

```sql
-- 1. Top 20 highest-spend tasks in the last 24 hours
SELECT t.id, t.user_id, t.mode, t.status, t.spent_usd, t.budget_usd,
       t.created_at, t.finished_at
FROM tasks t
WHERE t.created_at >= NOW() - INTERVAL '24 hours'
ORDER BY t.spent_usd DESC
LIMIT 20;

-- 2. Spend breakdown by user and model in the last 24 hours
SELECT u.email, ul.model,
       COUNT(*) AS entries,
       SUM(ul.amount_usd) AS total_usd,
       SUM(ul.tokens_in) AS total_in,
       SUM(ul.cache_read_tokens) AS total_cache_read,
       SUM(ul.tokens_out) AS total_out
FROM usage_ledger ul
JOIN users u ON u.id = ul.user_id
WHERE ul.created_at >= NOW() - INTERVAL '24 hours'
GROUP BY u.email, ul.model
ORDER BY total_usd DESC
LIMIT 30;
```

### C. Check Environment Safety Flags

Verify production/staging is **not** running with `APP_ENV=development` or `DEV_SINGLE_USER_BYPASS=true` (which bypasses multi-user isolation in local dev; `packages/config/settings.py` blocks `DEV_SINGLE_USER_BYPASS=true` whenever `APP_ENV` is `production` or `staging`).

---

## 3. Immediate Containment

### 1. Kill Active Runaway Tasks

```bash
curl -X POST "${API_BASE_URL:-http://localhost:8000}/v1/admin/tasks/<TASK_ID>/kill" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

### 2. Throttle or Suspend Abusive Tenants / API Keys

- Inspect active tasks via `GET /v1/admin/tasks`.
- Revoke compromised or abusive API keys (`api_keys.revoked_at = NOW()` or via user/admin controls) and verify `plans` limits (`monthly_usd_quota`, `max_concurrent_tasks`, `max_task_usd`) are enforced by `QuotaService` (`apps/api/services/quota_service.py`).

---

## 4. Common Root Causes & Fixes

| Root Cause | Diagnostic Signal | Remediation |
|---|---|---|
| **Prompt cache invalidated** | `cache_read_tokens` drops near 0 while `tokens_in` surges | Check recent edits to `packages/agent_core/prompts/*.md` or `packages/context/prompt_layout.py`—remove dynamic timestamps/IDs from cacheable prefix before breakpoint (`ADR-004`). |
| **Compaction threshold too high / broken** | Long tasks send full uncompacted windows every step | Verify `CONTEXT_COMPACTION_THRESHOLD = 0.70` and `packages/context/compactor.py` / `summarizer.py` are wired into `AgentRuntime`. |
| **Expensive model on executor/summarizer** | `usage_ledger` shows `claude-opus-4-6` on routine steps | Check `LLM_DEFAULT_EXECUTOR_MODEL` (`claude-sonnet-4-6`) and `LLM_DEFAULT_SUMMARIZER_MODEL` (`claude-haiku-4-5`) in `packages/config/settings.py` & `model_catalog.yaml`. |
| **Subagent fan-out / deep tasks** | Many `deep` tasks spawning 4 parallel subagents | Temporarily cap `MAX_SUBAGENT_PARALLEL` / `FEATURE_SUBAGENTS_ENABLED=false` or tighten plan concurrency in `plans` table. |
| **High custom `budget` allowed** | `tasks.budget_usd >> 1.00` | Enforce per-plan `plans.max_task_usd` cap in `TaskService` (`$1.00 / 80 steps / 1800s` default). |

---

## 5. Adjusting Cost Guard Temporarily

To tighten default limits cluster-wide during an incident without redeploying code, update environment config and restart `api` + `worker`:

```dotenv
DEFAULT_TASK_BUDGET_USD=0.50
DEFAULT_TASK_MAX_STEPS=50
DEFAULT_TASK_MAX_SECONDS=900
```

---

## 6. Verification

1. Confirm hourly spend rate in `infra/grafana/dashboards/cost.json` returns to baseline.
2. Run `.venv/bin/python -m evals.runner --mode mock` (evaluating `T18_budget_cap.yaml` and the full suite; check `--help` for single-task filter flags) to confirm Cost Guard stops cleanly within budget.
3. Verify `usage_ledger` sums match `tasks.spent_usd` for recent tasks (`Decimal` exact precision).
