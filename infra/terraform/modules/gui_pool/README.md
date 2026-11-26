# Terraform Module `gui_pool`

> Terraform module gui_pool README.md

## Usage

```hcl
module "gui_pool" {
  source      = "../../modules/gui_pool"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
