"""Live HTTP end-to-end integration tests for CloudPulse REST API, JWT Auth & RBAC."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from cloudpulse.config import AppConfig
from cloudpulse.server import create_server


class TestAPIIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cfg = AppConfig(
            host="127.0.0.1",
            port=0,
            db_path=Path(cls._tmp.name) / "test.db",
            jwt_secret="integration-test-secret",
            seed_on_empty=True,
        )
        cls.server = create_server(cfg)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmp.cleanup()

    def _req(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        token: Optional[str] = None,
    ) -> Tuple[int, Any]:
        headers: Dict[str, str] = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                ctype = resp.headers.get("Content-Type", "")
                return resp.status, json.loads(raw) if "application/json" in ctype else raw
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8")
            return err.code, json.loads(raw)

    def _login(self, username: str, password: str) -> str:
        status, data = self._req("POST", "/api/auth/login", {"username": username, "password": password})
        self.assertEqual(status, 200)
        return str(data["token"])

    def test_public_health_metrics_and_spa(self) -> None:
        st, health = self._req("GET", "/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(health["status"], "healthy")
        self.assertGreaterEqual(health["tenants"], 2)

        st_m, metrics = self._req("GET", "/metrics")
        self.assertEqual(st_m, 200)
        self.assertIn("cloudpulse_tenants_total", metrics)

        st_ui, html = self._req("GET", "/")
        self.assertEqual(st_ui, 200)
        self.assertIn("CloudPulse Platform", html)

    def test_auth_required_on_protected_routes(self) -> None:
        st, _ = self._req("GET", "/api/tenants")
        self.assertEqual(st, 401)

    def test_rbac_enforcement_across_viewer_operator_admin(self) -> None:
        viewer_tok = self._login("viewer", "viewer123")
        op_tok = self._login("operator", "ops123")
        admin_tok = self._login("admin", "admin123")

        # Viewer can read overview, but cannot run audits or write resources
        st_ov, ov = self._req("GET", "/api/tenants/azure-eu-prod/overview", token=viewer_tok)
        self.assertEqual(st_ov, 200)
        self.assertIn("compliance", ov)
        self.assertIn("finops", ov)
        self.assertIn("drift", ov)

        st_v_audit, _ = self._req("POST", "/api/tenants/azure-eu-prod/audit", {}, token=viewer_tok)
        self.assertEqual(st_v_audit, 403)

        # Operator can run compliance audit and create a resource, but cannot delete
        st_op_audit, audit = self._req("POST", "/api/tenants/azure-eu-prod/audit", {}, token=op_tok)
        self.assertEqual(st_op_audit, 201)
        self.assertGreater(audit["audit_id"], 0)

        st_create, created = self._req(
            "POST",
            "/api/tenants/azure-eu-prod/resources",
            {"name": "func-ci-test", "provider": "azure", "sku": "Y1", "monthly_cost_eur": 12.0},
            token=op_tok,
        )
        self.assertEqual(st_create, 201)
        res_id = created["resource"]["id"]

        st_op_del, _ = self._req("DELETE", f"/api/resources/{res_id}", token=op_tok)
        self.assertEqual(st_op_del, 403)

        # Admin can delete the created resource
        st_adm_del, deleted = self._req("DELETE", f"/api/resources/{res_id}", token=admin_tok)
        self.assertEqual(st_adm_del, 200)
        self.assertEqual(deleted["deleted"], res_id)

    def test_sla_calculator_endpoint(self) -> None:
        tok = self._login("viewer", "viewer123")
        st, res = self._req(
            "POST",
            "/api/sla/calculate",
            {"components": [{"name": "API", "availability_pct": 99.9, "replicas": 2}]},
            token=tok,
        )
        self.assertEqual(st, 200)
        self.assertAlmostEqual(res["composite_sla_pct"], 99.9999, places=4)


if __name__ == "__main__":
    unittest.main()
