output "module_id" {
  description = "Non-secret identifier or ARN reference for iam"
  value       = "${var.name_prefix}-${var.environment}-iam"
}

output "resource_arn" {
  description = "Logical ARN/name reference for iam (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:iam/${var.name_prefix}-${var.environment}"
}
