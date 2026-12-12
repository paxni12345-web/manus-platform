# Module ci_oidc: resources: OIDC ให้ GitHub Actions deploy โดยไม่มี static key

terraform {
  required_version = ">= 1.6.0"
}

locals {
  ci_oidc_name = "${var.name_prefix}-${var.environment}-ci_oidc"
  ci_oidc_tags = merge(var.tags, {
    module      = "ci_oidc"
    environment = var.environment
    managed_by  = "terraform"
  })
}
