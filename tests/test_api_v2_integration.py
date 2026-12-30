"""End-to-end HTTP integration tests for connectors, alerts, webhooks, exports, and error handling."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from cloudpulse.config import AppConfig
from cloudpulse.server import create_server


class _WebhookSink(HTTPServer):
    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []
        super().__init__(("127.0.0.1", 0), _WebhookSinkHandler)


class _WebhookSinkHandler(BaseHTTPRequestHandler):
    server: _WebhookSink  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length", "0"))
        self.server.events.append(json.loads(self.rfile.read(n).decode("utf-8")))
        self.send_response(200)
        self.end_headers()


class TestAPIv2Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cfg = AppConfig(
            host="127.0.0.1",
            port=0,
            db_path=Path(cls._tmp.name) / "test_v2.db",
            jwt_secret="integration-v2-secret",
            seed_on_empty=True,
        )
        cls.server = create_server(cfg)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        cls.sink = _WebhookSink()
        cls.sink_thread = threading.Thread(target=cls.sink.serve_forever, daemon=True)
        cls.sink_thread.start()
        cls.sink_url = f"http://127.0.0.1:{cls.sink.server_port}/alerts"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.sink.shutdown()
        cls.sink.server_close()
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

    def _login(self, u: str, p: str) -> str:
        st, data = self._req("POST", "/api/auth/login", {"username": u, "password": p})
        self.assertEqual(st, 200)
        return str(data["token"])

    def test_connectors_list_and_tenant_sync(self) -> None:
        op_tok = self._login("operator", "ops123")
        st, data = self._req("GET", "/api/connectors", token=op_tok)
        self.assertEqual(st, 200)
        providers = {c["provider"] for c in data["connectors"]}
        self.assertEqual(providers, {"azure", "aws"})

        st_sync, sync_res = self._req("POST", "/api/tenants/azure-eu-prod/sync", {}, token=op_tok)
        self.assertEqual(st_sync, 200)
        self.assertEqual(sync_res["provider"], "azure")
        self.assertGreaterEqual(sync_res["resources_synced"], 2)

    def test_viewer_blocked_from_sync_and_webhooks(self) -> None:
        v_tok = self._login("viewer", "viewer123")
        st1, _ = self._req("POST", "/api/tenants/azure-eu-prod/sync", {}, token=v_tok)
        self.assertEqual(st1, 403)
        st2, _ = self._req(
            "POST",
            "/api/tenants/azure-eu-prod/webhooks",
            {"name": "Blocked", "channel_type": "json", "url": self.sink_url},
            token=v_tok,
        )
        self.assertEqual(st2, 403)

    def test_webhook_registration_alert_dispatch_ack_and_delete(self) -> None:
        self.sink.events.clear()
        admin_tok = self._login("admin", "admin123")

        st_wh, wh_res = self._req(
            "POST",
            "/api/tenants/azure-eu-prod/webhooks",
            {"name": "Local Teams Sink", "channel_type": "teams", "url": self.sink_url},
            token=admin_tok,
        )
        self.assertEqual(st_wh, 201)
        wh_id = wh_res["webhook"]["id"]

        st_eval, eval_res = self._req("POST", "/api/tenants/azure-eu-prod/alerts/evaluate", {}, token=admin_tok)
        self.assertEqual(st_eval, 201)
        self.assertGreater(eval_res["created_count"], 0)
        self.assertGreater(len(self.sink.events), 0)
        self.assertEqual(self.sink.events[0]["@type"], "MessageCard")

        first_alert_id = eval_res["alert_ids"][0]
        st_ack, ack_res = self._req("POST", f"/api/alerts/{first_alert_id}/ack", {}, token=admin_tok)
        self.assertEqual(st_ack, 200)
        self.assertTrue(ack_res["alert"]["acknowledged"])
        self.assertEqual(ack_res["alert"]["acknowledged_by"], "admin")

        st_del, del_res = self._req("DELETE", f"/api/webhooks/{wh_id}", token=admin_tok)
        self.assertEqual(st_del, 200)
        self.assertEqual(del_res["deleted"], wh_id)

    def test_export_compliance_csv_finops_csv_and_html_report(self) -> None:
        tok = self._login("viewer", "viewer123")
        st1, csv1 = self._req("GET", "/api/tenants/azure-eu-prod/export/compliance.csv", token=tok)
        self.assertEqual(st1, 200)
        self.assertIn("tenant_id,resource_id", csv1)

        st2, csv2 = self._req("GET", "/api/tenants/azure-eu-prod/export/finops.csv", token=tok)
        self.assertEqual(st2, 200)
        self.assertIn("amount_eur,is_anomaly", csv2)

        st3, html_doc = self._req("GET", "/api/tenants/azure-eu-prod/export/report.html", token=tok)
        self.assertEqual(st3, 200)
        self.assertIn("CloudPulse Executive Governance", html_doc)

    def test_invalid_login_and_unknown_tenant_errors(self) -> None:
        st_bad, _ = self._req("POST", "/api/auth/login", {"username": "admin", "password": "wrong"})
        self.assertEqual(st_bad, 401)
        tok = self._login("viewer", "viewer123")
        st_nf, _ = self._req("GET", "/api/tenants/does-not-exist/overview", token=tok)
        self.assertEqual(st_nf, 404)

    def test_webhook_validation_rejects_bad_channel_or_url(self) -> None:
        tok = self._login("admin", "admin123")
        st, _ = self._req(
            "POST",
            "/api/tenants/azure-eu-prod/webhooks",
            {"name": "Bad", "channel_type": "irc", "url": "ftp://invalid"},
            token=tok,
        )
        self.assertEqual(st, 400)

    def test_prometheus_metrics_include_alert_and_webhook_counters(self) -> None:
        st, body = self._req("GET", "/metrics")
        self.assertEqual(st, 200)
        self.assertIn("cloudpulse_alerts_generated_total", body)
        self.assertIn("cloudpulse_webhooks_dispatched_total", body)

    def test_activity_log_records_operations(self) -> None:
        tok = self._login("viewer", "viewer123")
        st, data = self._req("GET", "/api/activity", token=tok)
        self.assertEqual(st, 200)
        self.assertGreater(len(data["logs"]), 0)


if __name__ == "__main__":
    unittest.main()
