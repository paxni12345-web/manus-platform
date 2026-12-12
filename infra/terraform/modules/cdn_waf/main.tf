# Module cdn_waf: resources: CDN + WAF (rate rules, managed rule sets) หน้า web/api

terraform {
  required_version = ">= 1.6.0"
}

locals {
  cdn_waf_name = "${var.name_prefix}-${var.environment}-cdn_waf"
  cdn_waf_tags = merge(var.tags, {
    module      = "cdn_waf"
    environment = var.environment
    managed_by  = "terraform"
  })
}
