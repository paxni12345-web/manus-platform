output "module_id" {
  description = "Non-secret identifier or ARN reference for backup"
  value       = "${var.name_prefix}-${var.environment}-backup"
}

output "resource_arn" {
  description = "Logical ARN/name reference for backup (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:backup/${var.name_prefix}-${var.environment}"
}
