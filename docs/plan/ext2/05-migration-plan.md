# 05 · Database Migration Plan (`0028` → `0032` → `0033` → `0023`)

> **Stage 1 Planning Deliverable (`B466`)** · ต่อจาก PostgreSQL schema Ext1 (`0020_rls_ext.py`) และสงวน slot ของ packs ที่เลื่อนไว้

## 1. สาย Migration แบบเส้นตรงตามลำดับสร้างจริง (Linear Alembic Chain)
เนื่องจากลำดับสร้าง Layer A → B → C สร้าง `E30 → E37 → E39 → E25` ตามลำดับ (ไม่ได้สร้าง `0021`, `0022`, `0024`–`0027`, `0029`–`0031` จาก packs ที่ตัดออก) เพื่อป้องกัน Alembic multiple heads จึงเชื่อม `down_revision` เป็น **เส้นตรงเส้นเดียว**:

```text
0020_rls_ext (Ext1 HEAD, revision = "0020")
   └─▶ 0028_verification   [E30 · Batch B485]  (tables: verification_runs + indexes)
         └─▶ 0032_security_ext2  [E37 · Batch B624]  (tables: org_policy_docs, canary_events + RLS)
               └─▶ 0033_costplan [E39 · Batch B679]  (table: cost_estimates + index/RLS)
                     └─▶ 0023_channels [E25 · Batch B244]  (tables: channel_configs, external_identities, channel_message_log + indexes/RLS)
```

*(คงเลขไฟล์ migration เดิมของแต่ละ pack เพื่อความสอดคล้องกับ MANIFEST และชี้ `down_revision` ต่อกันโดยตรง — เหมือนรูปแบบที่ Ext1 สงวน `0014_billing.py` ไว้ระหว่าง `0013` → `0015`)*

## 2. สรุปตารางและนโยบาย RLS ประจำแต่ละ Migration

| Revision | Batch (Pack) | ตารางใหม่ & คอลัมน์หลัก | RLS & Security Constraints |
|---|---|---|---|
| `0028_verification` | `B485` (`E30`) | `verification_runs(id, task_id FK tasks, criteria JSONB, verdict JSONB, rounds INT, cost NUMERIC, created_at)` | Index `(task_id, created_at DESC)`; RLS อ้างสิทธิ์ผ่าน `tasks.owner_id` / `org_id` |
| `0032_security_ext2` | `B624` (`E37`) | `org_policy_docs(id, org_id, version, source TEXT, compiled_ref TEXT, status, created_by, created_at)`, `canary_events(id, org_id, kind, ref_hash, detected_at)` | ห้ามเก็บ secret ดิบใน `canary_events`; บังคับ `org_id` RLS Isolation ทุก query; `UNIQUE(org_id, version)` |
| `0033_costplan` | `B679` (`E39`) | `cost_estimates(id, task_id, owner_id, min_usd NUMERIC, likely_usd NUMERIC, max_usd NUMERIC, actual_usd NUMERIC, drivers JSONB, created_at)` | **Decoupled จาก `E9`**: อ้างอิง `tasks` / `usage_ledger` เดิมเท่านั้น ไม่พึ่งตาราง billing/credits |
| `0023_channels` | `B244` (`E25`) | `channel_configs(id, owner_id, org_id, channel, enabled, credentials_ref, settings JSONB)`, `external_identities(id, channel, external_id_hash, user_id, linked_at)`, `channel_message_log(id, owner_id, channel, direction, event_id, status, created_at)` | `credentials_ref` ห้ามเป็นค่า secret; `external_id_hash` HMAC/SHA256 เท่านั้น; `channel_message_log` เก็บเมตาไม่เก็บเนื้อหาแชต |

## 3. Reserved Migration Slots สำหรับส่วนที่เลื่อนไว้
- `0014_billing.py` (`E9` — เดิมจาก Ext1)
- `0021_gui_agent.py` (`E20`), `0022_voice_realtime.py` (`E26`)
- `0024_marketplace.py`, `0025_partners.py`, `0026_billing_ext.py` (`E24`), `0027_mlops.py` (`E22`)
- `0029_learning.py` (`E33`), `0030_sandbox_ext2.py` (`E35`), `0031_multi_agent.py` (`E36`)

## 4. เกณฑ์ทดสอบ Migration (Mandatory per Revision)
1. ทดสอบ `alembic upgrade head` บน DB ที่มีข้อมูล mock จาก `Base + Ext1 (0001..0020)` แล้ว downgrade ทีละขั้นกลับถึง `0020` โดยไม่มี object ค้าง (`test_0028`, `test_0032`, `test_0033`, `test_0023`)
2. ทดสอบ PostgreSQL RLS ข้าม user / ข้าม org (IDOR) ใน repository unit tests ทุกตารางใหม่
3. ทดสอบ PDPA hard-delete ลบข้อมูลใน `cost_estimates`, `channel_configs`, `external_identities`, `channel_message_log` และ `verification_runs` ได้ครบถ้วน
