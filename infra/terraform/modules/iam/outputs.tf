output "module_id" {
  description = "Non-secret identifier or ARN reference for iam"
  value       = local.iam_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for iam (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:iam/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for iam"
  value       = local.iam_tags
}
