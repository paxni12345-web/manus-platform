# Terraform Module `siem_bridge`

> Terraform module siem_bridge README.md

## Usage

```hcl
module "siem_bridge" {
  source      = "../../modules/siem_bridge"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
