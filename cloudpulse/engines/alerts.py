"""Alerting engine and Microsoft Teams / Slack / generic JSON webhook dispatcher."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, List, Tuple


def evaluate_alerts(
    tenant: Dict[str, Any],
    compliance: Dict[str, Any],
    finops: Dict[str, Any],
    drift: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Generate structured operational alerts from compliance, drift, and FinOps reports."""
    tenant_id = tenant["id"]
    alerts: List[Dict[str, Any]] = []

    # 1. Critical compliance findings
    for res in compliance.get("results", []):
        for finding in res.get("findings", []):
            if finding.get("severity") == "critical":
                alerts.append(
                    {
                        "tenant_id": tenant_id,
                        "category": "compliance",
                        "severity": "critical",
                        "title": f"[{finding['rule_id']}] {res['name']}: {finding['message']}",
                        "resource_id": res["resource_id"],
                        "details": finding.get("remediation", ""),
                    }
                )

    # 2. Terraform configuration drift
    for item in drift.get("items", []):
        if item.get("status") == "drifted":
            attrs = ", ".join(d["attribute"] for d in item.get("diffs", []))
            alerts.append(
                {
                    "tenant_id": tenant_id,
                    "category": "drift",
                    "severity": "high",
                    "title": f"Terraform drift detected on {item['name']} ({attrs})",
                    "resource_id": item["resource_id"],
                    "details": item.get("suggestion", ""),
                }
            )

    # 3. Budget threshold breach (>= 85%)
    util = float(finops.get("budget_utilization_pct", 0.0))
    if util >= 85.0:
        sev = "critical" if util >= 100.0 else "high"
        alerts.append(
            {
                "tenant_id": tenant_id,
                "category": "finops",
                "severity": sev,
                "title": f"Budget utilization at {util}% ({finops['projected_monthly_eur']} / {finops['monthly_budget_eur']} EUR)",
                "resource_id": tenant_id,
                "details": "Review FinOps right-sizing recommendations and cost anomalies.",
            }
        )

    # 4. FinOps Z-score spend anomalies
    for anom in finops.get("anomalies", []):
        alerts.append(
            {
                "tenant_id": tenant_id,
                "category": "finops",
                "severity": "high",
                "title": f"Spend anomaly on {anom['date']}: +{anom['delta_eur']} EUR (z={anom['z_score']})",
                "resource_id": tenant_id,
                "details": f"Daily spend {anom['amount_eur']} EUR vs baseline {anom['baseline_eur']} EUR.",
            }
        )

    return alerts


def format_webhook_payload(channel_type: str, alert: Dict[str, Any]) -> Dict[str, Any]:
    """Format an alert into Microsoft Teams, Slack, or generic JSON webhook payload."""
    ctype = channel_type.lower().strip()
    sev = str(alert.get("severity", "medium")).upper()
    title = str(alert.get("title", "CloudPulse Alert"))
    details = str(alert.get("details", ""))
    tenant_id = str(alert.get("tenant_id", ""))
    category = str(alert.get("category", "ops"))

    if ctype == "teams":
        color = "EF4444" if sev == "CRITICAL" else "F59E0B"
        return {
            "@type": "MessageCard",
            "@context": "https://schema.org/extensions",
            "themeColor": color,
            "summary": title,
            "sections": [
                {
                    "activityTitle": f"[{sev}] {title}",
                    "facts": [
                        {"name": "Tenant", "value": tenant_id},
                        {"name": "Category", "value": category},
                        {"name": "Details", "value": details or "Review in CloudPulse Console"},
                    ],
                }
            ],
        }

    if ctype == "slack":
        return {
            "text": f"*[{sev}] {title}*",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*[{sev}] {title}*\nTenant: `{tenant_id}` | Category: `{category}`\n{details}",
                    },
                }
            ],
        }

    # Generic JSON webhook
    return {
        "source": "cloudpulse-platform",
        "severity": alert.get("severity", "medium"),
        "category": category,
        "tenant_id": tenant_id,
        "resource_id": alert.get("resource_id", ""),
        "title": title,
        "details": details,
    }


def dispatch_webhook(
    url: str,
    channel_type: str,
    alert: Dict[str, Any],
    timeout: float = 5.0,
) -> Tuple[bool, int, str]:
    """POST formatted alert payload to a webhook endpoint. Returns (ok, status_code, message)."""
    payload = format_webhook_payload(channel_type, alert)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "CloudPulse-Webhook/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300, int(resp.status), "delivered"
    except urllib.error.HTTPError as err:
        return False, int(err.code), f"HTTP {err.code}"
    except Exception as exc:
        return False, 0, str(exc)
