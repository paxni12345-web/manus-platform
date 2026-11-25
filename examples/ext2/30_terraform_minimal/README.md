# Example `30_terraform_minimal` — ตัวอย่าง Terraform ขั้นต่ำ

Demonstrates ตัวอย่าง Terraform ขั้นต่ำ using `IRIS_API_BASE` and `IRIS_API_KEY` from environment variables.

## Prerequisites

```bash
export IRIS_API_BASE="https://api.iris.example.com"
export IRIS_API_KEY="your-api-key"
```

## Notes

- Never commit API secrets to source control.
- Cost depends on model tier and enabled tools under per-task Cost Guard.
