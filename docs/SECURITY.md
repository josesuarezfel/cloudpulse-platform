# Security Architecture &amp; Hardening

CloudPulse Platform applies defense-in-depth across application authentication, container runtime, and cloud infrastructure provisioning.

## 1. Application Authentication &amp; RBAC
- **Password Storage:** Passwords are never stored in plaintext. Each user receives a random 128-bit salt (`secrets.token_hex(16)`) hashed with **PBKDF2-HMAC-SHA256** (150,000 iterations) and compared in constant time via `hmac.compare_digest`.
- **Stateless JWT Tokens:** Tokens are signed with HMAC-SHA256 (`HS256`) and validated for signature integrity and `exp` expiration on every protected request. Set a high-entropy `CLOUDPULSE_JWT_SECRET` in production.
- **Least-Privilege RBAC:**
  - `viewer`: read-only access to dashboards and SLA calculations.
  - `operator`: can trigger compliance audits and add/update resources.
  - `admin`: full administrative access including resource deletion.
- **HTTP Security Headers:** Every response includes `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.
- **Static Path Traversal Protection:** Static file resolution verifies that resolved paths stay strictly inside `web/`.

## 2. Container &amp; Kubernetes Hardening
- **Non-Root Execution:** Both `Dockerfile` (`USER cloudpulse`) and `infra/k8s/cloudpulse-stack.yaml` (`runAsNonRoot: true`) prevent root container execution.
- **Resource Quotas &amp; Probes:** Kubernetes manifests enforce CPU/memory requests and limits alongside HTTP liveness and readiness probes on `/api/health`.
- **Secret Management:** Production JWT secrets are injected via Kubernetes `secretKeyRef` or Azure Key Vault / AWS Secrets Manager rather than committed to Git.

## 3. Cloud Infrastructure Security (Terraform)
- **Azure Module (`infra/terraform/modules/azure-cloudpulse`):**
  - Uses **System-Assigned Managed Identity** on Azure Container Apps.
  - Enables **Azure RBAC** on Key Vault (`rbac_authorization_enabled = true`) and grants only `Key Vault Secrets User`.
  - Enables Key Vault purge protection automatically in `prod`.
- **AWS Module (`infra/terraform/modules/aws-cloudpulse`):**
  - Runs ECS tasks on serverless **Fargate** with a dedicated IAM execution role (`AmazonECSTaskExecutionRolePolicy`) and centralized CloudWatch Logs retention.
