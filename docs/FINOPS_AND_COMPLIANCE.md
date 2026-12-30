# FinOps, Compliance, Drift &amp; SLA Reference

## 1. Policy-as-Code Rule Catalog

| Rule ID | Severity | Category | Check | Remediation |
| :--- | :--- | :--- | :--- | :--- |
| `FINOPS-001` | Medium | FinOps | Requires `environment`, `owner`, `cost_center`, `managed_by` tags | Enforce `common_tags` in Terraform modules |
| `FINOPS-002` | Medium | FinOps | `environment` tag must be `dev`, `staging`, or `prod` | Standardize environment naming |
| `SEC-001` | Critical | Security | `https_only == True` | Enforce HTTPS and TLS 1.2+ |
| `SEC-002` | Critical | Security | `public_access == False` | Move to private endpoints / VNet subnets |
| `SEC-003` | High | Security | `rbac_enabled == True` | Enable RBAC / IAM least privilege |
| `REL-001` | High | Reliability | `backup_enabled == True` on `prod` resources | Enable automated daily backups |
| `IAC-001` | Medium | Governance | `managed_by == "terraform"` on `prod` resources | Import resource into Terraform state |

---

## 2. FinOps Analytics &amp; Anomaly Detection

### Z-Score Cost Spike Detection
For a tenant's daily spend series $x_1, x_2, \dots, x_n$:
1. Compute mean daily spend $\mu$ and standard deviation $\sigma$.
2. For each day $i$, calculate $z_i = (x_i - \mu) / \sigma$.
3. Days with $z_i \ge 2.0$ are flagged as spend anomalies with the exact EUR delta above baseline.

### Right-Sizing Heuristics
Compute and database resources (`virtualMachines`, `RDS`, `SQL`, `ECS`, `Web/sites`) with:
- `monthly_cost_eur >= 100.0` AND
- `cpu_avg_pct < 15.0`

are flagged as over-provisioned, estimating **35% monthly and annualized savings** by downsizing one SKU tier.

---

## 3. Terraform Drift States
- **`in_sync`:** All tracked attributes (`sku`, `https_only`, `public_access`, `rbac_enabled`) match `desired_state`.
- **`drifted`:** One or more live attributes diverged due to out-of-band console changes; lists exact `desired` vs `actual` diffs.
- **`unmanaged`:** Shadow IT resource with no Terraform `desired_state`; suggests a `terraform import` command.

---

## 4. Composite Multi-AZ SLA Math
For an architecture with $k$ components in series, where component $i$ has single-instance availability $a_i \in (0, 1]$ and $r_i \ge 1$ parallel Multi-AZ replicas:
- Effective availability of component $i$: $A_i = 1 - (1 - a_i)^{r_i}$
- Composite availability: $A_{\text{total}} = \prod_{i=1}^{k} A_i$
- Monthly error budget (minutes): $(1 - A_{\text{total}}) \times 43{,}800$
- Annual error budget (minutes): $(1 - A_{\text{total}}) \times 525{,}600$
