// [Rust] retry แบบ exponential backoff+jitter เฉพาะคำขอที่ idempotent/มี idempotency key, เคารพ Retry-After · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
pub const MODULE_ID: &str = "retry";
