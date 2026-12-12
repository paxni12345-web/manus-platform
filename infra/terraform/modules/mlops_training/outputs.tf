output "module_id" {
  description = "Non-secret identifier or ARN reference for mlops_training"
  value       = local.mlops_training_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for mlops_training (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:mlops_training/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for mlops_training"
  value       = local.mlops_training_tags
}
