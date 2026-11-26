# Terraform Module `mlops_training`

> Terraform module mlops_training README.md

## Usage

```hcl
module "mlops_training" {
  source      = "../../modules/mlops_training"
  environment = var.environment
  name_prefix = var.name_prefix
}
```

## Notes

- No plaintext secrets may be passed as variable defaults or emitted in outputs.
- Use secret ARNs or IAM IRSA bindings only.
