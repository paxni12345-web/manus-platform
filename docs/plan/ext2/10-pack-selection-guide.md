# 10 · Pack Selection Guide & Future Expansion Triggers

> **Stage 1 Planning Deliverable (`B466`)** · อธิบายเหตุผลในการเลือก 12 Packs รอบปัจจุบัน และเงื่อนไขปลดล็อก 11 Packs ที่เลื่อนไว้ในอนาคต

## 1. ตารางเปรียบเทียบเป้าหมายกับชุด Pack ในแผน Ext2

| เป้าหมาย | Packs ที่แนะนำ | จำนวนไฟล์ Ext2 (ประมาณ) | สถานะในแผนปัจจุบัน |
|---|---|---|---|
| ใช้เองส่วนตัว / ทีมเล็ก | `E30, E37, E32, E34, E38` + `E29(tests)` + `E17(<=30)` | ~1,100–1,250 | รวมอยู่ในแผนนี้ทั้งหมด |
| **ผลิตภัณฑ์สำหรับผู้ใช้ไทยทั่วไป (ACTIVE)** | ข้างบน + **`E28(4), E39, E25(4), E31, E27(th/en)`** | **`1,816`** (~138k LOC) | **เลือกใช้งานจริงใน Stage 1 นี้** |
| ขายองค์กร (Enterprise) | เพิ่ม `E23`, `E24`, `E21(2–3 ภาษา)`, `E12-admin` | +700–1,000 | **เลื่อน** (จนกว่าจะมีลูกค้า B2B & เติม `E8-ent`/`E9`) |
| เต็มสเปกทั้งชุด (Full E17–E39) | เพิ่ม `E18, E19, E20, E22, E26, E29(Infra), E33, E35, E36` + ส่วนที่ตัด | `6,366` (~492k LOC) | **เลื่อน** (รอข้อมูล pilot และ human reviewers) |

## 2. เงื่อนไขปลดล็อก Packs ที่เลื่อนไว้ (When to Un-defer Later)
| Deferred Pack | ไฟล์โดยประมาณ (เต็ม) | Trigger / เงื่อนไขที่ควรกลับมาทำในอนาคต |
|---|---|---|
| `E18` Skills 210 + Kit | 654 | เมื่อพบว่า 10 builtin skills (`E2`) ไม่พอครอบคลุมงานยอดนิยมของผู้ใช้จริง |
| `E19` Extra Tools 151 | 323 | เมื่อทีมต้องการแยก tool เฉพาะทางนอก `E17` 30 connectors |
| `E20` GUI / Computer-Use | 319 | เมื่อ browser (`E34`) ไม่สามารถทำงานกับโปรแกรม legacy บนเดสก์ท็อป/Android ที่ผู้ใช้ขอจริง (ต้องทำคู่ `E35` + `apps/admin`) |
| `E21` SDK 8 ภาษา | 345 | เมื่อ `/v1` API เสถียรและทำ `E14` (Python/TS SDK) แล้วมีนักพัฒนาภายนอกขอภาษาเพิ่ม (แนะนำเริ่ม Go/Rust/Java) |
| `E22` MLOps & RL Envs | 268 | เมื่อมีปริมาณ traffic เพียงพอ, มี consent workflow เฉพาะฝึกโมเดล, และต้องการ fine-tune โมเดลเอง |
| `E23` Enterprise & Compliance | 248 | เมื่อเริ่มขายแพ็กเกจ B2B/องค์กร (ต้องเปิด `E8-enterprise` SSO/SCIM + `apps/admin` จาก Ext1 ก่อน) |
| `E24` Marketplace & Partners | 163 | เมื่อเปิดระบบสร้างรายได้/ชำระเงิน (`E9` Stripe/PromptPay `0014` จาก Ext1 ต้องมาก่อน) |
| `E26` Voice/Video/Telephony | 146 | เมื่อผู้ใช้ไทยต้องการคุยเสียง WebRTC / โทรศัพท์ SIP จริง (ต้องผ่านนโยบาย voice consent & AI disclosure อย่างเข้มงวด) |
| `E33` User-Approved Learning | 112 | เมื่อ `E30` verifier และ `E32` context ทำงานจริงนิ่งแล้ว และต้องการเสนอ playbook ใหม่ให้ผู้ใช้อนุมัติรายชิ้น |
| `E35` Sandbox Time-Travel/Images | 155 | เมื่อย้ายจาก Docker/E2B/Fly ไป K8s/MicroVM (`E11`) เพื่อทำ snapshot/fork/warm-pool ขั้นสูง |
| `E36` Multi-Agent Teams (24 Roles) | 154 | เมื่อ Wide Research (`E7`) เพียงอย่างเดียวยังแก้โจทย์ที่ต้องถกเถียงระหว่างบทบาทไม่ได้ |
| `E17/E25/E27/E28/E29` ส่วนที่ตัด | ~3,479 | เพิ่ม connector/channel/provider/locale ทีละตัวตามคำขอผู้ใช้จริง (ใช้ `scripts/new_connector.py` และ template pattern) |
