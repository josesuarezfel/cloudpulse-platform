"""Executive report exporters (CSV & clean printable HTML) for FinOps and Compliance."""

from __future__ import annotations

import csv
import html
import io
from datetime import datetime, timezone
from typing import Any, Dict


def export_compliance_csv(tenant: Dict[str, Any], compliance: Dict[str, Any]) -> str:
    """Export tenant compliance evaluation results as RFC-4180 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "tenant_id",
            "resource_id",
            "resource_name",
            "provider",
            "resource_type",
            "environment",
            "compliant",
            "rule_id",
            "severity",
            "category",
            "message",
            "remediation",
        ]
    )
    for res in compliance.get("results", []):
        findings = res.get("findings") or []
        if not findings:
            writer.writerow(
                [
                    tenant["id"],
                    res["resource_id"],
                    res["name"],
                    res["provider"],
                    res["resource_type"],
                    res["environment"],
                    "true",
                    "",
                    "none",
                    "",
                    "Compliant",
                    "",
                ]
            )
        else:
            for f in findings:
                writer.writerow(
                    [
                        tenant["id"],
                        res["resource_id"],
                        res["name"],
                        res["provider"],
                        res["resource_type"],
                        res["environment"],
                        "false",
                        f["rule_id"],
                        f["severity"],
                        f["category"],
                        f["message"],
                        f["remediation"],
                    ]
                )
    return buf.getvalue()


def export_finops_csv(tenant: Dict[str, Any], finops: Dict[str, Any]) -> str:
    """Export tenant daily spend series and anomaly flags as CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    anomaly_map = {a["date"]: a for a in finops.get("anomalies", [])}
    writer.writerow(["tenant_id", "date", "amount_eur", "is_anomaly", "z_score", "delta_eur"])
    for pt in finops.get("daily_series", []):
        anom = anomaly_map.get(pt["date"])
        writer.writerow(
            [
                tenant["id"],
                pt["date"],
                pt["amount_eur"],
                "true" if anom else "false",
                anom["z_score"] if anom else "",
                anom["delta_eur"] if anom else "",
            ]
        )
    return buf.getvalue()


def export_executive_html_report(
    tenant: Dict[str, Any],
    compliance: Dict[str, Any],
    finops: Dict[str, Any],
    drift: Dict[str, Any],
) -> str:
    """Generate a clean, self-contained printable HTML executive governance & FinOps report."""
    esc = html.escape
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    finding_rows = []
    for res in compliance.get("results", []):
        for f in res.get("findings", []):
            finding_rows.append(
                f"<tr><td><code>{esc(f['rule_id'])}</code></td>"
                f"<td><strong>{esc(f['severity'].upper())}</strong></td>"
                f"<td>{esc(res['name'])}</td>"
                f"<td>{esc(f['message'])}</td>"
                f"<td>{esc(f['remediation'])}</td></tr>"
            )
    findings_html = (
        "".join(finding_rows)
        if finding_rows
        else "<tr><td colspan='5'>All resources are compliant with active governance rules.</td></tr>"
    )

    rec_rows = []
    for rec in finops.get("recommendations", []):
        rec_rows.append(
            f"<tr><td>{esc(rec['resource_name'])}</td>"
            f"<td><code>{esc(rec['current_sku'])}</code></td>"
            f"<td>{rec['cpu_avg_pct']}%</td>"
            f"<td><strong>{rec['estimated_monthly_savings_eur']} EUR/mo</strong></td>"
            f"<td>{esc(rec['action'])}</td></tr>"
        )
    recs_html = (
        "".join(rec_rows)
        if rec_rows
        else "<tr><td colspan='5'>No right-sizing opportunities detected.</td></tr>"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>CloudPulse Executive Report | {esc(tenant['name'])}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; margin: 32px auto; max-width: 960px; padding: 0 20px; }}
    header {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #1e3a8a; padding-bottom: 12px; margin-bottom: 24px; }}
    h1 {{ font-size: 22px; margin: 0; color: #1e3a8a; }}
    .meta {{ font-size: 12px; color: #475569; }}
    .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }}
    .kpi {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; background: #f8fafc; }}
    .kpi small {{ display: block; font-size: 11px; text-transform: uppercase; color: #475569; }}
    .kpi strong {{ font-size: 20px; color: #0f172a; }}
    h2 {{ font-size: 15px; margin: 24px 0 10px; color: #1e3a8a; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; margin-bottom: 18px; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }}
    th {{ background: #f1f5f9; font-size: 11px; text-transform: uppercase; }}
    @media print {{ .no-print {{ display: none; }} body {{ margin: 0; }} }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>CloudPulse Executive Governance &amp; FinOps Report</h1>
      <div class="meta">Tenant: <strong>{esc(tenant['name'])}</strong> ({esc(tenant['provider'].upper())} | {esc(tenant['region'])})</div>
    </div>
    <div class="meta">Generated: {esc(generated)} <button class="no-print" onclick="window.print()">Print / Save PDF</button></div>
  </header>

  <section class="kpis">
    <div class="kpi"><small>Compliance Score</small><strong>{compliance['compliance_score_pct']}%</strong></div>
    <div class="kpi"><small>Projected Monthly Spend</small><strong>{finops['projected_monthly_eur']} EUR</strong></div>
    <div class="kpi"><small>Annual Savings Potential</small><strong>{finops['potential_annual_savings_eur']} EUR</strong></div>
    <div class="kpi"><small>Terraform IaC Sync</small><strong>{drift['sync_pct']}%</strong></div>
  </section>

  <h2>Governance &amp; Security Findings</h2>
  <table>
    <thead><tr><th>Rule</th><th>Severity</th><th>Resource</th><th>Finding</th><th>Remediation</th></tr></thead>
    <tbody>{findings_html}</tbody>
  </table>

  <h2>FinOps Right-Sizing Recommendations</h2>
  <table>
    <thead><tr><th>Resource</th><th>Current SKU</th><th>Avg CPU</th><th>Est. Savings</th><th>Action</th></tr></thead>
    <tbody>{recs_html}</tbody>
  </table>
</body>
</html>
"""
