output "module_id" {
  description = "Non-secret identifier or ARN reference for siem_bridge"
  value       = local.siem_bridge_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for siem_bridge (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:siem_bridge/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for siem_bridge"
  value       = local.siem_bridge_tags
}
