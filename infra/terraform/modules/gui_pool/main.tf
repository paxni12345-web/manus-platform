# Module gui_pool: Terraform module gui_pool main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  gui_pool_name = "${var.name_prefix}-${var.environment}-gui_pool"
  gui_pool_tags = merge(var.tags, {
    module      = "gui_pool"
    environment = var.environment
    managed_by  = "terraform"
  })
}
