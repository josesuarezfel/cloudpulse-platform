"""Policy-as-Code Cloud Governance & Compliance Evaluation Engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List

REQUIRED_TAGS = ("environment", "owner", "cost_center", "managed_by")
VALID_ENVIRONMENTS = {"dev", "staging", "prod"}


def evaluate_resource(resource: Dict[str, Any]) -> Dict[str, Any]:
    """Run all CloudPulse governance policies against a single cloud resource."""
    findings: List[Dict[str, str]] = []
    tags = resource.get("tags") or {}
    env = str(resource.get("environment", "")).lower()

    # FINOPS-001: Required FinOps tags
    missing = [t for t in REQUIRED_TAGS if not str(tags.get(t, "")).strip()]
    if missing:
        findings.append(
            {
                "rule_id": "FINOPS-001",
                "severity": "medium",
                "category": "FinOps",
                "message": f"Missing required FinOps tags: {', '.join(missing)}",
                "remediation": "Add all mandatory FinOps tags via Terraform common_tags.",
            }
        )

    # FINOPS-002: Valid environment tag
    tag_env = str(tags.get("environment", "")).strip().lower()
    if tag_env and tag_env not in VALID_ENVIRONMENTS:
        findings.append(
            {
                "rule_id": "FINOPS-002",
                "severity": "medium",
                "category": "FinOps",
                "message": f"Invalid environment tag '{tag_env}' (expected dev, staging, or prod).",
                "remediation": "Standardize the environment tag to dev, staging, or prod.",
            }
        )

    # SEC-001: HTTPS / TLS enforcement
    if not resource.get("https_only", True):
        findings.append(
            {
                "rule_id": "SEC-001",
                "severity": "critical",
                "category": "Security",
                "message": "HTTPS-only transport is disabled.",
                "remediation": "Enable https_only = true and enforce TLS 1.2+ in Terraform.",
            }
        )

    # SEC-002: Public internet exposure
    if resource.get("public_access", False):
        findings.append(
            {
                "rule_id": "SEC-002",
                "severity": "critical",
                "category": "Security",
                "message": "Resource exposes public network access.",
                "remediation": "Restrict network access to private endpoints / VNet subnets.",
            }
        )

    # SEC-003: RBAC authorization
    if not resource.get("rbac_enabled", True):
        findings.append(
            {
                "rule_id": "SEC-003",
                "severity": "high",
                "category": "Security",
                "message": "Role-Based Access Control (RBAC) is disabled.",
                "remediation": "Enable RBAC / IAM least-privilege roles and remove shared access keys.",
            }
        )

    # REL-001: Production backup policy
    if env == "prod" and not resource.get("backup_enabled", True):
        findings.append(
            {
                "rule_id": "REL-001",
                "severity": "high",
                "category": "Reliability",
                "message": "Automated backups are disabled on a production resource.",
                "remediation": "Enable automated daily snapshots / Azure Backup or AWS Backup vault.",
            }
        )

    # IAC-001: Production IaC management
    if env == "prod" and str(tags.get("managed_by", "")).strip().lower() != "terraform":
        findings.append(
            {
                "rule_id": "IAC-001",
                "severity": "medium",
                "category": "Governance",
                "message": "Production resource is not tagged as managed_by=terraform.",
                "remediation": "Import resource into Terraform state and enforce IaC workflows.",
            }
        )

    return {
        "resource_id": resource["id"],
        "name": resource["name"],
        "provider": resource["provider"],
        "resource_type": resource["resource_type"],
        "environment": resource.get("environment", "dev"),
        "compliant": len(findings) == 0,
        "findings": findings,
    }


def evaluate_tenant_compliance(resources: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluate all resources for a tenant and compute severity breakdown and score."""
    results = [evaluate_resource(r) for r in resources]
    total = len(results)
    compliant = sum(1 for r in results if r["compliant"])
    severity_counts = {"critical": 0, "high": 0, "medium": 0}

    for item in results:
        for finding in item["findings"]:
            sev = finding["severity"]
            if sev in severity_counts:
                severity_counts[sev] += 1

    score = round((compliant / total) * 100.0, 1) if total > 0 else 100.0
    return {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_resources": total,
        "compliant_resources": compliant,
        "non_compliant_resources": total - compliant,
        "compliance_score_pct": score,
        "severity_counts": severity_counts,
        "results": results,
    }
