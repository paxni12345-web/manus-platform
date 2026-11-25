variable "environment" {
  description = "Deployment environment name for module postgres"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "name_prefix" {
  description = "Resource naming prefix (inputs: network, size, storage, multi_az (มี description/type/validation ทุกตัว, ไม่มี default ที่เป็น secret))"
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
