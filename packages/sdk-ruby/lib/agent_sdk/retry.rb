# frozen_string_literal: true
# [Ruby] retry แบบ exponential backoff+jitter เฉพาะคำขอที่ idempotent/มี idempotency key, เคารพ Retry-After · ตาม idiom ของภาษา (ไม่แปลตรงจากภาษาอื่น)
module AgentSdk; VERSION = '0.1.0' unless defined?(VERSION); end
