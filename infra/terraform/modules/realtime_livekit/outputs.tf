output "module_id" {
  description = "Non-secret identifier or ARN reference for realtime_livekit"
  value       = local.realtime_livekit_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for realtime_livekit (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:realtime_livekit/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for realtime_livekit"
  value       = local.realtime_livekit_tags
}
