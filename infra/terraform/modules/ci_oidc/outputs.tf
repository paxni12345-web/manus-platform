output "module_id" {
  description = "Non-secret identifier or ARN reference for ci_oidc"
  value       = "${var.name_prefix}-${var.environment}-ci_oidc"
}

output "resource_arn" {
  description = "Logical ARN/name reference for ci_oidc (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:ci_oidc/${var.name_prefix}-${var.environment}"
}
