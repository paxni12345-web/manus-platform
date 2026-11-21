# Runbook: Extension Cost Anomaly (Media Generation & Wide Research)

**Scope**: Unexpected spend spikes from `E4` image/audio/video generation or `E7` Wide Research fan-out (`N <= 50` subagents) while `E9` billing is deferred (`R-EXT-12`).

---

## 1. Guardrails & Default Limits (`packages/config/limits.py`)

Even with `E9` billing disabled, hard operational caps protect platform spend:
- **Per-task budget**: Default `$1.00 USD`, `80` steps, `1800s` (`80%` / `95%` warnings, `100%` hard stop).
- **Wide Research (`packages/agent_core/orchestration/budget_split.py`)**: Parent budget is partitioned across child tasks; max concurrency and total fan-out (`N`) are strictly bounded.
- **Media caps**: Per-task limits on generated images, audio minutes, and video seconds.

---

## 2. Quick Triage

1. **Identify Top Spending Tasks / Orgs**:
   Query `tasks` ordered by `spent_usd DESC` over the last 1–6 hours, grouped by `org_id`, `mode`, and `parent_task_id`.
2. **Check Wide Research Fan-Out**:
   Look for tasks spawning excessive child tasks or looping on retries (`budget_split.py` logs).
3. **Check Scheduled / Trigger Loops**:
   Inspect `job_runs` (`packages/scheduler/`) for misconfigured high-frequency schedules or webhook trigger storms (`POST /v1/hooks/{token}`).

---

## 3. Immediate Mitigation

1. **Throttle or Pause Offending Schedule/Trigger**:
   Disable the noisy schedule (`PATCH /v1/schedules/{id}` with `enabled: false`) or revoke the trigger token.
2. **Tighten OrgPolicy / Runtime Caps**:
   Lower `max_usd`, `max_concurrent_tasks`, or `wide_research_max_children` in `OrgPolicy` (`PUT /v1/orgs/{id}/policy`).
3. **Emergency Kill Switch**:
   If a specific tool (e.g. `video_gen` or `wide_research`) is driving runaway spend, disable it globally via `packages/platform/kill_switch.py` (`<= 5s` Redis pub/sub propagation).
