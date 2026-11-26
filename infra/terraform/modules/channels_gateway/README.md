# Terraform Module `channels_gateway`

> Terraform module channels_gateway README.md

## Usage

```hcl
module "channels_gateway" {
  source      = "../../modules/channels_gateway"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
