"""SQLite persistence layer with WAL mode, schema migrations, and repository helpers."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'operator', 'viewer')),
    password_salt TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tenants (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    provider TEXT NOT NULL CHECK (provider IN ('azure', 'aws', 'multi')),
    region TEXT NOT NULL,
    monthly_budget_eur REAL NOT NULL DEFAULT 1000.0,
    owner_email TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resources (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    provider TEXT NOT NULL CHECK (provider IN ('azure', 'aws')),
    resource_type TEXT NOT NULL,
    region TEXT NOT NULL,
    environment TEXT NOT NULL,
    sku TEXT NOT NULL,
    monthly_cost_eur REAL NOT NULL DEFAULT 0.0,
    cpu_avg_pct REAL NOT NULL DEFAULT 35.0,
    https_only INTEGER NOT NULL DEFAULT 1,
    public_access INTEGER NOT NULL DEFAULT 0,
    rbac_enabled INTEGER NOT NULL DEFAULT 1,
    backup_enabled INTEGER NOT NULL DEFAULT 1,
    tags_json TEXT NOT NULL DEFAULT '{}',
    desired_state_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cost_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    record_date TEXT NOT NULL,
    service TEXT NOT NULL,
    amount_eur REAL NOT NULL,
    UNIQUE(tenant_id, record_date, service)
);

CREATE TABLE IF NOT EXISTS audit_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    triggered_by TEXT NOT NULL,
    total_resources INTEGER NOT NULL,
    compliant_resources INTEGER NOT NULL,
    compliance_score_pct REAL NOT NULL,
    critical_findings INTEGER NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    resource_id TEXT NOT NULL DEFAULT '',
    details TEXT NOT NULL DEFAULT '',
    acknowledged INTEGER NOT NULL DEFAULT 0,
    acknowledged_by TEXT NOT NULL DEFAULT '',
    acknowledged_at TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS webhooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    channel_type TEXT NOT NULL CHECK (channel_type IN ('teams', 'slack', 'json')),
    url TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_resources_tenant ON resources(tenant_id);
CREATE INDEX IF NOT EXISTS idx_costs_tenant_date ON cost_records(tenant_id, record_date);
CREATE INDEX IF NOT EXISTS idx_audits_tenant ON audit_runs(tenant_id, created_at);
CREATE INDEX IF NOT EXISTS idx_alerts_tenant ON alerts(tenant_id, acknowledged);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite database wrapper for CloudPulse."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.executescript(SCHEMA_SQL)

    # --- Users ---
    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None

    def count_users(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()
            return int(row["c"])

    def create_user(
        self,
        username: str,
        email: str,
        full_name: str,
        role: str,
        password_salt: str,
        password_hash: str,
    ) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (username, email, full_name, role, password_salt, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (username, email, full_name, role, password_salt, password_hash, utc_now()),
            )
            return int(cur.lastrowid)

    # --- Tenants ---
    def list_tenants(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM tenants ORDER BY name ASC").fetchall()
            return [dict(r) for r in rows]

    def get_tenant(self, tenant_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,)).fetchone()
            return dict(row) if row else None

    def upsert_tenant(self, tenant: Dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO tenants (id, name, provider, region, monthly_budget_eur, owner_email, created_at)
                VALUES (:id, :name, :provider, :region, :monthly_budget_eur, :owner_email, :created_at)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    provider = excluded.provider,
                    region = excluded.region,
                    monthly_budget_eur = excluded.monthly_budget_eur,
                    owner_email = excluded.owner_email
                """,
                {**tenant, "created_at": tenant.get("created_at") or utc_now()},
            )

    # --- Resources ---
    def list_resources(self, tenant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if tenant_id:
                rows = conn.execute(
                    "SELECT * FROM resources WHERE tenant_id = ? ORDER BY monthly_cost_eur DESC, name ASC",
                    (tenant_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM resources ORDER BY monthly_cost_eur DESC, name ASC"
                ).fetchall()
        return [self._hydrate_resource(dict(r)) for r in rows]

    def get_resource(self, resource_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM resources WHERE id = ?", (resource_id,)).fetchone()
            return self._hydrate_resource(dict(row)) if row else None

    def upsert_resource(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        payload = {
            "id": resource["id"],
            "tenant_id": resource["tenant_id"],
            "name": resource["name"],
            "provider": resource["provider"],
            "resource_type": resource["resource_type"],
            "region": resource["region"],
            "environment": resource.get("environment", "dev"),
            "sku": resource.get("sku", "Standard"),
            "monthly_cost_eur": float(resource.get("monthly_cost_eur", 0.0)),
            "cpu_avg_pct": float(resource.get("cpu_avg_pct", 35.0)),
            "https_only": 1 if resource.get("https_only", True) else 0,
            "public_access": 1 if resource.get("public_access", False) else 0,
            "rbac_enabled": 1 if resource.get("rbac_enabled", True) else 0,
            "backup_enabled": 1 if resource.get("backup_enabled", True) else 0,
            "tags_json": json.dumps(resource.get("tags", {})),
            "desired_state_json": json.dumps(resource.get("desired_state", {})),
            "updated_at": utc_now(),
        }
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO resources (
                    id, tenant_id, name, provider, resource_type, region, environment, sku,
                    monthly_cost_eur, cpu_avg_pct, https_only, public_access, rbac_enabled,
                    backup_enabled, tags_json, desired_state_json, updated_at
                ) VALUES (
                    :id, :tenant_id, :name, :provider, :resource_type, :region, :environment, :sku,
                    :monthly_cost_eur, :cpu_avg_pct, :https_only, :public_access, :rbac_enabled,
                    :backup_enabled, :tags_json, :desired_state_json, :updated_at
                )
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    provider = excluded.provider,
                    resource_type = excluded.resource_type,
                    region = excluded.region,
                    environment = excluded.environment,
                    sku = excluded.sku,
                    monthly_cost_eur = excluded.monthly_cost_eur,
                    cpu_avg_pct = excluded.cpu_avg_pct,
                    https_only = excluded.https_only,
                    public_access = excluded.public_access,
                    rbac_enabled = excluded.rbac_enabled,
                    backup_enabled = excluded.backup_enabled,
                    tags_json = excluded.tags_json,
                    desired_state_json = excluded.desired_state_json,
                    updated_at = excluded.updated_at
                """,
                payload,
            )
        return self.get_resource(payload["id"]) or {}

    def delete_resource(self, resource_id: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM resources WHERE id = ?", (resource_id,))
            return cur.rowcount > 0

    @staticmethod
    def _hydrate_resource(row: Dict[str, Any]) -> Dict[str, Any]:
        row["https_only"] = bool(row["https_only"])
        row["public_access"] = bool(row["public_access"])
        row["rbac_enabled"] = bool(row["rbac_enabled"])
        row["backup_enabled"] = bool(row["backup_enabled"])
        row["tags"] = json.loads(row.pop("tags_json", "{}"))
        row["desired_state"] = json.loads(row.pop("desired_state_json", "{}"))
        return row

    # --- Cost Records ---
    def list_cost_records(self, tenant_id: str) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT record_date, service, amount_eur FROM cost_records WHERE tenant_id = ? ORDER BY record_date ASC",
                (tenant_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_cost_record(self, tenant_id: str, record_date: str, service: str, amount_eur: float) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO cost_records (tenant_id, record_date, service, amount_eur)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(tenant_id, record_date, service) DO UPDATE SET amount_eur = excluded.amount_eur
                """,
                (tenant_id, record_date, service, float(amount_eur)),
            )

    # --- Audit Runs & Activity Logs ---
    def save_audit_run(
        self,
        tenant_id: str,
        triggered_by: str,
        total_resources: int,
        compliant_resources: int,
        compliance_score_pct: float,
        critical_findings: int,
        report: Dict[str, Any],
    ) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO audit_runs (
                    tenant_id, triggered_by, total_resources, compliant_resources,
                    compliance_score_pct, critical_findings, report_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tenant_id,
                    triggered_by,
                    total_resources,
                    compliant_resources,
                    compliance_score_pct,
                    critical_findings,
                    json.dumps(report),
                    utc_now(),
                ),
            )
            return int(cur.lastrowid)

    def list_audit_runs(self, tenant_id: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if tenant_id:
                rows = conn.execute(
                    """
                    SELECT id, tenant_id, triggered_by, total_resources, compliant_resources,
                           compliance_score_pct, critical_findings, created_at
                    FROM audit_runs WHERE tenant_id = ? ORDER BY id DESC LIMIT ?
                    """,
                    (tenant_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, tenant_id, triggered_by, total_resources, compliant_resources,
                           compliance_score_pct, critical_findings, created_at
                    FROM audit_runs ORDER BY id DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def log_activity(self, actor: str, action: str, target: str, details: str = "") -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO activity_logs (actor, action, target, details, created_at) VALUES (?, ?, ?, ?, ?)",
                (actor, action, target, details, utc_now()),
            )

    def list_activity_logs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, actor, action, target, details, created_at FROM activity_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Alerts ---
    def create_alert(self, alert: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO alerts (tenant_id, category, severity, title, resource_id, details, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert["tenant_id"],
                    alert["category"],
                    alert["severity"],
                    alert["title"],
                    alert.get("resource_id", ""),
                    alert.get("details", ""),
                    utc_now(),
                ),
            )
            return int(cur.lastrowid)

    def list_alerts(self, tenant_id: str, include_acknowledged: bool = True) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if include_acknowledged:
                rows = conn.execute(
                    "SELECT * FROM alerts WHERE tenant_id = ? ORDER BY acknowledged ASC, id DESC LIMIT 100",
                    (tenant_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM alerts WHERE tenant_id = ? AND acknowledged = 0 ORDER BY id DESC LIMIT 100",
                    (tenant_id,),
                ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["acknowledged"] = bool(item["acknowledged"])
            out.append(item)
        return out

    def acknowledge_alert(self, alert_id: int, actor: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE alerts
                SET acknowledged = 1, acknowledged_by = ?, acknowledged_at = ?
                WHERE id = ?
                """,
                (actor, utc_now(), alert_id),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
            if not row:
                return None
            item = dict(row)
            item["acknowledged"] = bool(item["acknowledged"])
            return item

    # --- Webhooks ---
    def create_webhook(self, tenant_id: str, name: str, channel_type: str, url: str) -> Dict[str, Any]:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO webhooks (tenant_id, name, channel_type, url, enabled, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (tenant_id, name, channel_type, url, utc_now()),
            )
            row = conn.execute("SELECT * FROM webhooks WHERE id = ?", (int(cur.lastrowid),)).fetchone()
            item = dict(row)
            item["enabled"] = bool(item["enabled"])
            return item

    def list_webhooks(self, tenant_id: str) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM webhooks WHERE tenant_id = ? ORDER BY id DESC",
                (tenant_id,),
            ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["enabled"] = bool(item["enabled"])
            out.append(item)
        return out

    def delete_webhook(self, webhook_id: int) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM webhooks WHERE id = ?", (webhook_id,))
            return cur.rowcount > 0
