# REST API Reference

All protected endpoints require an `Authorization: Bearer <jwt_token>` header obtained from `POST /api/auth/login`.

## Public Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health probe (status, version, environment, tenant/resource counts) |
| `GET` | `/metrics` | Prometheus exposition metrics (`text/plain; version=0.0.4`) |
| `POST` | `/api/auth/login` | Authenticate with `{ "username", "password" }` and receive a signed HS256 JWT |

### Example: Login &amp; Capture Token
```bash
TOKEN=$(curl -sS -X POST http://localhost:8080/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")
```

---

## Authenticated Endpoints &amp; RBAC Matrix

| Method | Endpoint | Required Permission | Allowed Roles | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/auth/me` | `read` | All | Current user claims &amp; role |
| `GET` | `/api/connectors` | `read` | All | List registered Azure &amp; AWS connectors and active mode |
| `GET` | `/api/tenants` | `read` | All | List configured Azure &amp; AWS tenants |
| `GET` | `/api/tenants/{id}/overview` | `read` | All | Combined compliance, FinOps, drift, alerts, and audit summary |
| `GET` | `/api/tenants/{id}/resources` | `read` | All | List tenant cloud resources |
| `GET` | `/api/tenants/{id}/finops` | `read` | All | Cost trend, Z-score anomalies, budget status, right-sizing |
| `GET` | `/api/tenants/{id}/drift` | `read` | All | Terraform desired state vs live attribute diffs |
| `GET` | `/api/tenants/{id}/audits` | `read` | All | Persisted compliance audit history |
| `GET` | `/api/tenants/{id}/alerts` | `read` | All | List tenant operational alerts |
| `GET` | `/api/tenants/{id}/webhooks` | `read` | All | List tenant Teams/Slack/JSON notification webhooks |
| `GET` | `/api/tenants/{id}/export/compliance.csv` | `read` | All | Download RFC-4180 compliance report CSV |
| `GET` | `/api/tenants/{id}/export/finops.csv` | `read` | All | Download RFC-4180 FinOps spend &amp; anomaly CSV |
| `GET` | `/api/tenants/{id}/export/report.html` | `read` | All | Generate printable executive HTML report |
| `GET` | `/api/activity` | `read` | All | Recent user &amp; system activity log |
| `POST` | `/api/sla/calculate` | `read` | All | Composite series/parallel Multi-AZ SLA calculator |
| `POST` | `/api/tenants/{id}/audit` | `audit` | `operator`, `admin` | Execute and persist a compliance audit |
| `POST` | `/api/tenants/{id}/alerts/evaluate` | `audit` | `operator`, `admin` | Evaluate alerts &amp; dispatch to enabled webhooks |
| `POST` | `/api/alerts/{id}/ack` | `audit` | `operator`, `admin` | Acknowledge an operational alert |
| `POST` | `/api/tenants/{id}/sync` | `write_resources` | `operator`, `admin` | Sync resources &amp; costs via cloud connector |
| `POST` | `/api/tenants/{id}/resources` | `write_resources` | `operator`, `admin` | Create or update a cloud resource |
| `POST` | `/api/tenants/{id}/webhooks` | `write_resources` | `operator`, `admin` | Register a Teams, Slack, or JSON webhook |
| `DELETE` | `/api/resources/{id}` | `delete_resources` | `admin` | Permanently delete a cloud resource |
| `DELETE` | `/api/webhooks/{id}` | `delete_resources` | `admin` | Delete a notification webhook |

---

## Example Requests

### Run a Compliance Audit
```bash
curl -sS -X POST http://localhost:8080/api/tenants/azure-eu-prod/audit \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}'
```

### Calculate Composite Multi-AZ SLA
```bash
curl -sS -X POST http://localhost:8080/api/sla/calculate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "components": [
      {"name": "Azure Front Door", "availability_pct": 99.99, "replicas": 1},
      {"name": "Container App (2x AZ)", "availability_pct": 99.95, "replicas": 2},
      {"name": "Managed SQL", "availability_pct": 99.99, "replicas": 1}
    ]
  }'
```

### Error Format
All errors return JSON with an `error` field and standard HTTP status codes (`400`, `401`, `403`, `404`):
```json
{
  "error": "Role 'viewer' lacks permission 'audit'"
}
```
