output "module_id" {
  description = "Non-secret identifier or ARN reference for k8s_cluster"
  value       = local.k8s_cluster_name
}

output "resource_arn" {
  description = "Logical ARN/name reference for k8s_cluster (secrets stored in KMS/SecretsManager)"
  value       = "arn:aws:iris:${var.region}:${var.account_id}:k8s_cluster/${var.name_prefix}-${var.environment}"
}

output "tags" {
  description = "Resolved resource tags for k8s_cluster"
  value       = local.k8s_cluster_tags
}
