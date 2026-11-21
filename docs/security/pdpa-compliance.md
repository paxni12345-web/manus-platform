# Security & Privacy: PDPA / GDPR Compliance Guarantees

**Scope**: `E10` Privacy controls (`apps/api/routers/privacy.py`, `packages/platform/retention/pdpa.py`, `packages/memory/`) (`R-EXT-06`, `R-EXT-15`).

---

## 1. Data Subject Rights Supported

| Right | Endpoint / Mechanism | Implementation |
|---|---|---|
| **Right of Access / Portability** | `POST /v1/privacy/export`, `GET /v1/memory/export` | Generates a signed, time-limited archive containing tasks, messages, memory items, knowledge metadata, and connector account metadata (excluding encrypted secrets). |
| **Right to Erasure** | `POST /v1/privacy/delete`, `DELETE /v1/memory` | Purges user records across PostgreSQL, `pgvector` (`knowledge_chunks`), S3/MinIO objects, `browser_profiles`, and Redis caches (`docs/runbooks/data-deletion-request.md`). |
| **Data Minimization in Memory** | `packages/memory/user_memory/policy.py` | Blocks storage of prohibited sensitive categories (credit cards, SSN/national IDs, passwords, API keys, unprompted AI inferences) at code level (`MEMORY_POLICY_FORBIDDEN`). |
| **Tenant & Org Isolation** | `0020_rls_ext.py`, `apps/api/middleware/org_context.py` | PostgreSQL Row-Level Security + repository `owner_id`/`org_id` checks prevent cross-user and cross-org access (`R-EXT-07`). |

---

## 2. Legal Hold & Audit Trail

- Active legal holds in `legal_holds` pause automated erasure for the held user/org until lifted.
- `audit_log` records anonymized compliance events (`privacy_request_id`, action, timestamp, outcome) without retaining deleted PII.

---

## 3. Verification

- `tests/integration/test_pdpa_delete_export.py`: Verifies complete export and zero remaining rows/objects/vectors after deletion.
- `tests/security/test_cross_org_idor.py` and `tests/integration/test_memory_isolation.py`: Verifies strict tenant isolation.
