# Module siem_bridge: Terraform module siem_bridge main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  siem_bridge_name = "${var.name_prefix}-${var.environment}-siem_bridge"
  siem_bridge_tags = merge(var.tags, {
    module      = "siem_bridge"
    environment = var.environment
    managed_by  = "terraform"
  })
}
