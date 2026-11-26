output "module_id" {
  description = "Non-secret identifier or ARN reference for kms_byok"
  value       = "${var.name_prefix}-${var.environment}-kms_byok"
}

output "resource_arn" {
  description = "Logical ARN/name reference for kms_byok (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:kms_byok/${var.name_prefix}-${var.environment}"
}
