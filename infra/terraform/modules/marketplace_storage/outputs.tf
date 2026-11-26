output "module_id" {
  description = "Non-secret identifier or ARN reference for marketplace_storage"
  value       = "${var.name_prefix}-${var.environment}-marketplace_storage"
}

output "resource_arn" {
  description = "Logical ARN/name reference for marketplace_storage (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:marketplace_storage/${var.name_prefix}-${var.environment}"
}
