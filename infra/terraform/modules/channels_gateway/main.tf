# Module channels_gateway: Terraform module channels_gateway main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  channels_gateway_name = "${var.name_prefix}-${var.environment}-channels_gateway"
  channels_gateway_tags = merge(var.tags, {
    module      = "channels_gateway"
    environment = var.environment
    managed_by  = "terraform"
  })
}
