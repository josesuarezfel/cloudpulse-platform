# Changelog

All notable changes to **CloudPulse Platform** are documented in this file.

## [1.1.0] - 2026-12-30

### Added
- **Pluggable Cloud Connectors** (`cloudpulse/connectors/`): `CloudConnector` interface, `ConnectorRegistry`, `AzureConnector`, and `AWSConnector` with live/demo mode detection and `POST /api/tenants/{id}/sync`.
- **Alerting & Webhook Dispatcher** (`cloudpulse/engines/alerts.py`): Automatic alert evaluation for critical compliance findings, Terraform drift, budget breaches (`>= 85%`), and FinOps Z-score anomalies, with Microsoft Teams, Slack, and generic JSON webhook delivery plus `POST /api/alerts/{id}/ack`.
- **Executive Report Exports** (`cloudpulse/engines/exports.py`): RFC-4180 CSV exports (`compliance.csv`, `finops.csv`) and printable HTML executive governance report (`report.html`).
- **Web Console Upgrades:** Alerts Center tab, Webhook manager, live search & severity filters, Light/Dark theme toggle, and 1-click Cloud Sync & Report Export buttons.
- **Terraform Multi-Cloud Environments & Security CI:** Complete `dev` and `prod` stacks (`infra/terraform/environments/`) and Checkov static IaC security scanning in GitHub Actions.
- **Observability Stack:** Prometheus alert rules (`alerts.yml`) and Grafana dashboard JSON (`grafana-dashboard.json`) integrated into `docker-compose.yml`.
- **Documentation & Testing:** Expanded suite to 43 unit & live HTTP integration tests, added `docs/openapi.yaml`, `CONTRIBUTING.md`, `CHANGELOG.md`, and ADRs 004 & 005.

## [1.0.0] - 2026-12-30

### Added
- Initial release of CloudPulse Platform: multi-tenant SQLite WAL backend, PBKDF2/JWT RBAC auth, Policy-as-Code compliance engine, FinOps Z-score anomaly & right-sizing engine, Terraform drift detector, Multi-AZ SLA calculator, Prometheus `/metrics`, Azure & AWS Terraform modules, Kubernetes manifests, and initial 17-test suite.
