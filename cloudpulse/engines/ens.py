"""Motor de cumplimiento ENS (Esquema Nacional de Seguridad, RD 311/2022) por niveles: basico, medio y alto."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List

VALID_ENS_LEVELS = ("basico", "medio", "alto")


def _extract_ens_posture(resource: Dict[str, Any]) -> Dict[str, Any]:
    """Deriva indicadores ENS a partir de los atributos y etiquetas del recurso."""
    tags = resource.get("tags") or {}
    env = str(resource.get("environment", "dev")).lower()
    sku = str(resource.get("sku", "")).upper()
    desired = resource.get("desired_state") or {}

    return {
        "env": env,
        "has_owner_and_env": bool(str(tags.get("owner", "")).strip() and str(tags.get("environment", "")).strip()),
        "rbac_enabled": bool(resource.get("rbac_enabled", True)),
        "https_only": bool(resource.get("https_only", True)),
        "public_access": bool(resource.get("public_access", False)),
        "backup_enabled": bool(resource.get("backup_enabled", True)),
        "managed_by_iac": str(tags.get("managed_by", "")).strip().lower() == "terraform",
        "mfa_enforced": bool(resource.get("mfa_enforced", resource.get("rbac_enabled", True))),
        "encryption_at_rest": bool(resource.get("encryption_at_rest", True)),
        "conditional_access": bool(resource.get("conditional_access", resource.get("rbac_enabled", True) and not resource.get("public_access", False))),
        "log_retention_days": int(resource.get("log_retention_days", 90 if env == "prod" else 30)),
        "private_endpoint": bool(resource.get("private_endpoint", not resource.get("public_access", False))),
        "cmk_encryption": bool(resource.get("cmk_encryption", "keyvault" in str(resource.get("resource_type", "")).lower())),
        "geo_redundant_backup": bool(resource.get("geo_redundant_backup", "ZRS" in sku or "GRS" in sku)),
        "multi_az": bool(resource.get("multi_az", "ZRS" in sku or "EP" in sku or "FARGATE" in sku)),
        "has_desired_state": bool(desired),
    }


def _evaluate_controls_for_resource(resource: Dict[str, Any], level: str) -> List[Dict[str, Any]]:
    """Evalua los controles ENS aplicables al nivel indicado (acumulativo: basico < medio < alto)."""
    p = _extract_ens_posture(resource)
    checks: List[Dict[str, Any]] = []

    def add(code: str, lvl: str, domain: str, title: str, passed: bool, remediation: str) -> None:
        checks.append(
            {
                "ens_code": code,
                "level": lvl,
                "domain": domain,
                "title": title,
                "passed": passed,
                "remediation": "" if passed else remediation,
            }
        )

    # --- NIVEL BASICO (RD 311/2022) ---
    add(
        "[op.exp.1]",
        "basico",
        "Marco Operacional",
        "Inventario de activos con propietario y entorno",
        p["has_owner_and_env"],
        "Asignar etiquetas obligatorias owner y environment en Terraform.",
    )
    add(
        "[op.acc.1]",
        "basico",
        "Control de Acceso",
        "Identificacion y control de acceso basado en roles (RBAC)",
        p["rbac_enabled"],
        "Habilitar RBAC en Azure/AWS y desactivar claves compartidas.",
    )
    add(
        "[op.acc.5]",
        "basico",
        "Control de Acceso",
        "Autenticacion multifactor (MFA) en accesos privilegiados",
        p["mfa_enforced"],
        "Activar MFA obligatorio en Microsoft Entra ID / AWS IAM.",
    )
    add(
        "[mp.com.2]",
        "basico",
        "Comunicaciones",
        "Proteccion de la confidencialidad en transito (HTTPS / TLS)",
        p["https_only"],
        "Forzar https_only = true y TLS 1.2 como minimo.",
    )
    add(
        "[mp.info.6]",
        "basico",
        "Informacion",
        "Copias de seguridad automatizadas habilitadas",
        p["backup_enabled"],
        "Habilitar copias de seguridad diarias en Azure Backup o AWS Backup.",
    )
    add(
        "[op.exp.8]",
        "basico",
        "Explotacion",
        "Registro de actividad habilitado (>= 30 dias)",
        p["log_retention_days"] >= 30,
        "Configurar Log Analytics / CloudWatch con retencion minima de 30 dias.",
    )

    if level in ("medio", "alto"):
        # --- NIVEL MEDIO (acumulativo sobre Basico) ---
        add(
            "[mp.com.4]",
            "medio",
            "Comunicaciones",
            "Segregacion de redes y bloqueo de acceso publico directo",
            not p["public_access"],
            "Deshabilitar public_access y mover el recurso a subred privada / VNet.",
        )
        add(
            "[mp.si.2]",
            "medio",
            "Servicios",
            "Cifrado de datos en reposo verificado",
            p["encryption_at_rest"],
            "Activar cifrado en reposo en almacenamiento y bases de datos.",
        )
        add(
            "[op.exp.3]",
            "medio",
            "Explotacion",
            "Gestion de la configuracion controlada por IaC (Terraform)",
            p["managed_by_iac"] and p["has_desired_state"],
            "Importar el recurso en Terraform y etiquetar managed_by=terraform.",
        )
        add(
            "[op.acc.4]",
            "medio",
            "Control de Acceso",
            "Acceso condicional (Conditional Access) y minimo privilegio",
            p["conditional_access"],
            "Aplicar politicas de Conditional Access en Entra ID y restringir red.",
        )
        add(
            "[op.exp.8-M]",
            "medio",
            "Explotacion",
            "Retencion ampliada de logs de auditoria (>= 90 dias)",
            p["log_retention_days"] >= 90,
            "Aumentar retention_in_days a 90 dias o mas en Log Analytics.",
        )

    if level == "alto":
        # --- NIVEL ALTO (acumulativo sobre Basico + Medio) ---
        add(
            "[mp.com.3]",
            "alto",
            "Comunicaciones",
            "Aislamiento estricto con Private Endpoint / red privada dedicada",
            p["private_endpoint"] and p["https_only"],
            "Desplegar Private Endpoint dedicado y desactivar endpoints publicos.",
        )
        add(
            "[mp.si.2-A]",
            "alto",
            "Servicios",
            "Cifrado con clave gestionada por el cliente (CMK en Key Vault)",
            p["cmk_encryption"],
            "Configurar Customer-Managed Keys (CMK) en Azure Key Vault / AWS KMS.",
        )
        add(
            "[mp.info.6-A]",
            "alto",
            "Informacion",
            "Copias de seguridad geo-redundantes o inmutables (ZRS/GRS)",
            p["geo_redundant_backup"],
            "Migrar replicacion de backups y almacenamiento a ZRS o GRS inmutable.",
        )
        add(
            "[op.exp.8-A]",
            "alto",
            "Explotacion",
            "Retencion de evidencias y SIEM (>= 365 dias)",
            p["log_retention_days"] >= 365,
            "Archivar logs de auditoria durante al menos 365 dias en SIEM / Storage inmutable.",
        )
        add(
            "[op.cont.2]",
            "alto",
            "Continuidad",
            "Alta disponibilidad Multi-AZ y plan de continuidad",
            p["multi_az"],
            "Desplegar el servicio con redundancia de zona (Multi-AZ / ZRS).",
        )

    return checks


def evaluate_ens(resources: Iterable[Dict[str, Any]], level: str = "medio") -> Dict[str, Any]:
    """Evalua todos los recursos de un tenant para un nivel ENS especifico (basico, medio o alto)."""
    lvl = level.lower().strip()
    if lvl not in VALID_ENS_LEVELS:
        raise ValueError(f"Nivel ENS invalido '{level}'. Valores validos: basico, medio, alto.")

    res_list = list(resources)
    resource_reports: List[Dict[str, Any]] = []
    total_checks = 0
    passed_checks = 0

    for res in res_list:
        checks = _evaluate_controls_for_resource(res, lvl)
        res_passed = sum(1 for c in checks if c["passed"])
        total_checks += len(checks)
        passed_checks += res_passed
        failed_checks = [c for c in checks if not c["passed"]]
        resource_reports.append(
            {
                "resource_id": res["id"],
                "name": res["name"],
                "provider": res["provider"],
                "resource_type": res["resource_type"],
                "passed_controls": res_passed,
                "total_controls": len(checks),
                "compliant": len(failed_checks) == 0,
                "checks": checks,
                "failed_checks": failed_checks,
            }
        )

    score = round((passed_checks / total_checks) * 100.0, 1) if total_checks > 0 else 100.0
    compliant_resources = sum(1 for r in resource_reports if r["compliant"])

    return {
        "framework": "ENS (RD 311/2022)",
        "level": lvl,
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_resources": len(resource_reports),
        "compliant_resources": compliant_resources,
        "total_checks": total_checks,
        "passed_checks": passed_checks,
        "failed_checks": total_checks - passed_checks,
        "compliance_score_pct": score,
        "results": resource_reports,
    }


def evaluate_ens_all_levels(resources: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Evalua los 3 niveles ENS (basico, medio y alto) por separado para comparativa inmediata."""
    res_list = list(resources)
    by_level = {lvl: evaluate_ens(res_list, lvl) for lvl in VALID_ENS_LEVELS}
    return {
        "framework": "ENS (RD 311/2022)",
        "summary": {
            lvl: {
                "compliance_score_pct": rep["compliance_score_pct"],
                "passed_checks": rep["passed_checks"],
                "total_checks": rep["total_checks"],
                "failed_checks": rep["failed_checks"],
                "compliant_resources": rep["compliant_resources"],
                "total_resources": rep["total_resources"],
            }
            for lvl, rep in by_level.items()
        },
        "levels": by_level,
    }


def export_ens_csv(tenant: Dict[str, Any], ens_report: Dict[str, Any]) -> str:
    """Exporta la evaluacion ENS de un nivel en formato CSV listo para auditoria."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "tenant_id",
            "ens_level",
            "resource_name",
            "provider",
            "ens_code",
            "control_level",
            "domain",
            "title",
            "status",
            "remediation",
        ]
    )
    for res in ens_report.get("results", []):
        for chk in res.get("checks", []):
            writer.writerow(
                [
                    tenant["id"],
                    ens_report["level"],
                    res["name"],
                    res["provider"],
                    chk["ens_code"],
                    chk["level"],
                    chk["domain"],
                    chk["title"],
                    "PASS" if chk["passed"] else "FAIL",
                    chk["remediation"],
                ]
            )
    return buf.getvalue()
