# Module object_storage: resources: bucket artifacts/snapshots/exports (versioning, lifecycle, SSE-KMS, block public access, CORS สำหรับ presigned)

terraform {
  required_version = ">= 1.6.0"
}

locals {
  object_storage_name = "${var.name_prefix}-${var.environment}-object_storage"
  object_storage_tags = merge(var.tags, {
    module      = "object_storage"
    environment = var.environment
    managed_by  = "terraform"
  })
}
