# Module mlops_training: Terraform module mlops_training main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  mlops_training_name = "${var.name_prefix}-${var.environment}-mlops_training"
  mlops_training_tags = merge(var.tags, {
    module      = "mlops_training"
    environment = var.environment
    managed_by  = "terraform"
  })
}
