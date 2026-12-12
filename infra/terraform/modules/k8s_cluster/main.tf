# Module k8s_cluster: resources: managed Kubernetes (EKS/GKE) + node pool หลัก, OIDC provider, add-ons (CNI/Cilium, metrics-server)

terraform {
  required_version = ">= 1.6.0"
}

locals {
  k8s_cluster_name = "${var.name_prefix}-${var.environment}-k8s_cluster"
  k8s_cluster_tags = merge(var.tags, {
    module      = "k8s_cluster"
    environment = var.environment
    managed_by  = "terraform"
  })
}
