# ADR-001: Zero-Dependency Python 3.12 Core

- **Status:** Accepted
- **Date:** 2026-12-30

## Context
Internal cloud operations tools often fail to run cleanly across developer laptops, air-gapped environments, and CI runners due to fragile transitive dependency trees.

## Decision
Build the CloudPulse runtime core (HTTP server, SQLite WAL persistence, PBKDF2/JWT auth, Prometheus exposition, and all four domain engines) exclusively on the Python 3.12 standard library.

## Consequences
- **Positive:** Instant local startup (`python3 -m cloudpulse serve`), tiny Docker image footprint, zero supply-chain CVE surface from third-party Python packages, and sub-second CI test execution.
- **Trade-off:** For high-concurrency production scale (>1,000 req/s), the transport layer in `server.py` can be swapped for an ASGI framework (FastAPI + Uvicorn + PostgreSQL) without touching any module in `cloudpulse/engines/`.
