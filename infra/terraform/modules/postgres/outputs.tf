output "module_id" {
  description = "Non-secret identifier or ARN reference for postgres"
  value       = local.postgres_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for postgres (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:postgres/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for postgres"
  value       = local.postgres_tags
}
