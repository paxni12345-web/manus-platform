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

variable "account_id" {
  description = "AWS account ID for ARN references"
  type        = string
  default     = "123456789012"
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "account_id must be a 12-digit AWS account ID."
  }
}
