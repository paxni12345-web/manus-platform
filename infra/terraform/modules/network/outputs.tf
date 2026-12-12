output "module_id" {
  description = "Non-secret identifier or ARN reference for network"
  value       = local.network_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for network (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:network/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for network"
  value       = local.network_tags
}
