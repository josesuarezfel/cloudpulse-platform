"""Unit tests for the CloudPulse Policy-as-Code Compliance Engine."""

from __future__ import annotations

import unittest

from cloudpulse.engines.compliance import evaluate_resource, evaluate_tenant_compliance


class TestComplianceEngine(unittest.TestCase):
    def test_fully_compliant_production_resource(self) -> None:
        res = {
            "id": "r1",
            "name": "func-prod",
            "provider": "azure",
            "resource_type": "Microsoft.Web/sites",
            "environment": "prod",
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "platform",
                "cost_center": "cc-100",
                "managed_by": "terraform",
            },
        }
        result = evaluate_resource(res)
        self.assertTrue(result["compliant"])
        self.assertEqual(result["findings"], [])

    def test_non_compliant_resource_triggers_all_expected_rules(self) -> None:
        res = {
            "id": "r2",
            "name": "st-insecure",
            "provider": "azure",
            "resource_type": "Microsoft.Storage/storageAccounts",
            "environment": "prod",
            "https_only": False,
            "public_access": True,
            "rbac_enabled": False,
            "backup_enabled": False,
            "tags": {"environment": "invalid-env"},
        }
        result = evaluate_resource(res)
        self.assertFalse(result["compliant"])
        rule_ids = {f["rule_id"] for f in result["findings"]}
        self.assertEqual(
            rule_ids,
            {"FINOPS-001", "FINOPS-002", "SEC-001", "SEC-002", "SEC-003", "REL-001", "IAC-001"},
        )

    def test_tenant_compliance_score_aggregation(self) -> None:
        good = {
            "id": "g1",
            "name": "ok",
            "provider": "aws",
            "resource_type": "AWS::ECS::Service",
            "environment": "dev",
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {"environment": "dev", "owner": "a", "cost_center": "c", "managed_by": "terraform"},
        }
        bad = {**good, "id": "b1", "name": "bad", "https_only": False}
        report = evaluate_tenant_compliance([good, bad])
        self.assertEqual(report["total_resources"], 2)
        self.assertEqual(report["compliant_resources"], 1)
        self.assertEqual(report["compliance_score_pct"], 50.0)
        self.assertEqual(report["severity_counts"]["critical"], 1)


if __name__ == "__main__":
    unittest.main()
