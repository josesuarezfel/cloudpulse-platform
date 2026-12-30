# ADR-003: Stateless HMAC-SHA256 JWT &amp; RBAC Enforcement

- **Status:** Accepted
- **Date:** 2026-12-30

## Context
Cloud governance consoles are used by multiple personas (FinOps auditors, DevOps operators, and platform admins) with different risk profiles.

## Decision
Implement stateless HS256 JWT authentication paired with a 3-tier RBAC permission matrix (`viewer`, `operator`, `admin`) enforced centrally in `CloudPulseHandler._require_auth()`.

## Consequences
- **Positive:** Horizontally scalable across multiple replicas (Container Apps / ECS / Kubernetes HPA) with no shared session store required, and every sensitive write is logged to `activity_logs`.
- **Trade-off:** Token revocation before expiry requires short TTLs or rotating `CLOUDPULSE_JWT_SECRET`.
