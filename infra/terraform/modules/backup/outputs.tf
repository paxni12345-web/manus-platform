output "module_id" {
  description = "Non-secret identifier or ARN reference for backup"
  value       = local.backup_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for backup (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:backup/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for backup"
  value       = local.backup_tags
}
