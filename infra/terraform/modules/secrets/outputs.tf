output "module_id" {
  description = "Non-secret identifier or ARN reference for secrets"
  value       = "${var.name_prefix}-${var.environment}-secrets"
}

output "resource_arn" {
  description = "Logical ARN/name reference for secrets (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:secrets/${var.name_prefix}-${var.environment}"
}
