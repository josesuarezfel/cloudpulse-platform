"""Unit tests for pluggable Azure and AWS cloud connectors."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from cloudpulse.connectors import AWSConnector, AzureConnector, ConnectorRegistry


class TestConnectors(unittest.TestCase):
    def test_azure_connector_defaults_to_demo_mode(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            conn = AzureConnector()
            self.assertEqual(conn.mode, "demo")
            hc = conn.health_check()
            self.assertEqual(hc["provider"], "azure")
            self.assertEqual(hc["status"], "connected")

    def test_azure_connector_detects_live_mode_when_env_present(self) -> None:
        env = {
            "AZURE_TENANT_ID": "t-123",
            "AZURE_CLIENT_ID": "c-123",
            "AZURE_SUBSCRIPTION_ID": "sub-123",
        }
        with patch.dict(os.environ, env, clear=True):
            conn = AzureConnector()
            self.assertEqual(conn.mode, "live")
            forced = AzureConnector(force_demo=True)
            self.assertEqual(forced.mode, "demo")

    def test_aws_connector_mode_detection(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(AWSConnector().mode, "demo")
        with patch.dict(os.environ, {"AWS_ACCESS_KEY_ID": "ak", "AWS_SECRET_ACCESS_KEY": "sk"}, clear=True):
            self.assertEqual(AWSConnector().mode, "live")

    def test_azure_sync_resources_and_costs(self) -> None:
        conn = AzureConnector(force_demo=True)
        resources = conn.sync_resources("azure-eu-prod", "spaincentral")
        self.assertGreaterEqual(len(resources), 2)
        self.assertTrue(all(r["provider"] == "azure" for r in resources))
        costs = conn.sync_costs("azure-eu-prod", days=5)
        self.assertEqual(len(costs), 5)

    def test_aws_sync_resources_and_costs(self) -> None:
        conn = AWSConnector(force_demo=True)
        resources = conn.sync_resources("aws-eu-platform", "eu-west-1")
        self.assertGreaterEqual(len(resources), 1)
        self.assertEqual(resources[0]["provider"], "aws")
        costs = conn.sync_costs("aws-eu-platform", days=4)
        self.assertEqual(len(costs), 4)

    def test_connector_registry_lookup_and_status(self) -> None:
        reg = ConnectorRegistry()
        reg.register(AzureConnector(force_demo=True))
        reg.register(AWSConnector(force_demo=True))
        self.assertIsNotNone(reg.get("azure"))
        self.assertIsNotNone(reg.get("AWS"))
        self.assertIsNone(reg.get("gcp"))
        self.assertEqual(len(reg.list_status()), 2)


if __name__ == "__main__":
    unittest.main()
