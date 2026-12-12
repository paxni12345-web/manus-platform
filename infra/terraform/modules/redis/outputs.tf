output "module_id" {
  description = "Non-secret identifier or ARN reference for redis"
  value       = local.redis_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for redis (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:redis/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for redis"
  value       = local.redis_tags
}
