# ADR-005: Pluggable Cloud Provider Connectors

- **Status:** Accepted
- **Date:** 2026-12-30

## Context
CloudPulse must support both Microsoft Azure and AWS inventory/cost ingestion while remaining 100% runnable offline for local development, demos, and CI pipelines without live cloud credentials.

## Decision
Define a `CloudConnector` abstract base class (`health_check`, `sync_resources`, `sync_costs`) managed by `ConnectorRegistry`. `AzureConnector` and `AWSConnector` inspect standard provider environment variables to select `live` vs `demo` mode automatically.

## Consequences
- **Positive:** Adding GCP or custom on-premises inventory sources requires only implementing `CloudConnector` and registering it in `create_server()`. CI tests remain fast and deterministic without cloud account lock-in.
