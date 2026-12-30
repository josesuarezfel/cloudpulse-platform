"""Composite Cloud SLA Availability & Error Budget Calculator (Series & Parallel Multi-AZ)."""

from __future__ import annotations

from typing import Any, Dict, List

MINUTES_PER_YEAR = 525_600.0
MINUTES_PER_MONTH = 43_800.0


def calculate_composite_sla(components: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Calculate composite availability for a cloud architecture.

    Each component dict:
      - name (str): e.g. "Azure Front Door"
      - availability_pct (float): e.g. 99.95
      - replicas (int, optional): >= 1 (replicas > 1 are evaluated in parallel Multi-AZ)
    """
    if not components:
        raise ValueError("At least one component is required.")

    composite = 1.0
    breakdown: List[Dict[str, Any]] = []

    for comp in components:
        name = str(comp.get("name", "component"))
        avail_pct = float(comp["availability_pct"])
        if not (0.0 < avail_pct <= 100.0):
            raise ValueError(f"availability_pct for '{name}' must be in (0, 100].")
        replicas = max(1, int(comp.get("replicas", 1)))

        single = avail_pct / 100.0
        # Parallel redundancy: 1 - (1 - a)^replicas
        effective = 1.0 - ((1.0 - single) ** replicas)
        composite *= effective

        breakdown.append(
            {
                "name": name,
                "single_sla_pct": round(avail_pct, 4),
                "replicas": replicas,
                "effective_sla_pct": round(effective * 100.0, 5),
            }
        )

    composite_pct = composite * 100.0
    unavailability = 1.0 - composite
    downtime_month_min = unavailability * MINUTES_PER_MONTH
    downtime_year_min = unavailability * MINUTES_PER_YEAR

    return {
        "composite_sla_pct": round(composite_pct, 5),
        "monthly_error_budget_minutes": round(downtime_month_min, 2),
        "annual_error_budget_minutes": round(downtime_year_min, 2),
        "annual_error_budget_hours": round(downtime_year_min / 60.0, 2),
        "components": breakdown,
    }
