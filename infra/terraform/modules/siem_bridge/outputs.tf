output "module_id" {
  description = "Non-secret identifier or ARN reference for siem_bridge"
  value       = "${var.name_prefix}-${var.environment}-siem_bridge"
}

output "resource_arn" {
  description = "Logical ARN/name reference for siem_bridge (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:siem_bridge/${var.name_prefix}-${var.environment}"
}
