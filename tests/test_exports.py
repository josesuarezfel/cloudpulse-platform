"""Unit tests for CSV and printable HTML executive report exporters."""

from __future__ import annotations

import csv
import io
import unittest

from cloudpulse.engines.exports import (
    export_compliance_csv,
    export_executive_html_report,
    export_finops_csv,
)


class TestExports(unittest.TestCase):
    def test_compliance_csv_includes_compliant_and_non_compliant_rows(self) -> None:
        tenant = {"id": "azure-eu-prod", "name": "Canary Retail", "provider": "azure", "region": "spaincentral"}
        compliance = {
            "results": [
                {
                    "resource_id": "r1",
                    "name": "kv-prod",
                    "provider": "azure",
                    "resource_type": "Microsoft.KeyVault/vaults",
                    "environment": "prod",
                    "findings": [],
                },
                {
                    "resource_id": "r2",
                    "name": "st-open",
                    "provider": "azure",
                    "resource_type": "Microsoft.Storage/storageAccounts",
                    "environment": "prod",
                    "findings": [
                        {
                            "rule_id": "SEC-001",
                            "severity": "critical",
                            "category": "Security",
                            "message": "HTTPS disabled",
                            "remediation": "Enable HTTPS",
                        }
                    ],
                },
            ]
        }
        raw = export_compliance_csv(tenant, compliance)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["compliant"], "true")
        self.assertEqual(rows[1]["rule_id"], "SEC-001")
        self.assertEqual(rows[1]["severity"], "critical")

    def test_finops_csv_marks_anomalies(self) -> None:
        tenant = {"id": "aws-eu-platform"}
        finops = {
            "daily_series": [
                {"date": "2026-12-28", "amount_eur": 45.0},
                {"date": "2026-12-29", "amount_eur": 120.0},
            ],
            "anomalies": [{"date": "2026-12-29", "z_score": 2.4, "delta_eur": 75.0}],
        }
        raw = export_finops_csv(tenant, finops)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["is_anomaly"], "false")
        self.assertEqual(rows[1]["is_anomaly"], "true")
        self.assertEqual(rows[1]["z_score"], "2.4")

    def test_executive_html_report_escapes_html_and_contains_kpis(self) -> None:
        tenant = {"id": "t1", "name": "Demo <Tenant>", "provider": "azure", "region": "spaincentral"}
        html_out = export_executive_html_report(
            tenant,
            {"compliance_score_pct": 85.0, "results": []},
            {"projected_monthly_eur": 1200.0, "potential_annual_savings_eur": 900.0, "recommendations": []},
            {"sync_pct": 90.0},
        )
        self.assertIn("Demo &lt;Tenant&gt;", html_out)
        self.assertIn("85.0%", html_out)
        self.assertIn("1200.0 EUR", html_out)
        self.assertIn("window.print()", html_out)

    def test_executive_html_report_renders_findings_and_recommendations(self) -> None:
        tenant = {"id": "t1", "name": "Acme", "provider": "aws", "region": "eu-west-1"}
        html_out = export_executive_html_report(
            tenant,
            {
                "compliance_score_pct": 50.0,
                "results": [
                    {
                        "name": "s3-open",
                        "findings": [
                            {"rule_id": "SEC-002", "severity": "critical", "message": "Public bucket", "remediation": "Block"}
                        ],
                    }
                ],
            },
            {
                "projected_monthly_eur": 500.0,
                "potential_annual_savings_eur": 1200.0,
                "recommendations": [
                    {
                        "resource_name": "rds-big",
                        "current_sku": "db.m6i.xlarge",
                        "cpu_avg_pct": 8.0,
                        "estimated_monthly_savings_eur": 100.0,
                        "action": "Downsize",
                    }
                ],
            },
            {"sync_pct": 75.0},
        )
        self.assertIn("SEC-002", html_out)
        self.assertIn("rds-big", html_out)


if __name__ == "__main__":
    unittest.main()
