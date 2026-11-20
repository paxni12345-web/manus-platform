# Runbook: Incident Response & Postmortem Template

**Scope**: End-to-end incident management framework covering severity classification, roles, response timelines, containment, and blameless postmortems.

---

## 1. Severity Matrix

| Severity | Definition & Examples | Initial Response SLA | Update Cadence |
|---|---|---|---|
| **SEV-1 (Critical)** | Total platform outage; **active security breach** (cross-tenant IDOR, sandbox escape, `SEARXNG_URL`/API key leak, `DEV_SINGLE_USER_BYPASS=true` in prod); uncontained data loss or runaway spend | **Immediate (< 15 min)** | Every 30 min |
| **SEV-2 (High)** | Major degraded functionality (e.g., all workers stuck, primary LLM down without clean fallback, sandbox warm-pool/creation failures > 10%, DB migration issue blocking new tasks) | **< 30 min** | Every 60 min |
| **SEV-3 (Medium)** | Single non-critical tool degraded (e.g., SearXNG down but fallback search active, non-blocking UI bug, single stuck task) | **< 4 business hours** | Daily / on change |
| **SEV-4 (Low)** | Minor UX issue, cosmetic localization typo (`th`/`en`), or alert threshold tuning | **Next sprint** | Ticket update |

---

## 2. Incident Roles

For `SEV-1` and `SEV-2`, assign these roles explicitly in the incident channel:
- **Incident Commander (IC)**: Owns triage cadence, coordinates responders, decides rollbacks/kill switches, avoids hands-on keyboard debugging when coordinating multiple responders.
- **Ops / Engineering Lead**: Executes diagnostics and fixes using sibling runbooks (`worker-stuck.md`, `sandbox-leak.md`, `llm-outage.md`, `cost-spike.md`, `db-migration.md`).
- **Security Lead** *(required for security incidents)*: Contains credential/tenant exposure, rotates keys (`scripts/rotate_keys.py`), preserves `audit_log` and event forensics (`scripts/export_events.py`).
- **Communications Lead**: Posts internal/external status updates (`th` default / `en`) and tracks affected users/tasks.

---

## 3. Incident Lifecycle & Timeline

### Phase 1: Detect & Triage (0–15 min)

1. Acknowledge the alert from `infra/alerts/rules.yml`, Sentry, or user report.
2. Declare severity (`SEV-1`..`SEV-4`) and assign **IC**.
3. Check baseline health:
   - `GET /healthz` and `GET /readyz`
   - Grafana dashboards (`agent_overview.json`, `cost.json`, `sandbox.json`)
   - Recent deployments (`.github/workflows/deploy.yml`, `alembic current`)

### Phase 2: Contain & Mitigate (15–60 min)

Choose containment first, root-cause polish second:
- **Stuck tasks / workers**: [Runbook: Worker Stuck](worker-stuck.md)
- **Orphaned containers / disk full**: [Runbook: Sandbox Leak](sandbox-leak.md)
- **Upstream LLM / SearXNG outage**: [Runbook: LLM Outage](llm-outage.md)
- **Spend spike / infinite loops**: [Runbook: Cost Spike](cost-spike.md) + `POST /v1/admin/tasks/{id}/kill`
- **Bad schema deploy**: [Runbook: DB Migration](db-migration.md)
- **Suspected credential/JWT compromise**:
  1. Rotate JWT signing keys via `.venv/bin/python scripts/rotate_keys.py` (issues new `kid` with grace window, or immediate revocation for breach).
  2. Rotate leaked LLM, S3, DB, or `SEARXNG_SECRET_KEY` secrets and restart services.
  3. Preserve immutable `audit_log` rows and export affected task bundles via `.venv/bin/python scripts/export_events.py` (see `--help`).

### Phase 3: Verify & Resolve

- Confirm error rates, queue lag, active sandboxes, and spend rate have stabilized for at least **15–30 minutes**.
- Run smoke checks (`/healthz`, `/readyz`, create + stream a test task).
- Post final all-clear communication in `th` and `en`.

### Phase 4: Blameless Postmortem (Within 24–48 Hours for SEV-1/SEV-2)

Document findings without blame, focusing on systemic defenses (tests, alerts, guards, runbook gaps).

---

## 4. Postmortem Template

```markdown
# Postmortem: [INC-YYYYMMDD-NNN] <Short Incident Title>

- **Severity**: SEV-1 / SEV-2
- **Date & Duration**: YYYY-MM-DD HH:MM UTC – HH:MM UTC (Total: Xh Ym)
- **Incident Commander**: <Name>
- **Responders**: <Names>
- **Status**: Draft | Reviewed | Closed

## 1. Executive Summary
<2–3 sentences describing what happened, user impact, and how it was resolved.>

## 2. Impact
- **Users / Tenants Affected**: <count or %>
- **Tasks Failed / Delayed**: <count>
- **Financial / Cost Guard Impact**: <$USD if applicable>
- **Security / Data Exposure**: None | <details>

## 3. Timeline (UTC)
- `HH:MM` — Trigger event / deployment / upstream fault
- `HH:MM` — Alert fired (`<alert name>`)
- `HH:MM` — IC assigned; containment started
- `HH:MM` — Mitigation applied (`<action>`)
- `HH:MM` — Service fully recovered

## 4. Root Cause Analysis (5 Whys)
1. Why did the symptom occur?
2. ...

## 5. What Went Well / What Could Be Improved
- **Went well**: <e.g., Cost Guard stopped runaway tasks at $1.00; fallback chain kept search working>
- **Could be improved**: <e.g., alert threshold lagged by 10m>

## 6. Action Items
| ID | Action | Type (Prevent / Detect / Mitigate) | Owner | Due Date | Tracking Link |
|---|---|---|---|---|---|
| AI-1 | Add regression test / eval task | Prevent | @owner | YYYY-MM-DD | #issue |
```
