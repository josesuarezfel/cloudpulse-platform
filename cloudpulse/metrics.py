"""Lightweight Prometheus-compatible telemetry collector for CloudPulse."""

from __future__ import annotations

import threading
import time
from collections import Counter
from typing import Dict


class MetricsRegistry:
    """Thread-safe in-memory counters and gauges exported at GET /metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = time.time()
        self._http_requests: Counter[tuple[str, str, int]] = Counter()
        self._audits_run = 0
        self._drift_scans = 0
        self._alerts_generated = 0
        self._webhooks_dispatched = 0
        self._gauges: Dict[str, float] = {}

    def record_http(self, method: str, path_group: str, status: int) -> None:
        with self._lock:
            self._http_requests[(method, path_group, status)] += 1

    def inc_audits(self) -> None:
        with self._lock:
            self._audits_run += 1

    def inc_drift_scans(self) -> None:
        with self._lock:
            self._drift_scans += 1

    def inc_alerts(self, count: int = 1) -> None:
        with self._lock:
            self._alerts_generated += count

    def inc_webhooks(self, count: int = 1) -> None:
        with self._lock:
            self._webhooks_dispatched += count

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self._gauges[name] = float(value)

    def render_prometheus(self) -> str:
        lines = [
            "# HELP cloudpulse_uptime_seconds Seconds since CloudPulse started.",
            "# TYPE cloudpulse_uptime_seconds gauge",
            f"cloudpulse_uptime_seconds {round(time.time() - self._started_at, 2)}",
            "# HELP cloudpulse_compliance_audits_total Total compliance audits executed.",
            "# TYPE cloudpulse_compliance_audits_total counter",
            f"cloudpulse_compliance_audits_total {self._audits_run}",
            "# HELP cloudpulse_drift_scans_total Total Terraform drift scans executed.",
            "# TYPE cloudpulse_drift_scans_total counter",
            f"cloudpulse_drift_scans_total {self._drift_scans}",
            "# HELP cloudpulse_alerts_generated_total Total operational alerts generated.",
            "# TYPE cloudpulse_alerts_generated_total counter",
            f"cloudpulse_alerts_generated_total {self._alerts_generated}",
            "# HELP cloudpulse_webhooks_dispatched_total Total webhook notifications dispatched.",
            "# TYPE cloudpulse_webhooks_dispatched_total counter",
            f"cloudpulse_webhooks_dispatched_total {self._webhooks_dispatched}",
            "# HELP cloudpulse_http_requests_total HTTP requests partitioned by method, route, and status.",
            "# TYPE cloudpulse_http_requests_total counter",
        ]
        with self._lock:
            for (method, route, status), count in sorted(self._http_requests.items()):
                lines.append(
                    f'cloudpulse_http_requests_total{{method="{method}",route="{route}",status="{status}"}} {count}'
                )
            for name, value in sorted(self._gauges.items()):
                lines.append(f"{name} {value}")
        return "\n".join(lines) + "\n"
