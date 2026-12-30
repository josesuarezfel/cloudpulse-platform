"""CLI entrypoint for CloudPulse Platform (serve, seed, audit, drift)."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from cloudpulse.config import AppConfig
from cloudpulse.db import Database
from cloudpulse.engines.compliance import evaluate_tenant_compliance
from cloudpulse.engines.drift import detect_drift
from cloudpulse.engines.ens import evaluate_ens, evaluate_ens_all_levels
from cloudpulse.seed import seed_database
from cloudpulse.server import create_server

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main() -> int:
    parser = argparse.ArgumentParser(description="CloudPulse Platform CLI")
    sub = parser.add_subparsers(dest="command")

    serve_p = sub.add_parser("serve", help="Start the CloudPulse web & API server")
    serve_p.add_argument("--host", default=None, help="Bind host (default: 0.0.0.0)")
    serve_p.add_argument("--port", type=int, default=None, help="Bind port (default: 8080)")

    sub.add_parser("seed", help="Seed demo Azure & AWS multi-tenant data")

    audit_p = sub.add_parser("audit", help="Run a CLI compliance audit for a tenant")
    audit_p.add_argument("--tenant", default="azure-eu-prod", help="Tenant ID")

    drift_p = sub.add_parser("drift", help="Run a CLI Terraform drift scan for a tenant")
    drift_p.add_argument("--tenant", default="azure-eu-prod", help="Tenant ID")

    ens_p = sub.add_parser("ens", help="Run an ENS (RD 311/2022) compliance audit by level")
    ens_p.add_argument("--tenant", default="azure-eu-prod", help="Tenant ID")
    ens_p.add_argument("--level", default="all", choices=["basico", "medio", "alto", "all"], help="ENS level")

    args = parser.parse_args()
    cfg = AppConfig.from_env()
    cmd = args.command or "serve"

    if cmd == "seed":
        db = Database(cfg.db_path)
        summary = seed_database(db)
        print(json.dumps(summary, indent=2))
        return 0

    if cmd == "audit":
        db = Database(cfg.db_path)
        seed_database(db)
        report = evaluate_tenant_compliance(db.list_resources(args.tenant))
        print(json.dumps(report, indent=2))
        return 0 if report["severity_counts"]["critical"] == 0 else 2

    if cmd == "drift":
        db = Database(cfg.db_path)
        seed_database(db)
        report = detect_drift(db.list_resources(args.tenant))
        print(json.dumps(report, indent=2))
        return 0 if report["counts"]["drifted"] == 0 else 2

    if cmd == "ens":
        db = Database(cfg.db_path)
        seed_database(db)
        res_list = db.list_resources(args.tenant)
        if args.level == "all":
            report = evaluate_ens_all_levels(res_list)
            print(json.dumps(report["summary"], indent=2))
            return 0
        report = evaluate_ens(res_list, args.level)
        print(json.dumps(report, indent=2))
        return 0 if report["failed_checks"] == 0 else 2

    if cmd == "serve":
        if args.host or args.port:
            cfg = AppConfig(
                host=args.host or cfg.host,
                port=args.port or cfg.port,
                db_path=cfg.db_path,
                jwt_secret=cfg.jwt_secret,
                jwt_ttl_seconds=cfg.jwt_ttl_seconds,
                environment=cfg.environment,
                seed_on_empty=cfg.seed_on_empty,
            )
        srv = create_server(cfg)
        print(f"CloudPulse Platform running at http://{cfg.host}:{cfg.port}")
        print("Demo logins: admin/admin123 | operator/ops123 | viewer/viewer123")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down CloudPulse...")
            srv.shutdown()
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
