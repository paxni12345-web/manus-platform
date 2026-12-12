output "module_id" {
  description = "Non-secret identifier or ARN reference for marketplace_storage"
  value       = local.marketplace_storage_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for marketplace_storage (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:marketplace_storage/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for marketplace_storage"
  value       = local.marketplace_storage_tags
}
