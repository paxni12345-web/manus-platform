# Module backup: resources: นโยบายสำรอง cross-region (db snapshots, bucket replication) + ทดสอบกู้

terraform {
  required_version = ">= 1.6.0"
}

locals {
  backup_name = "${var.name_prefix}-${var.environment}-backup"
  backup_tags = merge(var.tags, {
    module      = "backup"
    environment = var.environment
    managed_by  = "terraform"
  })
}
