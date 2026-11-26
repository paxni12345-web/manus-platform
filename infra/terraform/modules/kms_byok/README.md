# Terraform Module `kms_byok`

> Terraform module kms_byok README.md

## Usage

```hcl
module "kms_byok" {
  source      = "../../modules/kms_byok"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
