output "module_id" {
  description = "Non-secret identifier or ARN reference for channels_gateway"
  value       = local.channels_gateway_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for channels_gateway (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:channels_gateway/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for channels_gateway"
  value       = local.channels_gateway_tags
}
