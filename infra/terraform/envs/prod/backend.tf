terraform {
  required_version = ">= 1.6.0"
  backend "s3" {
    bucket         = "iris-tfstate-prod"
    key            = "platform/prod/terraform.tfstate"
    region         = "ap-southeast-1"
    dynamodb_table = "iris-tfstate-lock-prod"
    encrypt        = true
  }
}
