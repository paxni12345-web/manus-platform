# Iris Terraform Infrastructure

ลำดับ apply, การจัดการ state, ราคาโดยประมาณต่อ env, วิธี destroy อย่างปลอดภัย

1. Apply `network` -> `iam` -> `k8s_cluster` -> `postgres`/`redis` -> `observability`.
