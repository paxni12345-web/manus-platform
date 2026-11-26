<?php
declare(strict_types=1);
namespace Agent\Sdk;
// [PHP] retry แบบ exponential backoff+jitter เฉพาะคำขอที่ idempotent/มี idempotency key, เคารพ Retry-After · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
class RetryPolicy { public const VERSION = '0.1.0'; }
