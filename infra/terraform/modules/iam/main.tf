# Module iam: resources: IAM roles/policies แบบ least-privilege ต่อ service (api, worker, operator, ci) + IRSA

terraform {
  required_version = ">= 1.6.0"
}

locals {
  iam_name = "${var.name_prefix}-${var.environment}-iam"
  iam_tags = merge(var.tags, {
    module      = "iam"
    environment = var.environment
    managed_by  = "terraform"
  })
}
