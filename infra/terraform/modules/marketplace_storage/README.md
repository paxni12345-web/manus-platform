# Terraform Module `marketplace_storage`

> Terraform module marketplace_storage README.md

## Usage

```hcl
module "marketplace_storage" {
  source      = "../../modules/marketplace_storage"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
