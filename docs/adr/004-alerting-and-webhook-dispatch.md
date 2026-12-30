# ADR-004: Alerting Engine and Multi-Channel Webhook Dispatch

- **Status:** Accepted
- **Date:** 2026-12-30

## Context
Operations teams need proactive notifications in Microsoft Teams or Slack when critical security misconfigurations, Terraform drift, or FinOps cost spikes occur, rather than checking dashboards manually.

## Decision
Implement a pure `evaluate_alerts()` rule evaluator paired with a channel-aware webhook formatter (`teams` MessageCard, `slack` Block Kit, and generic `json`) and persistent `alerts` / `webhooks` tables in SQLite. Operators and admins can trigger evaluation, review delivery results, and acknowledge alerts with full audit logging.

## Consequences
- **Positive:** Integrates directly with enterprise ChatOps workflows (Teams/Slack) while remaining testable offline against a local mock HTTP receiver.
- **Trade-off:** Synchronous HTTP dispatch is simple and deterministic; for very large tenant counts, webhook delivery can be moved to an async background queue.
