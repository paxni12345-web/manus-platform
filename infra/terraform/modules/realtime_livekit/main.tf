# Module realtime_livekit: Terraform module realtime_livekit main.tf

terraform {
  required_version = ">= 1.6.0"
}

locals {
  realtime_livekit_name = "${var.name_prefix}-${var.environment}-realtime_livekit"
  realtime_livekit_tags = merge(var.tags, {
    module      = "realtime_livekit"
    environment = var.environment
    managed_by  = "terraform"
  })
}
