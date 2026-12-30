# ADR-002: Multi-Cloud Terraform Modules (Azure + AWS)

- **Status:** Accepted
- **Date:** 2026-12-30

## Context
Modern enterprise cloud engineering teams operate across both Microsoft Azure and AWS, requiring consistent tagging, observability, and least-privilege identity patterns.

## Decision
Provide symmetric, reusable Terraform modules under `infra/terraform/modules/`:
- `azure-cloudpulse`: Azure Container Apps + Key Vault (RBAC) + System-Assigned Managed Identity + Log Analytics.
- `aws-cloudpulse`: AWS ECS Fargate + IAM Task Execution Role + CloudWatch Logs + Container Insights.

Both modules enforce identical FinOps tag keys (`project`, `environment`, `owner`, `cost_center`, `managed_by`) and are validated automatically on every push via GitHub Actions (`terraform fmt -check` and `terraform validate`).

## Consequences
- **Positive:** Demonstrates portable IaC conventions across both hyperscalers while keeping cloud-specific primitives idiomatic.
