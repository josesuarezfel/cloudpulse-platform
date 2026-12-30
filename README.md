<div align="center">

# CloudPulse Platform

**Multi-Cloud Governance, FinOps Intelligence, Terraform Drift Detection &amp; Multi-AZ SLA Platform**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-Azure_+_AWS-7B42BC?style=for-the-badge&logo=terraform&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Non--Root_Container-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-HPA_+_Probes-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-/metrics-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-CI/CD-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)

</div>

---

## Overview

**CloudPulse Platform** is a full-stack Cloud Operations, Governance, and FinOps control plane designed for multi-tenant **Microsoft Azure** and **AWS** environments. It ships with a zero-dependency Python 3.12 backend + SQLite WAL persistence, a modern interactive single-page web console, Prometheus observability, multi-cloud Terraform modules, Kubernetes manifests, and automated GitHub Actions CI/CD.

### Core Capabilities

| Capability | Description |
| :--- | :--- |
| **Policy-as-Code Compliance** | Evaluates 7 security, FinOps, reliability, and IaC rules (`FINOPS-001/002`, `SEC-001/002/003`, `REL-001`, `IAC-001`) with severity scoring and remediation guidance |
| **FinOps Cost Intelligence** | Tracks 21-day multi-service spend, projects monthly budget burn, detects Z-score (`z >= 2.0`) spend spikes, and calculates right-sizing savings |
| **Terraform Drift Detection** | Compares live cloud resource attributes against declared Terraform desired state (`in_sync`, `drifted`, `unmanaged`) with import/remediation hints |
| **Multi-AZ SLA Calculator** | Computes composite series + parallel Multi-AZ availability and monthly/annual error budgets in minutes and hours |
| **JWT Auth &amp; RBAC** | PBKDF2-SHA256 salted password hashing, HMAC-SHA256 JWT tokens, and 3-tier role enforcement (`admin`, `operator`, `viewer`) |
| **Pluggable Cloud Connectors** | `AzureConnector` (Resource Graph / Entra / Intune / Cost) and `AWSConnector` (ECS / RDS / S3 / Cost Explorer) with live/demo mode |
| **Alerting &amp; Webhooks** | Automatic operational alerts with acknowledgement workflow and Microsoft Teams, Slack, and JSON webhook delivery |
| **Executive Report Exports** | 1-click RFC-4180 CSV (`compliance.csv`, `finops.csv`) and printable HTML executive governance reports (`report.html`) |
| **Observability &amp; Cloud IaC** | Built-in Prometheus `/metrics` + alert rules, Grafana dashboard JSON, non-root Docker, Kubernetes HPA, Azure + AWS Terraform `dev`/`prod` stacks, and Checkov CI |

---

## High-Level Architecture

```mermaid
flowchart TB
    USER["Browser Console / CLI / CI"] -->|HTTPS + Bearer JWT| API["CloudPulse REST API &amp; SPA Server"]
    PROM["Prometheus Scraper"] -->|GET /metrics| API

    subgraph Core["CloudPulse Core"]
        API --> AUTH["JWT + RBAC Guard"]
        API --> COMP["Policy-as-Code Engine"]
        API --> FIN["FinOps &amp; Anomaly Engine"]
        API --> DRIFT["Terraform Drift Engine"]
        API --> SLA["Composite SLA Engine"]
        API --> DB[("SQLite WAL Database")]
    end

    subgraph IaC["Multi-Cloud Deployment Targets"]
        AZ["Terraform: Azure Container Apps + Key Vault + Log Analytics"]
        AWS["Terraform: AWS ECS Fargate + CloudWatch + IAM"]
        K8S["Kubernetes: Deployment + Service + HPA"]
    end
```

---

## Quick Start (Zero Dependencies)

Clone and run locally in under 10 seconds with standard Python 3.12:

```bash
git clone https://github.com/josesuarezfel/cloudpulse-platform.git
cd cloudpulse-platform
python3 -m cloudpulse serve
```

Open **http://localhost:8080** in your browser and sign in with any of the pre-seeded RBAC accounts:

| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` | Read, Run Audits, Create/Update Resources, Delete Resources |
| **Operator** | `operator` | `ops123` | Read, Run Audits, Create/Update Resources |
| **Viewer** | `viewer` | `viewer123` | Read-Only Dashboards &amp; SLA Calculator |

### Docker Compose (App + Prometheus)

```bash
docker compose up -d --build
# App: http://localhost:8080
# Prometheus: http://localhost:9090
```

### CLI Automation Modes

```bash
# Run a compliance audit from CI/CD (exits non-zero if critical findings exist)
python3 -m cloudpulse audit --tenant azure-eu-prod

# Run a Terraform drift scan from CI/CD
python3 -m cloudpulse drift --tenant azure-eu-prod

# Run the full unit + live HTTP integration test suite (43 tests)
python3 -m unittest discover -s tests -v
```

---

## Documentation Index

- **[OpenAPI 3.1 Specification](docs/openapi.yaml):** Machine-readable REST API contract
- **[Architecture Deep Dive](docs/ARCHITECTURE.md):** Layered design, data model, request lifecycle, and telemetry architecture
- **[REST API Reference](docs/API_REFERENCE.md):** Every endpoint, RBAC rule, JSON schema, and `curl` example
- **[Security &amp; Threat Model](docs/SECURITY.md):** Password hashing, JWT signing, RBAC matrix, container &amp; cloud hardening
- **[FinOps &amp; Compliance Rules](docs/FINOPS_AND_COMPLIANCE.md):** Policy catalog, Z-score anomaly math, right-sizing, and SLA formulas
- **[Deployment Guide](docs/DEPLOYMENT_GUIDE.md):** Local, Docker Compose (Prometheus + Grafana), Azure/AWS Terraform `dev`/`prod`, and Kubernetes
- **[Contributing Guide](CONTRIBUTING.md)** &amp; **[Changelog](CHANGELOG.md)**
- **Architecture Decision Records (ADRs):**
  - [ADR-001: Zero-Dependency Python Core](docs/adr/001-zero-dependency-core.md)
  - [ADR-002: Multi-Cloud Terraform Modules](docs/adr/002-multi-cloud-terraform-modules.md)
  - [ADR-003: Stateless JWT &amp; RBAC Security](docs/adr/003-rbac-and-jwt-security.md)
  - [ADR-004: Alerting Engine &amp; Multi-Channel Webhooks](docs/adr/004-alerting-and-webhook-dispatch.md)
  - [ADR-005: Pluggable Cloud Connectors](docs/adr/005-pluggable-cloud-connectors.md)

---

## Author

Built by [Jose Suárez Felipe](https://josesuarezfel.github.io/) ([GitHub](https://github.com/josesuarezfel) | [LinkedIn](https://www.linkedin.com/in/jose-su%C3%A1rez-b346b9405)).
