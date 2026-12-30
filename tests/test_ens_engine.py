"""Tests unitarios y de integracion para el motor ENS (RD 311/2022): Basico, Medio y Alto."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from cloudpulse.config import AppConfig
from cloudpulse.engines.ens import evaluate_ens, evaluate_ens_all_levels, export_ens_csv
from cloudpulse.server import create_server


class TestEnsEngine(unittest.TestCase):
    def _sample_hardened_resource(self) -> dict:
        return {
            "id": "az-hardened-01",
            "name": "kv-ens-alto-prod",
            "provider": "azure",
            "resource_type": "Microsoft.KeyVault/vaults",
            "environment": "prod",
            "sku": "Standard_ZRS",
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "mfa_enforced": True,
            "encryption_at_rest": True,
            "conditional_access": True,
            "log_retention_days": 365,
            "private_endpoint": True,
            "cmk_encryption": True,
            "geo_redundant_backup": True,
            "multi_az": True,
            "tags": {"owner": "sec-team", "environment": "prod", "managed_by": "terraform"},
            "desired_state": {"sku": "Standard_ZRS"},
        }

    def test_control_counts_per_level_are_cumulative(self) -> None:
        res = [self._sample_hardened_resource()]
        r_bas = evaluate_ens(res, "basico")
        r_med = evaluate_ens(res, "medio")
        r_alt = evaluate_ens(res, "alto")

        self.assertEqual(r_bas["total_checks"], 6)
        self.assertEqual(r_med["total_checks"], 11)
        self.assertEqual(r_alt["total_checks"], 16)
        self.assertEqual(r_alt["compliance_score_pct"], 100.0)

    def test_insecure_resource_fails_across_all_three_levels(self) -> None:
        bad = {
            "id": "az-bad",
            "name": "st-legacy",
            "provider": "azure",
            "resource_type": "Microsoft.Storage/storageAccounts",
            "environment": "prod",
            "sku": "Standard_LRS",
            "https_only": False,
            "public_access": True,
            "rbac_enabled": False,
            "backup_enabled": False,
            "log_retention_days": 7,
            "tags": {},
            "desired_state": {},
        }
        all_rep = evaluate_ens_all_levels([bad])
        self.assertEqual(all_rep["summary"]["basico"]["passed_checks"], 0)
        self.assertGreater(all_rep["summary"]["medio"]["failed_checks"], all_rep["summary"]["basico"]["failed_checks"])
        self.assertGreater(all_rep["summary"]["alto"]["failed_checks"], all_rep["summary"]["medio"]["failed_checks"])

    def test_invalid_ens_level_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_ens([], "extremo")

    def test_export_ens_csv(self) -> None:
        rep = evaluate_ens([self._sample_hardened_resource()], "basico")
        raw = export_ens_csv({"id": "azure-eu-prod"}, rep)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["status"] == "PASS" for r in rows))

    def test_live_http_ens_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(host="127.0.0.1", port=0, db_path=Path(tmp) / "ens.db", jwt_secret="ens-sec")
            srv = create_server(cfg)
            base = f"http://127.0.0.1:{srv.server_port}"
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                req = urllib.request.Request(
                    f"{base}/api/auth/login",
                    data=json.dumps({"username": "viewer", "password": "viewer123"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as r:
                    tok = json.loads(r.read().decode("utf-8"))["token"]

                # GET /api/tenants/azure-eu-prod/ens?level=all
                r_all = urllib.request.Request(f"{base}/api/tenants/azure-eu-prod/ens?level=all", headers={"Authorization": f"Bearer {tok}"})
                with urllib.request.urlopen(r_all, timeout=5) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(set(data["summary"].keys()), {"basico", "medio", "alto"})

                # GET /api/tenants/azure-eu-prod/export/ens.csv?level=alto
                r_csv = urllib.request.Request(f"{base}/api/tenants/azure-eu-prod/export/ens.csv?level=alto", headers={"Authorization": f"Bearer {tok}"})
                with urllib.request.urlopen(r_csv, timeout=5) as resp:
                    csv_text = resp.read().decode("utf-8")
                    self.assertIn("ens_code,control_level", csv_text)
                    self.assertIn("[op.cont.2]", csv_text)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
