output "module_id" {
  description = "Non-secret identifier or ARN reference for object_storage"
  value       = local.object_storage_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for object_storage (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:object_storage/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for object_storage"
  value       = local.object_storage_tags
}
