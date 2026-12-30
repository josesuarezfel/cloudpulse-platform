"""Abstract base interface and registry for pluggable cloud provider connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class CloudConnector(ABC):
    """Base contract implemented by all cloud provider connectors."""

    provider: str = "unknown"

    def __init__(self, mode: str = "demo") -> None:
        self.mode = mode

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Return connector connectivity status and active mode."""

    @abstractmethod
    def sync_resources(self, tenant_id: str, region: str) -> List[Dict[str, Any]]:
        """Fetch cloud resource inventory for the given tenant."""

    @abstractmethod
    def sync_costs(self, tenant_id: str, days: int = 7) -> List[Dict[str, Any]]:
        """Fetch daily service-level cost records for the given tenant."""


class ConnectorRegistry:
    """Registry mapping provider names ('azure', 'aws') to active connectors."""

    def __init__(self) -> None:
        self._connectors: Dict[str, CloudConnector] = {}

    def register(self, connector: CloudConnector) -> None:
        self._connectors[connector.provider.lower()] = connector

    def get(self, provider: str) -> Optional[CloudConnector]:
        return self._connectors.get(provider.lower())

    def list_status(self) -> List[Dict[str, Any]]:
        return [conn.health_check() for conn in self._connectors.values()]
