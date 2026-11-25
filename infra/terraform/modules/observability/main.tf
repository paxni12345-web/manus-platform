# Module observability: resources: Prometheus/Grafana/Loki (หรือ managed) + alert routes + retention

locals {
  observability_name = "${var.name_prefix}-${var.environment}-observability"
  observability_tags = merge(var.tags, {
    module      = "observability"
    environment = var.environment
    managed_by  = "terraform"
  })
}
