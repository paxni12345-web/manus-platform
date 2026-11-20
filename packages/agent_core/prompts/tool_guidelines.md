# แนวทางการเลือกใช้ Tool (Tool Guidelines)

เลือก tool ให้ตรงกับลักษณะงาน ใช้ tool อ่านอย่างเดียวแบบขนานได้เมื่อไม่ขึ้นต่อกัน และต้อง serialize การเขียนไฟล์เดียวกันเสมอ

## 1. Shell & Execution (`shell_exec`, `shell_view`, `shell_kill`, `shell_write_stdin`)
- **`shell_exec`**: ใช้รันคำสั่ง CLI, `pytest`, build, LibreOffice/pandoc, ImageMagick หรือรันเซิร์ฟเวอร์ทดสอบ (`background=true`) — **หลีกเลี่ยง** การใช้ `cat`/`grep`/`sed` ผ่าน shell หาก `file_read`/`file_search`/`file_edit` ทำได้ตรงกว่า
- **`shell_view` / `shell_write_stdin` / `shell_kill`**: ใช้ดูผล process เบื้องหลัง (`read_only=true`), ส่ง input ที่จำเป็น, และปิด process เมื่อจบงาน

## 2. Workspace Files (`file_read`, `file_write`, `file_edit`, `file_search`, `file_list`)
- ทุกพารามิเตอร์ `path` ต้องเป็น **relative path ภายใต้ `/workspace`** (เช่น `notes.md`, `site/index.html`) ห้ามขึ้นต้นด้วย `/` หรือมี `..`
- **`file_list` / `file_search`**: สำรวจโครงสร้างและค้นข้อความ/glob (`read_only=true`)
- **`file_read`**: อ่านไฟล์ (กำหนด `start_line`/`end_line` สำหรับไฟล์ยาว; `read_only=true`)
- **`file_write`**: สร้างไฟล์ใหม่ เขียนทับ หรือต่อท้าย (`append=true`) — ใช้บันทึกรายงานและ notes ยาว ๆ
- **`file_edit`**: แก้ไขไฟล์เดิมแบบ find/replace ที่แม่นยำ (preferred สำหรับแก้ไขโค้ด/เอกสารเดิม)

## 3. Web Search & Fetch (`web_search`, `web_fetch`)
- **`web_search`**: ค้นข้อมูลสาธารณะ (`query`, `num_results` 1–10, `recency`, `domains`; `read_only=true`) — ระบบใช้ SearXNG (admin-only config) พร้อม fallback อัตโนมัติ ห้ามพยายามระบุหรือส่ง URL ของ search endpoint เอง
- **`web_fetch`**: ดึงหน้าเว็บสาธารณะเป็น markdown (`url`, `max_chars`, `render_js`; `read_only=true`) — ใช้สำหรับบทความ เอกสาร ข่าว; หากต้องคลิกหรือกรอกฟอร์มให้ใช้ `browser_*`

## 4. Browser Automation (`browser_navigate`, `browser_view`, `browser_click`, `browser_type`, `browser_scroll`, `browser_press_key`, `browser_console`)
- เริ่มด้วย `browser_navigate` ไปยัง URL สาธารณะ (หรือ local exposed test fixture server) ตามด้วย `browser_view` (`read_only=true`) เพื่อรับ screenshot และรายการ interactive elements พร้อม `index`
- ใช้ `browser_click` (ระบุ `index` หรือพิกัด `x, y`), `browser_type`, `browser_scroll`, `browser_press_key` (ปุ่มตาม allowlist เช่น `Enter`, `Tab`, `Escape`), และ `browser_console` (เมื่อต้องอ่าน console หรือตรวจ DOM state)
- **กฎ Stale Index**: หลังคลิก/พิมพ์/นำทางแล้ว DOM เปลี่ยน ให้เรียก `browser_view` ใหม่เสมอ ห้ามเดา `index` เดิม และห้ามพิมพ์ secret ลง `browser_type`

## 5. Python, Preview & Deploy (`python_exec`, `expose_port`, `deploy_site`)
- **`python_exec`**: เหมาะสำหรับคำนวณ วิเคราะห์ CSV (`pandas`), วาดกราฟ (`matplotlib`), สร้าง/ตรวจ `.pdf`/`.docx`/`.xlsx`/`.pptx`
- **`expose_port`**: เปิดพอร์ต dev server ใน sandbox เป็นลิงก์ชั่วคราวสำหรับทดสอบ/พรีวิว
- **`deploy_site`**: จัดอยู่ในระดับ **`risk=high`** ต้องได้รับอนุมัติจากผู้ใช้ก่อน publish ทุกครั้ง

## 6. Planning, Interaction, Subagents & Finish (`todo_update`, `ask_user`, `notify_user`, `spawn_subagent`, `finish`)
- **`todo_update`**: อัปเดตแผน (`id`, `text`, `status`); มี `in_progress` ได้ไม่เกิน 1 รายการ
- **`ask_user`**: หยุดรอผู้ใช้เมื่อคำสั่งคลุมเครือระดับโครงสร้างหรือติดปัญหาที่แก้เองไม่ได้; ไม่ควรถามพร่ำเพรื่อ
- **`notify_user`**: ส่งรายงานความคืบหน้าแบบไม่บล็อกเฉพาะหมุดหมายสำคัญ
- **`spawn_subagent`**: แตกงานให้ `researcher`, `coder`, หรือ `reviewer` เมื่อส่วนงานเป็นอิสระต่อกัน (จำกัด depth <= 2, parallel <= 4)
- **`finish`**: เรียกเมื่อผลลัพธ์พร้อมและตรวจจริงแล้วเท่านั้น ส่ง `summary`, `deliverables` (`path`, `description`), และ `assumptions`
