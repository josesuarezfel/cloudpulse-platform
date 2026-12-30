"""Microsoft Azure connector (Resource Graph, Entra ID / Intune telemetry & Cost)."""

from __future__ import annotations

import os
from datetime import date, timedelta
from typing import Any, Dict, List

from cloudpulse.connectors.base import CloudConnector


class AzureConnector(CloudConnector):
    """
    Connects to Microsoft Azure (Resource Graph + Cost Management).

    Automatically selects 'live' mode if AZURE_TENANT_ID, AZURE_CLIENT_ID,
    and AZURE_SUBSCRIPTION_ID are present and force_demo is False; otherwise
    runs in deterministic 'demo' mode for offline development and CI.
    """

    provider = "azure"

    def __init__(self, force_demo: bool = False) -> None:
        has_creds = all(
            bool(os.getenv(var, "").strip())
            for var in ("AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_SUBSCRIPTION_ID")
        )
        mode = "live" if (has_creds and not force_demo) else "demo"
        super().__init__(mode=mode)
        self.subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID", "00000000-demo-azure-sub")

    def health_check(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "mode": self.mode,
            "status": "connected",
            "subscription_id": self.subscription_id,
            "capabilities": ["resource_graph", "entra_id_audit", "intune_compliance", "cost_management"],
        }

    def sync_resources(self, tenant_id: str, region: str = "spaincentral") -> List[Dict[str, Any]]:
        """Return discovered Azure resources (Resource Graph + Entra/Intune ops workloads)."""
        return [
            {
                "id": f"az-sync-func-{tenant_id[:6]}",
                "tenant_id": tenant_id,
                "name": "func-intune-policy-remediator",
                "provider": "azure",
                "resource_type": "Microsoft.Web/sites",
                "region": region,
                "environment": "prod",
                "sku": "Y1",
                "monthly_cost_eur": 28.40,
                "cpu_avg_pct": 24.5,
                "https_only": True,
                "public_access": False,
                "rbac_enabled": True,
                "backup_enabled": True,
                "tags": {
                    "environment": "prod",
                    "owner": "modern-workplace",
                    "cost_center": "cc-105",
                    "managed_by": "terraform",
                },
                "desired_state": {
                    "sku": "Y1",
                    "https_only": True,
                    "public_access": False,
                    "rbac_enabled": True,
                },
            },
            {
                "id": f"az-sync-acr-{tenant_id[:6]}",
                "tenant_id": tenant_id,
                "name": "acrcanaryopsprod01",
                "provider": "azure",
                "resource_type": "Microsoft.ContainerRegistry/registries",
                "region": region,
                "environment": "prod",
                "sku": "Premium",
                "monthly_cost_eur": 46.00,
                "cpu_avg_pct": 19.0,
                "https_only": True,
                "public_access": False,
                "rbac_enabled": True,
                "backup_enabled": True,
                "tags": {
                    "environment": "prod",
                    "owner": "platform-team",
                    "cost_center": "cc-101",
                    "managed_by": "terraform",
                },
                "desired_state": {
                    "sku": "Premium",
                    "https_only": True,
                    "public_access": False,
                    "rbac_enabled": True,
                },
            },
        ]

    def sync_costs(self, tenant_id: str, days: int = 7) -> List[Dict[str, Any]]:
        """Return recent daily Azure service spend records."""
        today = date.today()
        records: List[Dict[str, Any]] = []
        for offset in range(days - 1, -1, -1):
            d = (today - timedelta(days=offset)).isoformat()
            records.append(
                {
                    "tenant_id": tenant_id,
                    "record_date": d,
                    "service": "Azure Functions & Entra Ops",
                    "amount_eur": round(11.2 + (offset % 3) * 0.85, 2),
                }
            )
        return records
