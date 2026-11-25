# Module dns_tls: resources: DNS zone, records, ใบรับรอง TLS อัตโนมัติ

locals {
  dns_tls_name = "${var.name_prefix}-${var.environment}-dns_tls"
  dns_tls_tags = merge(var.tags, {
    module      = "dns_tls"
    environment = var.environment
    managed_by  = "terraform"
  })
}
