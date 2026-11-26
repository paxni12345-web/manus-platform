// [Swift] retry แบบ exponential backoff+jitter เฉพาะคำขอที่ idempotent/มี idempotency key, เคารพ Retry-After · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
public enum RetryPolicy { public static let version = "0.1.0" }
