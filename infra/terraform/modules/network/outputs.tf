output "module_id" {
  description = "Non-secret identifier or ARN reference for network"
  value       = "${var.name_prefix}-${var.environment}-network"
}

output "resource_arn" {
  description = "Logical ARN/name reference for network (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:network/${var.name_prefix}-${var.environment}"
}
