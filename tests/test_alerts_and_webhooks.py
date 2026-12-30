"""Unit and live local mock HTTP tests for alerting engine and webhook dispatcher."""

from __future__ import annotations

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, List

from cloudpulse.engines.alerts import dispatch_webhook, evaluate_alerts, format_webhook_payload


class _MockWebhookReceiver(HTTPServer):
    def __init__(self) -> None:
        self.received: List[Dict[str, Any]] = []
        self.status_to_return = 200
        super().__init__(("127.0.0.1", 0), _MockWebhookHandler)


class _MockWebhookHandler(BaseHTTPRequestHandler):
    server: _MockWebhookReceiver  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        self.server.received.append(body)
        self.send_response(self.server.status_to_return)
        self.end_headers()


class TestAlertsAndWebhooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.receiver = _MockWebhookReceiver()
        cls.thread = threading.Thread(target=cls.receiver.serve_forever, daemon=True)
        cls.thread.start()
        cls.webhook_url = f"http://127.0.0.1:{cls.receiver.server_port}/hook"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.receiver.shutdown()
        cls.receiver.server_close()

    def setUp(self) -> None:
        self.receiver.received.clear()
        self.receiver.status_to_return = 200

    def test_evaluate_alerts_generates_compliance_drift_budget_and_anomaly(self) -> None:
        tenant = {"id": "t-prod"}
        compliance = {
            "results": [
                {
                    "resource_id": "r1",
                    "name": "st-public",
                    "findings": [{"rule_id": "SEC-001", "severity": "critical", "message": "HTTP open", "remediation": "Fix"}],
                }
            ]
        }
        finops = {
            "budget_utilization_pct": 108.5,
            "projected_monthly_eur": 1085.0,
            "monthly_budget_eur": 1000.0,
            "anomalies": [{"date": "2026-12-28", "amount_eur": 140.0, "baseline_eur": 35.0, "delta_eur": 105.0, "z_score": 2.8}],
        }
        drift = {
            "items": [
                {"resource_id": "r2", "name": "vm-01", "status": "drifted", "diffs": [{"attribute": "sku"}], "suggestion": "Plan"}
            ]
        }
        alerts = evaluate_alerts(tenant, compliance, finops, drift)
        categories = {a["category"] for a in alerts}
        self.assertEqual(categories, {"compliance", "drift", "finops"})
        self.assertEqual(len(alerts), 4)

    def test_evaluate_alerts_empty_when_healthy(self) -> None:
        alerts = evaluate_alerts(
            {"id": "t-ok"},
            {"results": []},
            {"budget_utilization_pct": 50.0, "anomalies": []},
            {"items": []},
        )
        self.assertEqual(alerts, [])

    def test_evaluate_alerts_warning_budget_at_90_pct(self) -> None:
        alerts = evaluate_alerts(
            {"id": "t-warn"},
            {"results": []},
            {"budget_utilization_pct": 90.0, "projected_monthly_eur": 900.0, "monthly_budget_eur": 1000.0, "anomalies": []},
            {"items": []},
        )
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["severity"], "high")

    def test_format_teams_webhook_payload(self) -> None:
        payload = format_webhook_payload("teams", {"severity": "critical", "title": "Drift!", "tenant_id": "az"})
        self.assertEqual(payload["@type"], "MessageCard")
        self.assertEqual(payload["themeColor"], "EF4444")

    def test_format_slack_webhook_payload(self) -> None:
        payload = format_webhook_payload("slack", {"severity": "high", "title": "Budget alert", "tenant_id": "aws"})
        self.assertIn("blocks", payload)
        self.assertIn("Budget alert", payload["text"])

    def test_format_generic_json_webhook_payload(self) -> None:
        payload = format_webhook_payload("json", {"severity": "medium", "title": "Notice", "tenant_id": "t1"})
        self.assertEqual(payload["source"], "cloudpulse-platform")
        self.assertEqual(payload["title"], "Notice")

    def test_dispatch_webhook_live_delivery_success(self) -> None:
        ok, status, msg = dispatch_webhook(
            self.webhook_url,
            "slack",
            {"severity": "critical", "title": "Public storage detected", "tenant_id": "azure-eu-prod"},
        )
        self.assertTrue(ok)
        self.assertEqual(status, 200)
        self.assertEqual(msg, "delivered")
        self.assertEqual(len(self.receiver.received), 1)
        self.assertIn("Public storage detected", self.receiver.received[0]["text"])

    def test_dispatch_webhook_handles_http_500_gracefully(self) -> None:
        self.receiver.status_to_return = 500
        ok, status, msg = dispatch_webhook(self.webhook_url, "json", {"title": "Test"})
        self.assertFalse(ok)
        self.assertEqual(status, 500)
        self.assertEqual(msg, "HTTP 500")


if __name__ == "__main__":
    unittest.main()
