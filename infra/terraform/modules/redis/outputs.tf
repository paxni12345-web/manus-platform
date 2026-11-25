output "module_id" {
  description = "Non-secret identifier or ARN reference for redis"
  value       = "${var.name_prefix}-${var.environment}-redis"
}

output "resource_arn" {
  description = "Logical ARN/name reference for redis (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:redis/${var.name_prefix}-${var.environment}"
}
