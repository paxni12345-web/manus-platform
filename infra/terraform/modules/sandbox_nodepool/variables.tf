variable "environment" {
  description = "Deployment environment name for module sandbox_nodepool"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "name_prefix" {
  description = "Resource naming prefix (inputs: cluster, instance types, min/max (มี description/type/validation ทุกตัว, ไม่มี default ที่เป็น secret))"
  type        = string
  default     = "iris"
  validation {
    condition     = length(var.name_prefix) >= 2 && length(var.name_prefix) <= 32
    error_message = "name_prefix must be between 2 and 32 characters."
  }
}

variable "tags" {
  description = "Common resource tags"
  type        = map(string)
  default     = {}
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

variable "region" {
  description = "AWS region for ARN references"
  type        = string
  default     = "ap-southeast-1"
  validation {
    condition     = length(var.region) > 0
    error_message = "region must be non-empty."
  }
}
