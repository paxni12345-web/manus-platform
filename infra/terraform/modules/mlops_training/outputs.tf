output "module_id" {
  description = "Non-secret identifier or ARN reference for mlops_training"
  value       = "${var.name_prefix}-${var.environment}-mlops_training"
}

output "resource_arn" {
  description = "Logical ARN/name reference for mlops_training (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:mlops_training/${var.name_prefix}-${var.environment}"
}
