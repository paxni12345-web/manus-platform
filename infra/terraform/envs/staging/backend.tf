terraform {
  required_version = ">= 1.6.0"
  backend "s3" {
    bucket         = "iris-tfstate-staging"
    key            = "platform/staging/terraform.tfstate"
    region         = "ap-southeast-1"
    dynamodb_table = "iris-tfstate-lock-staging"
    encrypt        = true
  }
}
