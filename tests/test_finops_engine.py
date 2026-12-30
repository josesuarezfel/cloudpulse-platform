"""Unit tests for the FinOps Cost Intelligence, Z-Score Anomaly & Right-Sizing Engine."""

from __future__ import annotations

import unittest

from cloudpulse.engines.finops import analyze_finops


class TestFinOpsEngine(unittest.TestCase):
    def test_anomaly_detection_and_right_sizing(self) -> None:
        tenant = {"id": "t1", "monthly_budget_eur": 1000.0}
        resources = [
            {
                "id": "vm1",
                "name": "vm-overprovisioned",
                "resource_type": "Microsoft.Compute/virtualMachines",
                "sku": "Standard_D8s_v5",
                "monthly_cost_eur": 400.0,
                "cpu_avg_pct": 5.5,
            },
            {
                "id": "vm2",
                "name": "vm-healthy",
                "resource_type": "Microsoft.Compute/virtualMachines",
                "sku": "Standard_B2s",
                "monthly_cost_eur": 60.0,
                "cpu_avg_pct": 55.0,
            },
        ]
        # 14 normal days (~25 EUR) + 1 spike day (150 EUR)
        costs = [{"record_date": f"2026-12-{day:02d}", "service": "Compute", "amount_eur": 25.0} for day in range(1, 15)]
        costs.append({"record_date": "2026-12-15", "service": "Compute", "amount_eur": 150.0})

        report = analyze_finops(tenant, resources, costs)
        self.assertEqual(len(report["anomalies"]), 1)
        self.assertEqual(report["anomalies"][0]["date"], "2026-12-15")
        self.assertGreaterEqual(report["anomalies"][0]["z_score"], 2.0)

        self.assertEqual(len(report["recommendations"]), 1)
        self.assertEqual(report["recommendations"][0]["resource_id"], "vm1")
        self.assertEqual(report["potential_monthly_savings_eur"], 140.0)
        self.assertEqual(report["potential_annual_savings_eur"], 1680.0)

    def test_over_budget_status(self) -> None:
        tenant = {"id": "t2", "monthly_budget_eur": 500.0}
        costs = [{"record_date": "2026-12-01", "service": "RDS", "amount_eur": 30.0}]
        report = analyze_finops(tenant, [], costs)
        self.assertEqual(report["projected_monthly_eur"], 900.0)
        self.assertEqual(report["budget_status"], "over_budget")


if __name__ == "__main__":
    unittest.main()
