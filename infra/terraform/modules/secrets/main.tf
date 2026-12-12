# Module secrets: resources: KMS keys + secrets manager (LLM keys, JWT, Stripe, OAuth client secrets) พร้อม rotation policy

terraform {
  required_version = ">= 1.6.0"
}

locals {
  secrets_name = "${var.name_prefix}-${var.environment}-secrets"
  secrets_tags = merge(var.tags, {
    module      = "secrets"
    environment = var.environment
    managed_by  = "terraform"
  })
}
