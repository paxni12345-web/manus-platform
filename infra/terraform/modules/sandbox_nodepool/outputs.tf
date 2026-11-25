output "module_id" {
  description = "Non-secret identifier or ARN reference for sandbox_nodepool"
  value       = "${var.name_prefix}-${var.environment}-sandbox_nodepool"
}

output "resource_arn" {
  description = "Logical ARN/name reference for sandbox_nodepool (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:sandbox_nodepool/${var.name_prefix}-${var.environment}"
}
