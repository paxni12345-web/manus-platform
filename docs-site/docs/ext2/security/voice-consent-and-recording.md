# ความยินยอมและการบันทึกเสียง

> Section: `security` · Guide ID: `voice-consent-and-recording`

## ภาพรวม (Overview)

ความยินยอมและการบันทึกเสียง สำหรับแพลตฟอร์ม Iris Ext2 — เอกสารนี้อธิบายเป้าหมาย ขั้นตอนการใช้งานจริง ข้อควรระวังด้านความปลอดภัย และ endpoint ที่เกี่ยวข้อง

## ขั้นตอนการใช้งาน (Step-by-step)

1. ตรวจสอบ feature flag และสิทธิ์องค์กร (`OrgPolicy`) ก่อนเปิดใช้งานฟีเจอร์ `voice-consent-and-recording`
2. กำหนดค่าข้อมูลรับรองผ่าน Vault Reference หรือ Environment Variables (ไม่ฝัง secret ในไฟล์)
3. ทดสอบในสภาพแวดล้อม sandbox หรือผ่าน `scripts/check_manifest.py` และ unit tests
4. เปิดใช้จริงแบบค่อยเป็นขั้น พร้อมติดตามเมตริกและ audit log

## ข้อควรระวังด้านความปลอดภัย (Security Notes)

- การกระทำที่ส่งข้อความ ออกคำสั่งเขียน เปลี่ยนแปลงสิทธิ์ หรือเกี่ยวข้องกับการเงิน ต้องผ่านการอนุมัติจากผู้ใช้ (`requires_approval: true`)
- ข้อมูลภายนอกทั้งหมดถูกห่อด้วย `untrusted_wrapper` และปฏิบัติตาม PDPA / DLP policy

## อ้างอิง (References)

- Architecture & API overview: `/v1/` endpoints under `apps/api/routers/`
- Feature flags default to `false` until explicitly enabled by the workspace owner.
