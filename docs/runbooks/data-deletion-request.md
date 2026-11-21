# Runbook: PDPA / GDPR Data Deletion Request & Verification

**Scope**: Handling user data export (`POST /v1/privacy/export`) and erasure (`POST /v1/privacy/delete`) requests across PostgreSQL, `pgvector` embeddings, S3 artifacts, and encrypted browser profiles (`R-EXT-15`).

---

## 1.SLA & Legal Hold Check

- **Standard SLA**: Complete deletion within the configured retention window (default `<= 30 days`; immediate purge when triggered via verified self-service request).
- **Legal Hold**: Before purging, `packages/platform/retention/pdpa.py` checks `legal_holds`. Accounts under active legal hold are excluded from destructive purge and flagged in `privacy_requests`.

---

## 2. Execution & Automated Purge Flow

1. User submits `POST /v1/privacy/delete` (or operator triggers for verified request).
2. `packages/platform/retention/pdpa.py` and `retention_worker.py` execute ordered deletion:
   - **PostgreSQL**: `tasks`, `task_events`, `messages`, `memory_items`, `knowledge_documents`, `knowledge_chunks` (`pgvector` rows), `connector_accounts`, `connector_tokens`, `schedules`, `triggers`, `notifications`.
   - **Browser Profile Vault**: `browser_profiles` encrypted cookies/localStorage (`packages/sandbox/profile_vault.py`).
   - **Object Storage (S3 / MinIO)**: All objects under `tasks/<user_or_task_prefix>/`, uploaded files, and exported bundles after expiry.
   - **Caches**: Invalidate Redis session keys and cached `OrgPolicy` / user metadata.

---

## 3. Post-Deletion Verification Checklist

Run the verification query/audit for `<user_id>` (replace with target UUID):

```sql
SELECT
  (SELECT count(*) FROM tasks WHERE user_id = :uid) AS tasks_left,
  (SELECT count(*) FROM memory_items WHERE user_id = :uid) AS memory_left,
  (SELECT count(*) FROM knowledge_chunks WHERE user_id = :uid) AS vectors_left,
  (SELECT count(*) FROM connector_tokens WHERE user_id = :uid) AS tokens_left,
  (SELECT count(*) FROM browser_profiles WHERE user_id = :uid) AS profiles_left;
```

Expected: All counts `0`. Also verify S3 prefix listing returns zero remaining objects, and confirm `audit_log` records the anonymized deletion completion event (`privacy_request_id`, timestamp, actor) without retaining PII.
