<?php
declare(strict_types=1);
namespace Agent\Sdk;
// [PHP] รับ SSE ของงาน: ต่อใหม่ด้วย Last-Event-ID, ไม่ซ้ำ/ไม่ตกหล่น, heartbeat, ยกเลิกได้ · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
class EventStream { public const VERSION = '0.1.0'; }
