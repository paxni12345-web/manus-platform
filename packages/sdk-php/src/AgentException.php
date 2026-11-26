<?php
declare(strict_types=1);
namespace Agent\Sdk;
// [PHP] ลำดับชั้น error ตรงกับรหัส error ของ API (AUTH, QUOTA, NOT_FOUND, VALIDATION, RATE_LIMIT, SERVER) พร้อม request_id · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
class AgentException { public const VERSION = '0.1.0'; }
