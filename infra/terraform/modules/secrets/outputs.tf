output "module_id" {
  description = "Non-secret identifier or ARN reference for secrets"
  value       = local.secrets_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for secrets (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:secrets/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for secrets"
  value       = local.secrets_tags
}
