output "module_id" {
  description = "Non-secret identifier or ARN reference for postgres"
  value       = "${var.name_prefix}-${var.environment}-postgres"
}

output "resource_arn" {
  description = "Logical ARN/name reference for postgres (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:postgres/${var.name_prefix}-${var.environment}"
}
