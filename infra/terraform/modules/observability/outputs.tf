output "module_id" {
  description = "Non-secret identifier or ARN reference for observability"
  value       = "${var.name_prefix}-${var.environment}-observability"
}

output "resource_arn" {
  description = "Logical ARN/name reference for observability (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:observability/${var.name_prefix}-${var.environment}"
}
