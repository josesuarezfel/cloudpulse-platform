"""Threaded HTTP/1.1 REST API & SPA Server for CloudPulse Platform."""

from __future__ import annotations

import json
import logging
import mimetypes
import re
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from cloudpulse import __version__
from cloudpulse.auth import create_jwt, has_permission, verify_jwt, verify_password
from cloudpulse.config import WEB_DIR, AppConfig
from cloudpulse.db import Database
from cloudpulse.engines.compliance import evaluate_tenant_compliance
from cloudpulse.engines.drift import detect_drift
from cloudpulse.engines.finops import analyze_finops
from cloudpulse.engines.sla import calculate_composite_sla
from cloudpulse.metrics import MetricsRegistry
from cloudpulse.seed import seed_database

logger = logging.getLogger("cloudpulse.server")


class CloudPulseServer(ThreadingHTTPServer):
    """HTTP server holding shared config, database, and metrics registry."""

    allow_reuse_address = True

    def __init__(self, config: AppConfig, db: Database, metrics: MetricsRegistry) -> None:
        self.config = config
        self.db = db
        self.metrics = metrics
        super().__init__((config.host, config.port), CloudPulseHandler)


class CloudPulseHandler(BaseHTTPRequestHandler):
    server: CloudPulseServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        logger.info("%s - %s", self.address_string(), format % args)

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")

    def _send_json(self, status: int, payload: Any, route_label: str = "api") -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_security_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
        self.server.metrics.record_http(self.command, route_label, status)

    def _send_text(self, status: int, body: str, content_type: str, route_label: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(status)
        self._send_security_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
        self.server.metrics.record_http(self.command, route_label, status)

    def _read_json_body(self) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}, None
        if length > 2 * 1024 * 1024:
            return None, "Payload too large"
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                return None, "JSON body must be an object"
            return data, None
        except Exception:
            return None, "Invalid JSON payload"

    def _authenticate(self) -> Optional[Dict[str, Any]]:
        auth_header = self.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None
        token = auth_header[7:].strip()
        return verify_jwt(token, self.server.config.jwt_secret)

    def _require_auth(self, permission: str = "read", route_label: str = "api") -> Optional[Dict[str, Any]]:
        claims = self._authenticate()
        if not claims:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Authentication required"}, route_label)
            return None
        if not has_permission(str(claims.get("role", "")), permission):
            self._send_json(
                HTTPStatus.FORBIDDEN,
                {"error": f"Role '{claims.get('role')}' lacks permission '{permission}'"},
                route_label,
            )
            return None
        return claims

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (WEB_DIR / clean).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"}, "static")
            return
        mime, _ = mimetypes.guess_type(str(target))
        raw = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self._send_security_headers()
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
        self.server.metrics.record_http("GET", "static", HTTPStatus.OK)

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path == "/" or path == "/index.html":
            self._serve_static("index.html")
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/"):])
            return

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "healthy",
                    "service": "cloudpulse-platform",
                    "version": __version__,
                    "environment": self.server.config.environment,
                    "tenants": len(self.server.db.list_tenants()),
                    "resources": len(self.server.db.list_resources()),
                },
                "/api/health",
            )
            return

        if path == "/metrics":
            self.server.metrics.set_gauge("cloudpulse_tenants_total", len(self.server.db.list_tenants()))
            self.server.metrics.set_gauge("cloudpulse_resources_total", len(self.server.db.list_resources()))
            self._send_text(
                HTTPStatus.OK,
                self.server.metrics.render_prometheus(),
                "text/plain; version=0.0.4; charset=utf-8",
                "/metrics",
            )
            return

        if path == "/api/auth/me":
            claims = self._require_auth("read", "/api/auth/me")
            if not claims:
                return
            self._send_json(HTTPStatus.OK, {"user": claims}, "/api/auth/me")
            return

        if path == "/api/tenants":
            if not self._require_auth("read", "/api/tenants"):
                return
            self._send_json(HTTPStatus.OK, {"tenants": self.server.db.list_tenants()}, "/api/tenants")
            return

        if path == "/api/activity":
            if not self._require_auth("read", "/api/activity"):
                return
            self._send_json(HTTPStatus.OK, {"logs": self.server.db.list_activity_logs(25)}, "/api/activity")
            return

        # Tenant-scoped GET routes
        m = re.match(r"^/api/tenants/([^/]+)/(overview|resources|finops|drift|audits)$", path)
        if m:
            tenant_id, action = m.group(1), m.group(2)
            route_label = f"/api/tenants/:id/{action}"
            if not self._require_auth("read", route_label):
                return
            tenant = self.server.db.get_tenant(tenant_id)
            if not tenant:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Tenant '{tenant_id}' not found"}, route_label)
                return

            resources = self.server.db.list_resources(tenant_id)
            if action == "resources":
                self._send_json(HTTPStatus.OK, {"resources": resources}, route_label)
                return
            if action == "finops":
                costs = self.server.db.list_cost_records(tenant_id)
                self._send_json(HTTPStatus.OK, analyze_finops(tenant, resources, costs), route_label)
                return
            if action == "drift":
                self.server.metrics.inc_drift_scans()
                self._send_json(HTTPStatus.OK, detect_drift(resources), route_label)
                return
            if action == "audits":
                self._send_json(HTTPStatus.OK, {"audits": self.server.db.list_audit_runs(tenant_id, 15)}, route_label)
                return
            if action == "overview":
                costs = self.server.db.list_cost_records(tenant_id)
                compliance = evaluate_tenant_compliance(resources)
                finops = analyze_finops(tenant, resources, costs)
                drift = detect_drift(resources)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "tenant": tenant,
                        "compliance": compliance,
                        "finops": finops,
                        "drift": drift,
                        "recent_audits": self.server.db.list_audit_runs(tenant_id, 5),
                        "activity": self.server.db.list_activity_logs(10),
                    },
                    route_label,
                )
                return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"}, "unknown")

    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/auth/login":
            body, err = self._read_json_body()
            if err or body is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Invalid body"}, "/api/auth/login")
                return
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
            user = self.server.db.get_user_by_username(username)
            if not user or not verify_password(password, user["password_salt"], user["password_hash"]):
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Invalid username or password"}, "/api/auth/login")
                return
            claims = {
                "sub": user["username"],
                "email": user["email"],
                "full_name": user["full_name"],
                "role": user["role"],
            }
            token = create_jwt(claims, self.server.config.jwt_secret, self.server.config.jwt_ttl_seconds)
            self.server.db.log_activity(user["username"], "login", "auth", f"Role: {user['role']}")
            self._send_json(HTTPStatus.OK, {"token": token, "user": claims}, "/api/auth/login")
            return

        if path == "/api/sla/calculate":
            if not self._require_auth("read", "/api/sla/calculate"):
                return
            body, err = self._read_json_body()
            if err or body is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Invalid body"}, "/api/sla/calculate")
                return
            try:
                result = calculate_composite_sla(body.get("components", []))
                self._send_json(HTTPStatus.OK, result, "/api/sla/calculate")
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)}, "/api/sla/calculate")
            return

        # POST /api/tenants/{tenant_id}/audit
        m_audit = re.match(r"^/api/tenants/([^/]+)/audit$", path)
        if m_audit:
            tenant_id = m_audit.group(1)
            claims = self._require_auth("audit", "/api/tenants/:id/audit")
            if not claims:
                return
            tenant = self.server.db.get_tenant(tenant_id)
            if not tenant:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Tenant not found"}, "/api/tenants/:id/audit")
                return
            resources = self.server.db.list_resources(tenant_id)
            report = evaluate_tenant_compliance(resources)
            audit_id = self.server.db.save_audit_run(
                tenant_id=tenant_id,
                triggered_by=str(claims["sub"]),
                total_resources=report["total_resources"],
                compliant_resources=report["compliant_resources"],
                compliance_score_pct=report["compliance_score_pct"],
                critical_findings=report["severity_counts"]["critical"],
                report=report,
            )
            self.server.metrics.inc_audits()
            self.server.db.log_activity(
                str(claims["sub"]),
                "compliance_audit",
                tenant_id,
                f"Score: {report['compliance_score_pct']}% ({report['severity_counts']['critical']} critical)",
            )
            self._send_json(HTTPStatus.CREATED, {"audit_id": audit_id, **report}, "/api/tenants/:id/audit")
            return

        # POST /api/tenants/{tenant_id}/resources
        m_res = re.match(r"^/api/tenants/([^/]+)/resources$", path)
        if m_res:
            tenant_id = m_res.group(1)
            claims = self._require_auth("write_resources", "/api/tenants/:id/resources")
            if not claims:
                return
            tenant = self.server.db.get_tenant(tenant_id)
            if not tenant:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Tenant not found"}, "/api/tenants/:id/resources")
                return
            body, err = self._read_json_body()
            if err or body is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "Invalid body"}, "/api/tenants/:id/resources")
                return
            name = str(body.get("name", "")).strip()
            provider = str(body.get("provider", tenant["provider"])).strip().lower()
            if not name or provider not in ("azure", "aws"):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Valid 'name' and provider ('azure' or 'aws') are required"},
                    "/api/tenants/:id/resources",
                )
                return

            res_id = str(body.get("id") or f"{provider[:2]}-{uuid.uuid4().hex[:8]}")
            saved = self.server.db.upsert_resource(
                {
                    "id": res_id,
                    "tenant_id": tenant_id,
                    "name": name,
                    "provider": provider,
                    "resource_type": str(body.get("resource_type", "Microsoft.Web/sites")),
                    "region": str(body.get("region", tenant["region"])),
                    "environment": str(body.get("environment", "dev")),
                    "sku": str(body.get("sku", "Standard")),
                    "monthly_cost_eur": float(body.get("monthly_cost_eur", 0.0)),
                    "cpu_avg_pct": float(body.get("cpu_avg_pct", 35.0)),
                    "https_only": bool(body.get("https_only", True)),
                    "public_access": bool(body.get("public_access", False)),
                    "rbac_enabled": bool(body.get("rbac_enabled", True)),
                    "backup_enabled": bool(body.get("backup_enabled", True)),
                    "tags": body.get("tags") if isinstance(body.get("tags"), dict) else {},
                    "desired_state": body.get("desired_state") if isinstance(body.get("desired_state"), dict) else {},
                }
            )
            self.server.db.log_activity(str(claims["sub"]), "upsert_resource", res_id, f"Tenant: {tenant_id}")
            self._send_json(HTTPStatus.CREATED, {"resource": saved}, "/api/tenants/:id/resources")
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"}, "unknown")

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path
        m = re.match(r"^/api/resources/([^/]+)$", path)
        if m:
            res_id = m.group(1)
            claims = self._require_auth("delete_resources", "/api/resources/:id")
            if not claims:
                return
            deleted = self.server.db.delete_resource(res_id)
            if not deleted:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Resource not found"}, "/api/resources/:id")
                return
            self.server.db.log_activity(str(claims["sub"]), "delete_resource", res_id, "")
            self._send_json(HTTPStatus.OK, {"deleted": res_id}, "/api/resources/:id")
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"}, "unknown")


def create_server(config: Optional[AppConfig] = None) -> CloudPulseServer:
    cfg = config or AppConfig.from_env()
    db = Database(cfg.db_path)
    if cfg.seed_on_empty:
        seed_database(db)
    metrics = MetricsRegistry()
    return CloudPulseServer(cfg, db, metrics)
