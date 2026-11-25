# Terraform Module `ci_oidc`

> วิธีใช้โมดูล + ตัวอย่าง + ข้อควรระวัง

## Usage

```hcl
module "ci_oidc" {
  source      = "../../modules/ci_oidc"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
