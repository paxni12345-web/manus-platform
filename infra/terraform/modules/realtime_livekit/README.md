# Terraform Module `realtime_livekit`

> Terraform module realtime_livekit README.md

## Usage

```hcl
module "realtime_livekit" {
  source      = "../../modules/realtime_livekit"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
