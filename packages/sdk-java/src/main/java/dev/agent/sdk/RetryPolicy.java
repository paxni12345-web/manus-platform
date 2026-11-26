// [Java] retry แบบ exponential backoff+jitter เฉพาะคำขอที่ idempotent/มี idempotency key, เคารพ Retry-After · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
package dev.agent.sdk;
public class RetryPolicy { public static final String VERSION = "0.1.0"; }
