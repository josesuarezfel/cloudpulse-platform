"""Pluggable multi-cloud connectors for Microsoft Azure and AWS."""

from cloudpulse.connectors.aws import AWSConnector
from cloudpulse.connectors.azure import AzureConnector
from cloudpulse.connectors.base import CloudConnector, ConnectorRegistry

__all__ = ["CloudConnector", "ConnectorRegistry", "AzureConnector", "AWSConnector"]
