# Module kms_byok: Terraform module kms_byok main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  kms_byok_name = "${var.name_prefix}-${var.environment}-kms_byok"
  kms_byok_tags = merge(var.tags, {
    module      = "kms_byok"
    environment = var.environment
    managed_by  = "terraform"
  })
}
