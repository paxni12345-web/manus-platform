output "module_id" {
  description = "Non-secret identifier or ARN reference for dns_tls"
  value       = "${var.name_prefix}-${var.environment}-dns_tls"
}

output "resource_arn" {
  description = "Logical ARN/name reference for dns_tls (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:dns_tls/${var.name_prefix}-${var.environment}"
}
