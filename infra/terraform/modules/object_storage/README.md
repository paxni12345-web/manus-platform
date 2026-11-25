# Terraform Module `object_storage`

> วิธีใช้โมดูล + ตัวอย่าง + ข้อควรระวัง

## Usage

```hcl
module "object_storage" {
  source      = "../../modules/object_storage"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
