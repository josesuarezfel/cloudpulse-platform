# Deployment Guide

## 1. Local Development (Python 3.12+)
```bash
python3 -m cloudpulse serve --host 127.0.0.1 --port 8080
```
Environment variables:
- `CLOUDPULSE_HOST` (default `0.0.0.0`)
- `CLOUDPULSE_PORT` (default `8080`)
- `CLOUDPULSE_DB_PATH` (default `./data/cloudpulse.db`)
- `CLOUDPULSE_JWT_SECRET` (set a strong random secret in production)
- `CLOUDPULSE_ENV` (`dev`, `staging`, `production`)

## 2. Docker Compose (with Prometheus + Alert Rules + Grafana)
```bash
export CLOUDPULSE_JWT_SECRET="$(openssl rand -hex 32)"
docker compose up -d --build
```
- Web Console &amp; API: `http://localhost:8080`
- Prometheus UI &amp; Alert Rules: `http://localhost:9090` (scrapes `cloudpulse:8080/metrics` every 15s and loads `infra/observability/alerts.yml`)
- Grafana UI: `http://localhost:3000` (dashboard JSON pre-mounted from `infra/observability/grafana-dashboard.json`)

## 3. Multi-Cloud Terraform Environments (`dev` &amp; `prod`)
Complete multi-cloud root stacks combining both `azure-cloudpulse` and `aws-cloudpulse` are provided under `infra/terraform/environments/dev` and `infra/terraform/environments/prod`:
```bash
cd infra/terraform/environments/dev
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
```

## 3. Azure Deployment (Terraform + Container Apps)
Use the reusable module at `infra/terraform/modules/azure-cloudpulse`:
```hcl
module "cloudpulse_azure" {
  source          = "./infra/terraform/modules/azure-cloudpulse"
  environment     = "prod"
  location        = "spaincentral"
  unique_suffix   = "prod01"
  container_image = "ghcr.io/josesuarezfel/cloudpulse-platform:latest"
  min_replicas    = 2
  max_replicas    = 6
}
```

## 4. AWS Deployment (Terraform + ECS Fargate)
Use the reusable module at `infra/terraform/modules/aws-cloudpulse`:
```hcl
module "cloudpulse_aws" {
  source          = "./infra/terraform/modules/aws-cloudpulse"
  environment     = "prod"
  region          = "eu-west-1"
  container_image = "ghcr.io/josesuarezfel/cloudpulse-platform:latest"
}
```

## 5. Kubernetes Deployment
Create the JWT secret and apply the stack manifest:
```bash
kubectl create namespace cloudpulse
kubectl -n cloudpulse create secret generic cloudpulse-secrets \
  --from-literal=jwt-secret="$(openssl rand -hex 32)"
kubectl apply -f infra/k8s/cloudpulse-stack.yaml
```
