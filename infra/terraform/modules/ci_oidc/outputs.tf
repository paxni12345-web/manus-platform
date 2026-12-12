output "module_id" {
  description = "Non-secret identifier or ARN reference for ci_oidc"
  value       = local.ci_oidc_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for ci_oidc (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:ci_oidc/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for ci_oidc"
  value       = local.ci_oidc_tags
}
