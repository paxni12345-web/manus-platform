# 05 · Zero-Downtime Database Migration Plan (`0009`–`0020`, Slot `0014` Reserved)

> **Stage 1 Planning Deliverable** · กฎเหล็กข้อ 14: ต่อเลข migration จากฐาน (`0001`–`0008`), ห้ามแก้ migration เดิมที่รันแล้ว, ทุก migration ต้อง `upgrade` และ `downgrade` ได้จริง

## 1. ภาพรวมกลยุทธ์ Zero-Downtime (Expand & Contract)
1. **Additive-First & Nullable Safe**: การเพิ่มตารางใหม่ (`0009`–`0013`, `0015`–`0018`) และคอลัมน์ใหม่บน `tasks`/`users` (`0019`) ใช้ `NULL` เป็นค่าเริ่มต้น ไม่ล็อกตารางด้วยการเขียน default เต็มตารางใน transaction เดียว และสร้าง index ขนาดใหญ่ด้วย `postgresql_concurrently=True` (นอก transaction เมื่อ deploy production)
2. **Code-First Backward Compatibility**: แอปเวอร์ชันก่อนเปิด flag (`False`) ยังอ่าน/เขียนตารางฐานเดิม (`tasks`, `users`) ได้ตามปกติโดยไม่อ้างคอลัมน์ใหม่ จนกว่า migration `0009`–`0020` จะรันเสร็จทุก replica
3. **Reserved Slot `0014_billing.py` (Deferred to `E9`)**:
   - เพื่อคงหมายเลขไฟล์ตาม MANIFEST (`0009`..`0020`) สำหรับอนาคตเมื่อเพิ่ม `E9` Billing: รอบนี้จะสร้าง migration **`0009`–`0013`** แล้วข้ามจาก revision `0013` ต่อตรงไป **`0015`** (`down_revision = "0013"`) จนถึง **`0020`**, โดย **สงวนไฟล์เลข `0014_billing.py` ไว้ว่าง** (ไม่อยู่บน disk ในรอบนี้)
   - เมื่อเปิดทำ `E9` ในอนาคต จะเพิ่ม `0014_billing.py` เป็น migration ใหม่ต่อท้าย `0020` (ปรับเพียง header `down_revision = "0020"`, หรือ merge branch ใน Alembic) โดยไม่แก้ไข revision history ของ DB ที่รัน `0015`–`0020` ไปแล้ว

## 2. ลำดับ Revisions (`0009` → `0013` → `0015` → `0020`)

| Rev | File | Selected Tables / Changes | Down Rev | Downgrade Guarantee | Batch |
|---|---|---|---|---|---|
| `0009` | `0009_connectors_mcp.py` | `connector_accounts`, `connector_tokens` (FK CASCADE, envelope fields `ciphertext`, `key_id`, `nonce`), `mcp_servers` | `0008` (Base) | Drop indexes & 3 tables | `B51` |
| `0010` | `0010_skills.py` | `skills` + `UNIQUE(owner_type, owner_id, name, version)` | `0009` | Drop unique constraint & `skills` | `B51` |
| `0011` | `0011_memory_pgvector.py` | `CREATE EXTENSION IF NOT EXISTS vector`; `memory_items`, `documents`, `memory_chunks` (`vector(N)`, `tsv TSVECTOR`) + **HNSW** & **GIN(`tsv`)** indexes | `0010` | Drop indexes, 3 tables (keep `vector` ext safely if shared) | `B51` |
| `0012` | `0012_scheduler.py` | `schedules` + partial index `INDEX(next_run_at) WHERE enabled`, `job_runs` + `UNIQUE(schedule_id, fired_at)`, `triggers` | `0011` | Drop indexes & 3 tables | `B51` |
| `0013` | `0013_orgs_rbac.py` | `organizations`, `members` (`PK(org_id,user_id)`), `invitations`, `org_policies` (`version` int) *(excludes `sso_connections`, `scim_tokens` -> deferred to E8-ent)* | `0012` | Drop 4 tables in FK reverse order | `B51` |
| *`0014`* | *Reserved for `E9`* | *Deferred (`credit_ledger`, `invoices`, `stripe_events` + balance view)* — *NOT created now* | - | Future append after `0020` | *Skip* |
| `0015` | `0015_notifications_webhooks.py` | `notifications` (`dedupe_key`), `notification_prefs`, `webhook_endpoints`, `webhook_deliveries` | **`0013`** | Drop 4 tables & indexes | `B52` |
| `0016` | `0016_templates_feedback_share.py` | `task_templates`, `feedback`, `share_links` (`token_hash` index + matches base `routers/share.py`) | `0015` | Drop 3 tables | `B52` |
| `0017` | `0017_browser_profiles_takeover.py` | `browser_profiles`, `takeover_sessions` | `0016` | Drop 2 tables | `B52` |
| `0018` | `0018_flags_retention.py` | `feature_flags`, `retention_jobs` | `0017` | Drop 2 tables | `B52` |
| `0019` | `0019_task_columns.py` | Additive nullable columns on `tasks` (`org_id`, `template_id`, `schedule_id`, `trigger_id`, `parent_task_id` + indexes) & `users` (`default_org_id`, `consent_analytics`, `consent_trajectory`) | `0018` | Drop new indexes & columns cleanly without losing existing `tasks`/`users` rows | `B52` |
| `0020` | `0020_rls_ext.py` | Enable `ROW LEVEL SECURITY` + owner/org isolation policies (`app.current_user_id` / `app.current_org_id`) on all 21 new extension tables | `0019` | Drop policies & disable RLS on ext tables | `B52` |

## 3. Initial Idempotent Seeds (`B52`)
1. **`packages/db/seeds/templates_seed.py`**: Upsert 12 built-in YAML task templates (`research_report` .. `meeting_notes`) keyed by slug ID — รันซ้ำได้โดยไม่เกิด duplicate หรือทับ template ที่ผู้ใช้แก้ไข
2. **`packages/db/seeds/flags_seed.py`**: Upsert initial feature-flag keys (`ext_connectors`, `ext_mcp`, `ext_memory`, `ext_knowledge`, `ext_scheduler`, `ext_triggers`, `ext_skills`, `ext_docgen`, `ext_media`, `ext_wide_research`, `ext_templates`, `ext_takeover`, `ext_notifications`, `ext_pdpa`, `ext_orgs`) ทั้งหมดเริ่มต้นที่ `enabled=False` หากยังไม่เคยตั้งค่า

## 4. Verification & Zero-Downtime Embedding Reindex Procedure
- **Migration Tests (`B51`–`B52`)**:
  - `test_0009_connectors_mcp.py`: upgrade → downgrade → re-upgrade บน test PostgreSQL DB
  - `test_0011_memory_pgvector.py`: ตรวจสอบว่า `vector` extension, HNSW และ GIN index ทำงานจริงและ insert/query vector ผ่าน
  - `test_0019_task_columns.py`: insert ข้อมูล `tasks`/`users` แบบฐาน Phase 1 ก่อนรัน `0019` แล้วตรวจว่าแถวเดิมทั้งหมดครบสมบูรณ์หลัง `upgrade` และหลัง `downgrade`
  - `test_0020_rls_ext.py`: สร้างข้อมูลจาก Org A แล้วตั้ง session context เป็น Org B/User อื่น — ทุก SELECT/UPDATE/DELETE ข้ามองค์กรต้องได้ `0 rows` / rejected
- **Embedding Reindex (`docs/runbooks/memory-reindex.md`, `B130`)**: หากเปลี่ยน embedding model หรือ dimension ภายหลัง ใช้ shadow column/table + backfill worker แบบ batch + atomic view/index swap พร้อม fallback BM25 ระหว่างสลับเพื่อไม่ให้ค้นหาสะดุด
