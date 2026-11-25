output "module_id" {
  description = "Non-secret identifier or ARN reference for k8s_cluster"
  value       = "${var.name_prefix}-${var.environment}-k8s_cluster"
}

output "resource_arn" {
  description = "Logical ARN/name reference for k8s_cluster (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:ap-southeast-1:000000000000:k8s_cluster/${var.name_prefix}-${var.environment}"
}
