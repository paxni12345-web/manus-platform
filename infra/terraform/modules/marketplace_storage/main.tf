# Module marketplace_storage: Terraform module marketplace_storage main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  marketplace_storage_name = "${var.name_prefix}-${var.environment}-marketplace_storage"
  marketplace_storage_tags = merge(var.tags, {
    module      = "marketplace_storage"
    environment = var.environment
    managed_by  = "terraform"
  })
}
