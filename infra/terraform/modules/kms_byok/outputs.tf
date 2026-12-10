output "module_id" {
  description = "Non-secret identifier or ARN reference for kms_byok"
  value       = local.kms_byok_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for kms_byok (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:kms_byok/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for kms_byok"
  value       = local.kms_byok_tags
}
