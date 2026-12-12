# Module redis: resources: Redis managed (AOF, auth, TLS, failover)

terraform {
  required_version = ">= 1.6.0"
}

locals {
  redis_name = "${var.name_prefix}-${var.environment}-redis"
  redis_tags = merge(var.tags, {
    module      = "redis"
    environment = var.environment
    managed_by  = "terraform"
  })
}
