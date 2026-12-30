"""Unit tests for Terraform Drift Detection and Composite Multi-AZ SLA Calculator."""

from __future__ import annotations

import unittest

from cloudpulse.engines.drift import detect_drift
from cloudpulse.engines.sla import calculate_composite_sla


class TestDriftAndSLA(unittest.TestCase):
    def test_drift_classification(self) -> None:
        resources = [
            {
                "id": "r-sync",
                "name": "synced",
                "provider": "azure",
                "sku": "Y1",
                "https_only": True,
                "public_access": False,
                "rbac_enabled": True,
                "desired_state": {"sku": "Y1", "https_only": True, "public_access": False, "rbac_enabled": True},
            },
            {
                "id": "r-drift",
                "name": "drifted",
                "provider": "azure",
                "sku": "D8s_v5",
                "https_only": False,
                "public_access": False,
                "rbac_enabled": True,
                "desired_state": {"sku": "D4s_v5", "https_only": True, "public_access": False, "rbac_enabled": True},
            },
            {
                "id": "r-shadow",
                "name": "unmanaged",
                "provider": "aws",
                "sku": "Standard",
                "https_only": True,
                "public_access": True,
                "rbac_enabled": False,
                "desired_state": {},
            },
        ]
        report = detect_drift(resources)
        self.assertEqual(report["counts"], {"in_sync": 1, "drifted": 1, "unmanaged": 1})
        drifted_item = next(i for i in report["items"] if i["resource_id"] == "r-drift")
        self.assertEqual(len(drifted_item["diffs"]), 2)

    def test_composite_sla_series_and_parallel_redundancy(self) -> None:
        # Two 99.9% replicas in parallel = 1 - (0.001)^2 = 99.9999%
        result = calculate_composite_sla(
            [
                {"name": "Web Tier (2x AZ)", "availability_pct": 99.9, "replicas": 2},
                {"name": "Managed DB", "availability_pct": 99.95, "replicas": 1},
            ]
        )
        self.assertAlmostEqual(result["components"][0]["effective_sla_pct"], 99.9999, places=4)
        self.assertGreater(result["composite_sla_pct"], 99.94)
        self.assertLess(result["annual_error_budget_hours"], 5.0)

    def test_composite_sla_rejects_empty_components(self) -> None:
        with self.assertRaises(ValueError):
            calculate_composite_sla([])


if __name__ == "__main__":
    unittest.main()
