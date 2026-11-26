output "module_id" {
  description = "Non-secret identifier or ARN reference for channels_gateway"
  value       = "${var.name_prefix}-${var.environment}-channels_gateway"
}

output "resource_arn" {
  description = "Logical ARN/name reference for channels_gateway (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:channels_gateway/${var.name_prefix}-${var.environment}"
}
