variable "environment" {
  description = "Deployment environment name for module marketplace_storage"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "name_prefix" {
  description = "Resource naming prefix (Terraform module marketplace_storage variables.tf)"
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
