output "module_id" {
  description = "Non-secret identifier or ARN reference for dns_tls"
  value       = local.dns_tls_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for dns_tls (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:dns_tls/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for dns_tls"
  value       = local.dns_tls_tags
}
