output "module_id" {
  description = "Non-secret identifier or ARN reference for gui_pool"
  value       = "${var.name_prefix}-${var.environment}-gui_pool"
}

output "resource_arn" {
  description = "Logical ARN/name reference for gui_pool (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:gui_pool/${var.name_prefix}-${var.environment}"
}
