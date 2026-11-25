variable "name_prefix" {
  description = "Cluster and platform prefix for staging"
  type        = string
  default     = "iris"
}

variable "region" {
  description = "Primary cloud region"
  type        = string
  default     = "ap-southeast-1"
}
