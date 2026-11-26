output "module_id" {
  description = "Non-secret identifier or ARN reference for realtime_livekit"
  value       = "${var.name_prefix}-${var.environment}-realtime_livekit"
}

output "resource_arn" {
  description = "Logical ARN/name reference for realtime_livekit (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:realtime_livekit/${var.name_prefix}-${var.environment}"
}
