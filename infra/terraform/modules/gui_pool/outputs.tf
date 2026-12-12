output "module_id" {
  description = "Non-secret identifier or ARN reference for gui_pool"
  value       = local.gui_pool_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for gui_pool (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:gui_pool/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for gui_pool"
  value       = local.gui_pool_tags
}
