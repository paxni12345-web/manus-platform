# Module postgres: resources: Postgres managed (Multi-AZ, pgvector extension, backup 14 วัน, encryption, parameter group)

terraform {
  required_version = ">= 1.6.0"
}

locals {
  postgres_name = "${var.name_prefix}-${var.environment}-postgres"
  postgres_tags = merge(var.tags, {
    module      = "postgres"
    environment = var.environment
    managed_by  = "terraform"
  })
}
