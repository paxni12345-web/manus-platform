# 00 · Extension Vision & Confirmed Phase 2 Scope (`E0`–`E16`)

> **Stage 1 Planning Deliverable** · ต่อยอดจาก Phase 1 Base Plan (`961` ไฟล์ บน commit `94e4bc4`) ตามคำสั่งยืนยัน `"เอาค่าแนะนำทั้งหมด"` ของผู้ใช้ · ห้ามเขียนโค้ด Phase 2 ก่อนผู้ใช้ยืนยันจบ Stage 1

## 1. เป้าหมายส่วนขยาย (Phase 2)
ยกระดับแพลตฟอร์ม Manus-style Agent จากฐาน single/multi-user execution loop ให้ทำงานร่วมกับแอปจริงของผู้ใช้ (`E1`), จดจำบริบทและค้นคลังเอกสารไทยพร้อมอ้างอิง (`E3`), ทำงานอัตโนมัติตามเวลาและ event (`E6`), ขยายความสามารถด้วย skills (`E2`), สร้างเอกสารและสื่อระดับใช้งานจริง (`E4`), ค้นคว้าขนาดใหญ่พร้อมควบคุมคุณภาพ/ความปลอดภัย (`E7`), ส่งต่อเบราว์เซอร์แบบ live takeover เมื่อเจอ login/CAPTCHA (`E5`), รองรับองค์กร RBAC + policy (`E8-basic`), แจ้งเตือน/PDPA/kill switch (`E10`), UI & Design System บนเว็บ (`E12-web-ui`), และชุดทดสอบ/eval 100 งาน (`E16`).

## 2. สรุป Pack ที่เลือกและไม่เลือก (`"เอาค่าแนะนำทั้งหมด"`)

### 2.1 Selected Packs (12 Packs · 55 Active Batches · 1,449 ไฟล์ใหม่)
| Order | Pack | เนื้อหาหลักที่รวมในแผน | Batches | ไฟล์ใหม่ | Dependencies | ค่าเริ่มต้น Flag |
|---:|---|---|---|---:|---|---|
| 1 | `E0` | Contracts (12), DB models (25), repos (21), migrations `0009`–`0013` & `0015`–`0020`, seeds, Stage 1 ext docs & `manifest-ext.json` | `B51`–`B53` | 103 | Base `94e4bc4` | บังคับฐาน (0014 reserved) |
| 2 | `E1` | Connectors core + OAuth vault/PKCE + MCP client (stdio in sandbox, http/sse) + **7 connectors** (`gmail`, `google_calendar`, `google_drive`, `slack`, `github`, `notion`, `line`) + API/worker wiring | `B54`–`B55`, `B58`–`B59`, `B85` (part) | 117 | `E0` | `ext_connectors=false`, `ext_mcp=false` |
| 3 | `E3` | Memory & Knowledge Base (`pgvector` HNSW + Thai BM25 hybrid retrieval, user memory policy, ingestion pipeline, 4 tools, API/worker) | `B61`–`B64`, `B85` (part) | 98 | `E0` | `ext_memory=false`, `ext_knowledge=false` |
| 4 | `E6` | Scheduler (`FOR UPDATE SKIP LOCKED`, cron/DST, misfire) + Triggers (`webhook`, `email`, `connector_event`) + 3 tools + API/worker | `B65`–`B67`, `B86` (part) | 54 | `E0` (`+E1` for email/connector triggers) | `ext_scheduler=false`, `ext_triggers=false` |
| 5 | `E2` | Skills / Plugins (`SKILL.md` progressive disclosure, validator, `ed25519` signing, `list_skills`/`read_skill`, 10 builtin skills) | `B68`–`B70`, `B85` (part) | 54 | `E0` | `ext_skills=false` |
| 6 | `E4` | Docgen library (`pptx`, `docx`, `xlsx`, `pdf` Thai shaping, `charts`, `html_report`) + 15 document/media tools + server providers | `B71`–`B76` | 169 | `E0` (`+E1` optional for `email_send`) | `ext_docgen=false`, `ext_media=false` |
| 7 | `E7` | Agent Core ext (workflow DAG, wide research map-reduce, self-check/citation guard, moderation/policy_engine/PII guard, learning/A-B/regression, long-horizon wake/sleep, 12 templates) | `B77`–`B81`, `B86` (part) | 97 | `E0` (`+E1`–`E4` optional flows) | `ext_wide_research=false`, `ext_templates=false` |
| 8 | `E5` | Browser extensions + 8 tools (incl. `request_takeover`) + Xvfb/x11vnc/noVNC proxy, input injector, CAPTCHA detector, encrypted profile vault, recordings, takeover gateway | `B82`–`B84`, `B86` (part) | 68 | `E0` | `ext_takeover=false` |
| 9 | `E10` | Notifications (email/webpush/in-app/slack/line/webhook, excl. `credit_low.j2`) + Platform (feature flags, outbound webhooks, PDPA export/delete, kill switch, maintenance, i18n server msgs) + auth (`session_cookies`, `device_flow`) | `B87`–`B91` | 102 | `E0` | `ext_notifications=false`, `ext_pdpa=false` |
| 10 | `E8-basic` | Orgs, RBAC matrix, `PolicyEvaluator` + Redis policy cache, invitations, workspaces, sharing, BYOK (excl. SSO/SCIM, audit export, data residency) | `B92`–`B93` | 35 | `E0`, `E10` | `ext_orgs=false` |
| 11 | `E12-web-ui` | Design System `@agent/ui` (`16` core files + `41` component dirs = `177` files) + `apps/web` stores/i18n/hooks/libs + `22` App Router pages + scoped web components | `B98`–`B102`, `B104`–`B108` | 344 | `E0` + backend pack flags | Per-surface UI flags `false` |
| 12 | `E16` | Evals & Verification (10 graders, 8 suites excl. `cost.yaml`, 7 rubrics, 6 datasets, 4 eval tools, **98 eval YAML tasks** `E001`–`E100` excl. `E089`–`E090`, 9 fake servers excl. `fake_stripe`, 3 fixtures, int/sec/chaos/load/e2e tests, 6 `docs/plan/ext/` + 14 docs) | `B126`–`B130` (parallel per pack) | 208 | All enabled packs | Always active in CI/eval |
| **Total** | **12 Packs** | **Phase 2 Selected Extension Scope** (`source: 720`, `test: 493`, `config_doc_asset: 236`) | **55 Active Batches** | **1,449** | Combined Base (`961`) + Ext (`1,449`) = **2,410** files | Safe default-OFF rollout |

> **Discrepancy Note Verified During Stage 1**: Guide / MANIFEST section headings state "43 UI components", whereas the enumerated file list in `manus-ext-3-manifest.md` contains **41 component directories** (`4` files each: `.tsx`, `.test.tsx`, `index.ts`, `.stories.tsx`, or `3` where `EmptyState`/`Kbd`/`Menu` omit unit tests) = `161` component files + `16` core/token/util files = `177` files in `packages/ui`. Plus **68 scoped base-file modifications** apply to selected packs (out of 74 listed in Guide Section 7; 6 pure-E9/E11/E14 base files are deferred).

### 2.2 Excluded Packs, Connectors, & Batch Slots (Deferred)
| รายการที่ตัดออก | เหตุผล / จุดที่เตรียมรองรับไว้ล่วงหน้า | Skipped Batch Slots |
|---|---|---|
| `E9` (Billing, Credits, Stripe, `billing.py`, `fake_stripe.py`, `cost.yaml`, `E089`–`E090`, `CreditLow*`, `use-billing`) | ยังไม่เปิดเก็บเงินในรอบนี้ · จองเลข Alembic `0014_billing.py` และตัดเฉพาะ hook เครดิตออกโดยยังคง cost accounting ระดับฐาน | `B95`–`B97` |
| `E8-enterprise` (SSO OIDC/SAML, SCIM, `audit_export`, `data_residency`, org/sso+audit pages) | ยังไม่ขายระดับ Enterprise SSO/SCIM · คง `E8-basic` (Orgs/RBAC/Policy/Workspaces/BYOK) พร้อมเพิ่มทีหลังได้ | `B94` |
| `E1-unselected` (9 connectors: `google_docs`, `google_sheets`, `discord`, `linear`, `jira`, `outlook`, `onedrive`, `dropbox`, `airtable`) | โฟกัส 7 connectors หลักที่คุ้มค่าสูงก่อน · เพิ่มภายหลังได้แบบ plugin โดยไม่แก้ core | `B56`–`B57`, `B60` |
| `E11` (K8s operator, Firecracker microVM, gVisor, egress proxy, image variants) | ใช้ `SANDBOX_PROVIDER=docker` และ remote providers (`E2B`/`Fly`) จากฐานต่อไปก่อน | `B112`–`B116` (shared) |
| `E12-admin` (`apps/admin/*` + 8 `admin_*` API routers) | ลดภาระ frontend/admin เพิ่มเติม · ใช้ CLI/API ภายในและ logs/Grafana แทนชั่วคราว | `B103`, `B109`–`B111` |
| `E13` (Expo mobile app) | ใช้ responsive web + PWA จาก `apps/web` | `B122`–`B125` |
| `E14` (Python/TS SDK, CLI ext, examples, docs-site) | ใช้ REST/SSE API และ Web UI โดยตรงก่อน | `B119`–`B121` |
| `E15` (Terraform, Helm, ArgoCD, multi-env ops/chaos/k6 scripts) | ใช้ Docker Compose, Lightning AI, Render Blueprint จาก Phase 1 ต่อเนื่อง | `B112`–`B118` |

## 3. นโยบาย Feature Flags และ Value-Ordered Rollout
1. **Default-OFF Strategy**: ทุกฟีเจอร์ของ Phase 2 ถูกปิดด้วย feature flag (`False` เป็นค่าเริ่มต้นใน `packages/config/feature_flags.py` และ DB `feature_flags`) โค้ดที่ยังเปิด flag ไม่ผ่านเกณฑ์ acceptance จะไม่กระทบเส้นทางหลักของ Phase 1
2. **Vertical Delivery + Independent Packs**: แต่ละ pack ต้องทดสอบและเปิดใช้งานได้โดยไม่พึ่ง pack ที่ยังไม่ทำ (เช่น `E6` ใช้ schedule/webhook trigger ได้แม้ `E1` ปิดอยู่ โดยซ่อนเฉพาะ `email`/`connector_event` triggers) และทำ `E16` unit/security/eval tasks ควบคู่ในทุก batch
3. **Human Review Gate**: ไฟล์ด้านความปลอดภัย สิทธิ์องค์กร vault และ RLS (`packages/security/*`, `packages/connectors/vault.py`, `packages/orgs/*`, `packages/db/migrations/*`) ต้องผ่านการตรวจจากผู้ดูแลก่อนเปิด flag ใน production

## 4. Base Gate Waiver Note (ความโปร่งใสก่อนเริ่ม `B51`)
- **สถานะฐาน Phase 1 (`94e4bc4`)**: โค้ดครบ `961` ไฟล์ ผ่านการตรวจสอบ static analysis (`ruff`, `mypy --strict`, `lint-imports`), manifest validation (`check_manifest.py`), unit/mocked API/worker tests และ Web Vitest/TSC build ในสภาพแวดล้อม offline CI เรียบร้อยแล้ว
- **Base Gate Waiver**: เกณฑ์ใน `manus-ext-0-guide.md` หัวข้อ 2 บางส่วนที่ต้องใช้สภาพแวดล้อมจริง — ได้แก่ **live Docker daemon sandbox E2E**, **live LLM 25-task eval**, และ **pilot user feedback** — ยังอยู่ในสถานะ *pending live verification* (ยังไม่ได้รันกับ API/Docker จริงครบ)
- **เงื่อนไขกำกับ**: อนุญาตให้เริ่มพัฒนาโค้ดส่วนขยายตั้งแต่ `B51` (`E0`) ด้วย flag ปิด (`default=False`) เพื่อความต่อเนื่องของวิศวกรรม แต่ **ห้ามเปิด feature flag ใดๆ ใน production** จนกว่าทั้ง **Phase 1 Live Gates** และ **Per-Pack Acceptance Gates** ใน [04-ext-acceptance.md](file:///root/.gemini/antigravity-cli/scratch/manus-platform/docs/plan/ext/04-ext-acceptance.md) จะผ่านครบทุกข้อ
