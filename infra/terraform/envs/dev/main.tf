# Environment composition for dev: ประกอบโมดูลสำหรับ dev (ขนาดเล็ก/กลาง/ใหญ่ตามสภาพแวดล้อม)

locals {
  env = "dev"
}

module "network" {
  source      = "../../modules/network"
  environment = local.env
  name_prefix = var.name_prefix
  region      = var.region
  account_id  = var.account_id
}

module "k8s_cluster" {
  source      = "../../modules/k8s_cluster"
  environment = local.env
  name_prefix = var.name_prefix
  region      = var.region
  account_id  = var.account_id
}

module "sandbox_nodepool" {
  source      = "../../modules/sandbox_nodepool"
  environment = local.env
  name_prefix = var.name_prefix
  region      = var.region
  account_id  = var.account_id
}
