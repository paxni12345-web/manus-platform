output "module_id" {
  description = "Non-secret identifier or ARN reference for sandbox_nodepool"
  value       = local.sandbox_nodepool_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for sandbox_nodepool (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:sandbox_nodepool/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for sandbox_nodepool"
  value       = local.sandbox_nodepool_tags
}
