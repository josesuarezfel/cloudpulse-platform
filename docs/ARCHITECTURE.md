# System Architecture

CloudPulse Platform is structured as a cleanly layered, modular Python application with strict separation between transport (HTTP/CLI), authentication/RBAC, pure domain engines, and persistence.

## Layered Component Design

```mermaid
flowchart LR
    subgraph Presentation["Presentation Layer"]
        SPA["Web Console (web/)"]
        CLI["CLI Runner (__main__.py)"]
    end

    subgraph Transport["API &amp; Security Layer"]
        HTTP["ThreadingHTTPServer (server.py)"]
        JWT["JWT + RBAC (auth.py)"]
        MET["Prometheus Telemetry (metrics.py)"]
    end

    subgraph Domain["Pure Domain Engines (engines/)"]
        COMP["compliance.py"]
        FIN["finops.py"]
        DRIFT["drift.py"]
        SLA["sla.py"]
    end

    subgraph Persistence["Data Layer"]
        DB["Database Repository (db.py)"]
        SQLITE[("SQLite WAL")]
    end

    SPA --> HTTP
    CLI --> Domain
    CLI --> DB
    HTTP --> JWT
    HTTP --> MET
    HTTP --> Domain
    HTTP --> DB
    DB --> SQLITE
```

## Key Architectural Principles

1. **Pure Domain Engines:** `compliance.py`, `finops.py`, `drift.py`, and `sla.py` have zero database or HTTP coupling. They accept plain Python dicts/lists and return deterministic JSON-serializable reports, making them fast to test and easy to reuse from HTTP routes, CLI commands, or serverless functions.
2. **Thread-Safe SQLite with WAL Mode:** Write-Ahead Logging (`PRAGMA journal_mode = WAL`) enables concurrent readers alongside writers with foreign-key enforcement (`PRAGMA foreign_keys = ON`) and transactional context managers.
3. **Built-In Observability:** Every HTTP request, compliance audit, and drift scan updates thread-safe counters exported in standard Prometheus text format (`0.0.4`) at `GET /metrics`.
4. **Multi-Tenant Data Isolation:** Tenants (`azure-eu-prod`, `aws-eu-platform`) own isolated resources, daily cost records, and persisted audit run history via foreign keys with `ON DELETE CASCADE`.

## Request Lifecycle (Authenticated Write)

```mermaid
sequenceDiagram
    participant Client
    participant Server as CloudPulseHandler
    participant Auth as auth.py (JWT/RBAC)
    participant Engine as compliance.py
    participant DB as SQLite (db.py)

    Client->>Server: POST /api/tenants/azure-eu-prod/audit (Bearer JWT)
    Server->>Auth: verify_jwt() + has_permission(role, "audit")
    Auth-->>Server: Valid claims (role=operator)
    Server->>DB: list_resources("azure-eu-prod")
    DB-->>Server: Resource inventory
    Server->>Engine: evaluate_tenant_compliance(resources)
    Engine-->>Server: Compliance report + severity breakdown
    Server->>DB: save_audit_run() + log_activity()
    Server-->>Client: 201 Created (audit_id + report JSON)
```

## Database Schema Overview

- `users`: Salted PBKDF2-SHA256 credentials and RBAC role (`admin`, `operator`, `viewer`).
- `tenants`: Multi-cloud accounts with provider (`azure`, `aws`, `multi`), region, and monthly EUR budget.
- `resources`: Live cloud inventory attributes (`sku`, `monthly_cost_eur`, `cpu_avg_pct`, `https_only`, `public_access`, `rbac_enabled`, `backup_enabled`), FinOps `tags_json`, and Terraform `desired_state_json`.
- `cost_records`: Daily service-level spend time series (`UNIQUE(tenant_id, record_date, service)`).
- `audit_runs`: Persisted compliance snapshots with score, critical count, and full JSON report.
- `activity_logs`: Immutable audit trail of logins, compliance runs, and inventory changes.
