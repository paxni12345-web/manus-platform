terraform {
  required_version = ">= 1.6.0"
}

variable "iris_environment" {
  type    = string
  default = "staging"
}

output "iris_summary" {
  value = "Iris minimal deployment target: ${var.iris_environment}"
}
