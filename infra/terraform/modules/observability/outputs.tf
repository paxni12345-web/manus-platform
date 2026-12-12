output "module_id" {
  description = "Non-secret identifier or ARN reference for observability"
  value       = local.observability_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for observability (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:observability/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for observability"
  value       = local.observability_tags
}
