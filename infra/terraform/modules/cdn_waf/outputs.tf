output "module_id" {
  description = "Non-secret identifier or ARN reference for cdn_waf"
  value       = local.cdn_waf_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for cdn_waf (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:cdn_waf/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for cdn_waf"
  value       = local.cdn_waf_tags
}
