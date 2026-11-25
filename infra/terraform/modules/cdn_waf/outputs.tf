output "module_id" {
  description = "Non-secret identifier or ARN reference for cdn_waf"
  value       = "${var.name_prefix}-${var.environment}-cdn_waf"
}

output "resource_arn" {
  description = "Logical ARN/name reference for cdn_waf (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:cdn_waf/${var.name_prefix}-${var.environment}"
}
