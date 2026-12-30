"""FinOps Cost Intelligence, Z-Score Anomaly Detection & Right-Sizing Engine."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, List


def analyze_finops(
    tenant: Dict[str, Any],
    resources: List[Dict[str, Any]],
    cost_records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute spend breakdown, monthly forecast, Z-score anomalies, and right-sizing savings."""
    daily_totals: Dict[str, float] = defaultdict(float)
    service_totals: Dict[str, float] = defaultdict(float)

    for rec in cost_records:
        amt = float(rec["amount_eur"])
        daily_totals[rec["record_date"]] += amt
        service_totals[rec["service"]] += amt

    sorted_days = sorted(daily_totals.items())
    daily_series = [{"date": d, "amount_eur": round(v, 2)} for d, v in sorted_days]
    values = [v for _, v in sorted_days]

    avg_daily = sum(values) / len(values) if values else 0.0
    variance = sum((x - avg_daily) ** 2 for x in values) / len(values) if values else 0.0
    std_dev = math.sqrt(variance)

    # Flag daily spend spikes with Z-score >= 2.0
    anomalies: List[Dict[str, Any]] = []
    if std_dev > 0:
        for d, val in sorted_days:
            z_score = (val - avg_daily) / std_dev
            if z_score >= 2.0:
                anomalies.append(
                    {
                        "date": d,
                        "amount_eur": round(val, 2),
                        "baseline_eur": round(avg_daily, 2),
                        "delta_eur": round(val - avg_daily, 2),
                        "z_score": round(z_score, 2),
                    }
                )

    projected_monthly = round(avg_daily * 30.0, 2)
    budget = float(tenant.get("monthly_budget_eur", 1000.0))
    utilization_pct = round((projected_monthly / budget) * 100.0, 1) if budget > 0 else 0.0

    if utilization_pct >= 100.0:
        budget_status = "over_budget"
    elif utilization_pct >= 85.0:
        budget_status = "warning"
    else:
        budget_status = "healthy"

    # Right-sizing heuristics for underutilized compute/database resources
    recommendations: List[Dict[str, Any]] = []
    potential_monthly_savings = 0.0
    for res in resources:
        cost = float(res.get("monthly_cost_eur", 0.0))
        cpu = float(res.get("cpu_avg_pct", 50.0))
        rtype = str(res.get("resource_type", "")).lower()
        is_compute_or_db = any(k in rtype for k in ("virtualmachine", "rds", "sql", "ecs", "sites"))
        if is_compute_or_db and cost >= 100.0 and cpu < 15.0:
            est_saving = round(cost * 0.35, 2)
            potential_monthly_savings += est_saving
            recommendations.append(
                {
                    "resource_id": res["id"],
                    "resource_name": res["name"],
                    "current_sku": res["sku"],
                    "cpu_avg_pct": cpu,
                    "current_monthly_eur": round(cost, 2),
                    "estimated_monthly_savings_eur": est_saving,
                    "action": f"Downsize {res['sku']} to next lower SKU tier (avg CPU is {cpu:.1f}%).",
                }
            )

    service_breakdown = [
        {"service": svc, "total_eur": round(total, 2)}
        for svc, total in sorted(service_totals.items(), key=lambda x: x[1], reverse=True)
    ]

    return {
        "tenant_id": tenant["id"],
        "monthly_budget_eur": round(budget, 2),
        "avg_daily_spend_eur": round(avg_daily, 2),
        "projected_monthly_eur": projected_monthly,
        "budget_utilization_pct": utilization_pct,
        "budget_status": budget_status,
        "active_resource_monthly_eur": round(sum(float(r.get("monthly_cost_eur", 0.0)) for r in resources), 2),
        "potential_monthly_savings_eur": round(potential_monthly_savings, 2),
        "potential_annual_savings_eur": round(potential_monthly_savings * 12.0, 2),
        "daily_series": daily_series,
        "service_breakdown": service_breakdown,
        "anomalies": anomalies,
        "recommendations": recommendations,
    }
