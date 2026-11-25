output "module_id" {
  description = "Non-secret identifier or ARN reference for object_storage"
  value       = "${var.name_prefix}-${var.environment}-object_storage"
}

output "resource_arn" {
  description = "Logical ARN/name reference for object_storage (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:object_storage/${var.name_prefix}-${var.environment}"
}
