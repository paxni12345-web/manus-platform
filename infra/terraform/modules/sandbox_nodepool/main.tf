# Module sandbox_nodepool: resources: node pool แยกสำหรับ sandbox (gVisor runtimeClass, taints, autoscaling, spot ได้)

terraform {
  required_version = ">= 1.6.0"
}

locals {
  sandbox_nodepool_name = "${var.name_prefix}-${var.environment}-sandbox_nodepool"
  sandbox_nodepool_tags = merge(var.tags, {
    module      = "sandbox_nodepool"
    environment = var.environment
    managed_by  = "terraform"
  })
}
