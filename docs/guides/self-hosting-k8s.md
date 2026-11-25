# Self-Hosting on Kubernetes (Terraform + Helm)

This guide explains how to provision cloud infrastructure with Terraform (`infra/terraform`) and deploy the Manus platform services with Helm (`infra/helm`).

## 1. Architecture Overview

- **Terraform (`infra/terraform`)**: Provisions VPC/networking, managed Kubernetes cluster, PostgreSQL (with `pgvector`), Redis, object storage (S3/MinIO-compatible), and IAM roles.
  - Modules: `infra/terraform/modules/*`
  - Environments: `infra/terraform/envs/{dev,staging,prod}`
- **Helm (`infra/helm`)**:
  - `agent-platform`: Umbrella chart configuring `api`, `worker`, `web`, `admin`, `egress-proxy`, and `sandbox-operator`.
  - Individual service charts: `infra/helm/{api,worker,web,admin,egress-proxy,sandbox-operator}`.

## 2. Provision Infrastructure with Terraform

```bash
cd infra/terraform/envs/prod
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

Validate changes before opening a PR (also enforced by `.github/workflows/terraform-plan.yml`):

```bash
cd infra/terraform
terraform fmt -check -recursive
tflint --recursive --config "$(pwd)/.tflint.hcl"
```

## 3. Configure Cluster & Runtime Prerequisites

1. Fetch cluster credentials (`kubectl get nodes`).
2. Ensure the **gVisor (`runsc`) RuntimeClass** (`runtimeClassName: gvisor`) is installed on sandbox worker nodes.
3. Create the `manus` and `manus-sandboxes` namespaces and populate required secrets (`DATABASE_URL`, `REDIS_URL`, `JWT_SECRET`, `S3_*`, LLM API keys).

## 4. Deploy with Helm

```bash
# Lint and render templates locally
helm lint infra/helm/agent-platform -f infra/helm/agent-platform/values-prod.yaml --strict
helm template manus infra/helm/agent-platform -f infra/helm/agent-platform/values-prod.yaml > rendered.yaml

# Install or upgrade release
helm upgrade --install manus infra/helm/agent-platform \
  --namespace manus --create-namespace \
  -f infra/helm/agent-platform/values-prod.yaml
```

## 5. Post-Deploy Verification

1. Verify API readiness: `kubectl -n manus port-forward svc/api 8000:8000` then `curl -fsS http://localhost:8000/readyz`.
2. Confirm `sandbox-operator` is reconciling warm pool pods in `manus-sandboxes` (`kubectl -n manus-sandboxes get pods -l manus.ai/pool`).
3. Confirm `egress-proxy` is reachable and NetworkPolicies block RFC1918/metadata CIDRs from sandbox pods.
