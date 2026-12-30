"""Terraform State vs Live Cloud Inventory Drift Detection Engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List

TRACKED_ATTRIBUTES = ("sku", "https_only", "public_access", "rbac_enabled")


def detect_drift(resources: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare live resource configuration against Terraform desired_state."""
    items: List[Dict[str, Any]] = []
    counts = {"in_sync": 0, "drifted": 0, "unmanaged": 0}

    for res in resources:
        desired = res.get("desired_state") or {}
        if not desired:
            counts["unmanaged"] += 1
            items.append(
                {
                    "resource_id": res["id"],
                    "name": res["name"],
                    "provider": res["provider"],
                    "status": "unmanaged",
                    "diffs": [],
                    "suggestion": f"terraform import module.cloud.{res['id']} <cloud-resource-id>",
                }
            )
            continue

        diffs: List[Dict[str, Any]] = []
        for attr in TRACKED_ATTRIBUTES:
            if attr in desired and res.get(attr) != desired[attr]:
                diffs.append(
                    {
                        "attribute": attr,
                        "desired": desired[attr],
                        "actual": res.get(attr),
                    }
                )

        if diffs:
            counts["drifted"] += 1
            items.append(
                {
                    "resource_id": res["id"],
                    "name": res["name"],
                    "provider": res["provider"],
                    "status": "drifted",
                    "diffs": diffs,
                    "suggestion": "Run `terraform plan` and reconcile out-of-band console changes.",
                }
            )
        else:
            counts["in_sync"] += 1
            items.append(
                {
                    "resource_id": res["id"],
                    "name": res["name"],
                    "provider": res["provider"],
                    "status": "in_sync",
                    "diffs": [],
                    "suggestion": "No action needed.",
                }
            )

    total = len(items)
    sync_pct = round((counts["in_sync"] / total) * 100.0, 1) if total > 0 else 100.0
    return {
        "scanned_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_resources": total,
        "sync_pct": sync_pct,
        "counts": counts,
        "items": items,
    }
