# Module network: resources: VPC, subnets (public/private/sandbox), NAT, route tables, flow logs, security groups พื้นฐาน

terraform {
  required_version = ">= 1.6.0"
}

locals {
  network_name = "${var.name_prefix}-${var.environment}-network"
  network_tags = merge(var.tags, {
    module      = "network"
    environment = var.environment
    managed_by  = "terraform"
  })
}
