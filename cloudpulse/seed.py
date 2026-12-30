"""Realistic multi-tenant Azure & AWS enterprise demo dataset seeder."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List

from cloudpulse.auth import hash_password
from cloudpulse.db import Database


def seed_database(db: Database) -> Dict[str, int]:
    """Populate default users, Azure + AWS tenants, cloud resources, and 30-day cost history."""
    if db.count_users() > 0:
        return {"users": db.count_users(), "tenants": len(db.list_tenants()), "resources": len(db.list_resources())}

    # 1. Default RBAC accounts
    default_users = [
        ("admin", "admin@cloudpulse.local", "Jose Suarez (Admin)", "admin", "admin123"),
        ("operator", "ops@cloudpulse.local", "Cloud Ops Engineer", "operator", "ops123"),
        ("viewer", "viewer@cloudpulse.local", "FinOps Auditor", "viewer", "viewer123"),
    ]
    for username, email, full_name, role, pwd in default_users:
        salt, digest = hash_password(pwd)
        db.create_user(username, email, full_name, role, salt, digest)

    # 2. Multi-cloud tenants
    tenants = [
        {
            "id": "azure-eu-prod",
            "name": "Canary Retail (Azure Production)",
            "provider": "azure",
            "region": "spaincentral",
            "monthly_budget_eur": 2400.0,
            "owner_email": "platform@canaryretail.es",
        },
        {
            "id": "aws-eu-platform",
            "name": "Atlantic Fintech (AWS Platform)",
            "provider": "aws",
            "region": "eu-west-1",
            "monthly_budget_eur": 1800.0,
            "owner_email": "sre@atlanticfintech.eu",
        },
    ]
    for t in tenants:
        db.upsert_tenant(t)

    # 3. Cloud Resources (deliberate mix of compliant, drift, idle/overprovisioned, and security findings)
    resources: List[Dict[str, Any]] = [
        {
            "id": "az-func-billing-01",
            "tenant_id": "azure-eu-prod",
            "name": "func-billing-automation-prod",
            "provider": "azure",
            "resource_type": "Microsoft.Web/sites",
            "region": "spaincentral",
            "environment": "prod",
            "sku": "EP1",
            "monthly_cost_eur": 198.50,
            "cpu_avg_pct": 42.0,
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "finops-team",
                "cost_center": "cc-101",
                "managed_by": "terraform",
            },
            "desired_state": {"sku": "EP1", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "az-kv-core-01",
            "tenant_id": "azure-eu-prod",
            "name": "kv-canaryretail-prod-01",
            "provider": "azure",
            "resource_type": "Microsoft.KeyVault/vaults",
            "region": "spaincentral",
            "environment": "prod",
            "sku": "Standard",
            "monthly_cost_eur": 24.00,
            "cpu_avg_pct": 18.0,
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "security-team",
                "cost_center": "cc-102",
                "managed_by": "terraform",
            },
            "desired_state": {"sku": "Standard", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "az-vm-erp-legacy",
            "tenant_id": "azure-eu-prod",
            "name": "vm-erp-reporting-02",
            "provider": "azure",
            "resource_type": "Microsoft.Compute/virtualMachines",
            "region": "spaincentral",
            "environment": "prod",
            "sku": "Standard_D8s_v5",
            "monthly_cost_eur": 412.00,
            "cpu_avg_pct": 6.4,
            "https_only": True,
            "public_access": True,
            "rbac_enabled": True,
            "backup_enabled": False,
            "tags": {
                "environment": "prod",
                "owner": "erp-ops",
            },
            "desired_state": {"sku": "Standard_D4s_v5", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "az-st-invoices",
            "tenant_id": "azure-eu-prod",
            "name": "stcanaryinvoicesprod",
            "provider": "azure",
            "resource_type": "Microsoft.Storage/storageAccounts",
            "region": "spaincentral",
            "environment": "prod",
            "sku": "Standard_ZRS",
            "monthly_cost_eur": 89.20,
            "cpu_avg_pct": 25.0,
            "https_only": False,
            "public_access": True,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "finops-team",
                "cost_center": "cc-101",
                "managed_by": "manual",
            },
            "desired_state": {"sku": "Standard_ZRS", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "az-sql-orders",
            "tenant_id": "azure-eu-prod",
            "name": "sql-orders-spaincentral",
            "provider": "azure",
            "resource_type": "Microsoft.Sql/servers/databases",
            "region": "spaincentral",
            "environment": "prod",
            "sku": "GP_Gen5_4",
            "monthly_cost_eur": 560.00,
            "cpu_avg_pct": 54.0,
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "data-platform",
                "cost_center": "cc-104",
                "managed_by": "terraform",
            },
            "desired_state": {"sku": "GP_Gen5_4", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "az-entra-intune-sync",
            "tenant_id": "azure-eu-prod",
            "name": "func-entra-intune-compliance",
            "provider": "azure",
            "resource_type": "Microsoft.Web/sites",
            "region": "spaincentral",
            "environment": "prod",
            "sku": "Y1",
            "monthly_cost_eur": 19.80,
            "cpu_avg_pct": 31.0,
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "modern-workplace",
                "cost_center": "cc-105",
                "managed_by": "terraform",
            },
            "desired_state": {"sku": "Y1", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        # AWS Tenant Resources
        {
            "id": "aws-ecs-payments",
            "tenant_id": "aws-eu-platform",
            "name": "ecs-payments-api-prod",
            "provider": "aws",
            "resource_type": "AWS::ECS::Service",
            "region": "eu-west-1",
            "environment": "prod",
            "sku": "Fargate-2vCPU",
            "monthly_cost_eur": 245.00,
            "cpu_avg_pct": 48.0,
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "payments-core",
                "cost_center": "cc-201",
                "managed_by": "terraform",
            },
            "desired_state": {"sku": "Fargate-2vCPU", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "aws-rds-ledger",
            "tenant_id": "aws-eu-platform",
            "name": "rds-ledger-eu-west-1",
            "provider": "aws",
            "resource_type": "AWS::RDS::DBInstance",
            "region": "eu-west-1",
            "environment": "prod",
            "sku": "db.m6i.xlarge",
            "monthly_cost_eur": 480.00,
            "cpu_avg_pct": 9.2,
            "https_only": True,
            "public_access": False,
            "rbac_enabled": True,
            "backup_enabled": True,
            "tags": {
                "environment": "prod",
                "owner": "payments-core",
                "cost_center": "cc-201",
                "managed_by": "terraform",
            },
            "desired_state": {"sku": "db.m6i.large", "https_only": True, "public_access": False, "rbac_enabled": True},
        },
        {
            "id": "aws-s3-exports",
            "tenant_id": "aws-eu-platform",
            "name": "s3-atlantic-temp-exports",
            "provider": "aws",
            "resource_type": "AWS::S3::Bucket",
            "region": "eu-west-1",
            "environment": "staging",
            "sku": "Standard",
            "monthly_cost_eur": 62.00,
            "cpu_avg_pct": 0.0,
            "https_only": True,
            "public_access": True,
            "rbac_enabled": False,
            "backup_enabled": False,
            "tags": {
                "environment": "staging",
                "owner": "analytics",
            },
            "desired_state": {},
        },
    ]
    for r in resources:
        db.upsert_resource(r)

    # 4. 21 days of realistic daily spend with 2 intentional cost anomalies
    today = date.today()
    for offset in range(20, -1, -1):
        d = (today - timedelta(days=offset)).isoformat()
        # Azure tenant spend (~68 EUR/day normal, spike on day -3)
        az_compute = 36.0 + (offset % 4) * 1.4 + (72.0 if offset == 3 else 0.0)
        az_data = 22.0 + (offset % 3) * 0.9
        az_net = 9.5 + (offset % 2) * 0.6
        db.upsert_cost_record("azure-eu-prod", d, "Compute & Functions", round(az_compute, 2))
        db.upsert_cost_record("azure-eu-prod", d, "Databases & Storage", round(az_data, 2))
        db.upsert_cost_record("azure-eu-prod", d, "Networking & Security", round(az_net, 2))

        # AWS tenant spend (~48 EUR/day normal, spike on day -1)
        aws_ecs = 24.0 + (offset % 3) * 1.1 + (55.0 if offset == 1 else 0.0)
        aws_rds = 18.5 + (offset % 2) * 0.7
        aws_s3 = 5.2 + (offset % 4) * 0.3
        db.upsert_cost_record("aws-eu-platform", d, "ECS Fargate", round(aws_ecs, 2))
        db.upsert_cost_record("aws-eu-platform", d, "RDS PostgreSQL", round(aws_rds, 2))
        db.upsert_cost_record("aws-eu-platform", d, "S3 & Networking", round(aws_s3, 2))

    db.log_activity("system", "seed_initialized", "all", "Loaded multi-cloud Azure & AWS demo dataset")
    return {"users": len(default_users), "tenants": len(tenants), "resources": len(resources)}
