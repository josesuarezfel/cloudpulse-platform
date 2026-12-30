(() => {
  "use strict";

  let token = localStorage.getItem("cp_token") || "";
  let currentUser = null;
  let currentTenantId = "";
  let currentOverview = null;
  let currentResources = [];

  const loginView = document.getElementById("loginView");
  const appView = document.getElementById("appView");
  const loginForm = document.getElementById("loginForm");
  const loginError = document.getElementById("loginError");
  const usernameInput = document.getElementById("usernameInput");
  const passwordInput = document.getElementById("passwordInput");
  const tenantSelect = document.getElementById("tenantSelect");
  const userBadge = document.getElementById("userBadge");
  const syncCloudBtn = document.getElementById("syncCloudBtn");
  const runAuditBtn = document.getElementById("runAuditBtn");
  const exportReportBtn = document.getElementById("exportReportBtn");
  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const logoutBtn = document.getElementById("logoutBtn");
  const openAddResourceBtn = document.getElementById("openAddResourceBtn");
  const resourceModal = document.getElementById("resourceModal");
  const resourceForm = document.getElementById("resourceForm");
  const closeModalBtn = document.getElementById("closeModalBtn");
  const findingsSearch = document.getElementById("findingsSearch");
  const severityFilter = document.getElementById("severityFilter");
  const inventorySearch = document.getElementById("inventorySearch");
  const evaluateAlertsBtn = document.getElementById("evaluateAlertsBtn");
  const webhookForm = document.getElementById("webhookForm");
  const toastEl = document.getElementById("toast");

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.remove("hidden");
    setTimeout(() => toastEl.classList.add("hidden"), 2800);
  }

  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // Theme Toggle
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    themeToggleBtn.textContent = theme === "dark" ? "Light" : "Dark";
    localStorage.setItem("cp_theme", theme);
  }
  applyTheme(localStorage.getItem("cp_theme") || "dark");
  themeToggleBtn.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
  });

  async function api(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(path, { ...options, headers });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  async function downloadAuthenticatedFile(path, filename, openInTab = false) {
    const res = await fetch(path, { headers: { Authorization: `Bearer ${token}` } });
    if (!res.ok) throw new Error(`Export failed (HTTP ${res.status})`);
    const text = await res.text();
    const ctype = res.headers.get("Content-Type") || "text/plain";
    const blob = new Blob([text], { type: ctype });
    const url = URL.createObjectURL(blob);
    if (openInTab) {
      window.open(url, "_blank");
    } else {
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
    }
  }

  // Demo credential pills
  document.querySelectorAll(".pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      usernameInput.value = btn.dataset.user;
      passwordInput.value = btn.dataset.pass;
    });
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.classList.add("hidden");
    try {
      const res = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          username: usernameInput.value.trim(),
          password: passwordInput.value,
        }),
      });
      token = res.token;
      currentUser = res.user;
      localStorage.setItem("cp_token", token);
      await bootConsole();
    } catch (err) {
      loginError.textContent = err.message;
      loginError.classList.remove("hidden");
    }
  });

  logoutBtn.addEventListener("click", () => {
    token = "";
    currentUser = null;
    localStorage.removeItem("cp_token");
    appView.classList.add("hidden");
    loginView.classList.remove("hidden");
  });

  async function bootConsole() {
    try {
      const me = await api("/api/auth/me");
      currentUser = me.user;
      userBadge.textContent = `${currentUser.sub} (${currentUser.role})`;
      const isViewer = currentUser.role === "viewer";
      runAuditBtn.disabled = isViewer;
      syncCloudBtn.disabled = isViewer;
      evaluateAlertsBtn.disabled = isViewer;
      openAddResourceBtn.classList.toggle("hidden", isViewer);
      webhookForm.classList.toggle("hidden", isViewer);

      const tRes = await api("/api/tenants");
      tenantSelect.innerHTML = tRes.tenants
        .map((t) => `<option value="${esc(t.id)}">${esc(t.name)}</option>`)
        .join("");

      currentTenantId = tRes.tenants[0]?.id || "";
      loginView.classList.add("hidden");
      appView.classList.remove("hidden");
      if (currentTenantId) await loadOverview();
      initSlaDefaults();
    } catch {
      token = "";
      localStorage.removeItem("cp_token");
      loginView.classList.remove("hidden");
      appView.classList.add("hidden");
    }
  }

  tenantSelect.addEventListener("change", () => {
    currentTenantId = tenantSelect.value;
    loadOverview();
  });

  async function loadOverview() {
    currentOverview = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/overview`);
    renderKpis(currentOverview);
    renderFinops(currentOverview.finops);
    renderCompliance(currentOverview.compliance, currentOverview.recent_audits);
    renderAlerts(currentOverview.alerts || []);
    renderDrift(currentOverview.drift);
    await loadWebhooks();
    await loadInventory();
    await loadEns();
  }

  let currentEnsData = null;
  const ensLevelSelect = document.getElementById("ensLevelSelect");

  async function loadEns() {
    currentEnsData = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/ens?level=all`);
    const s = currentEnsData.summary;
    document.getElementById("ensScoreBasico").textContent = `${s.basico.compliance_score_pct}%`;
    document.getElementById("ensSubBasico").textContent = `${s.basico.passed_checks}/${s.basico.total_checks} controles OK`;
    document.getElementById("ensScoreMedio").textContent = `${s.medio.compliance_score_pct}%`;
    document.getElementById("ensSubMedio").textContent = `${s.medio.passed_checks}/${s.medio.total_checks} controles OK`;
    document.getElementById("ensScoreAlto").textContent = `${s.alto.compliance_score_pct}%`;
    document.getElementById("ensSubAlto").textContent = `${s.alto.passed_checks}/${s.alto.total_checks} controles OK`;
    renderEnsTable();
  }

  function renderEnsTable() {
    if (!currentEnsData) return;
    const lvl = ensLevelSelect.value || "medio";
    const rep = currentEnsData.levels[lvl];
    const rows = [];
    for (const r of rep.results) {
      for (const c of r.checks) {
        rows.push(`
          <tr>
            <td><code>${esc(c.ens_code)}</code></td>
            <td><span class="badge badge-${c.level === "alto" ? "critical" : c.level === "medio" ? "high" : "medium"}">${esc(c.level.toUpperCase())}</span></td>
            <td><strong>${esc(r.name)}</strong></td>
            <td>${esc(c.title)}</td>
            <td><span class="badge badge-${c.passed ? "ok" : "critical"}">${c.passed ? "PASS" : "FAIL"}</span></td>
            <td class="muted">${esc(c.remediation || "Conforme")}</td>
          </tr>`);
      }
    }
    document.getElementById("ensTable").innerHTML =
      `<table><thead><tr><th>Codigo ENS</th><th>Nivel</th><th>Recurso</th><th>Medida</th><th>Estado</th><th>Remediacion</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
  }

  ensLevelSelect.addEventListener("change", renderEnsTable);
  document.getElementById("exportEnsCsvBtn").addEventListener("click", () => {
    const lvl = ensLevelSelect.value || "medio";
    downloadAuthenticatedFile(
      `/api/tenants/${encodeURIComponent(currentTenantId)}/export/ens.csv?level=${encodeURIComponent(lvl)}`,
      `${currentTenantId}-ens-${lvl}.csv`
    ).catch((err) => showToast(err.message));
  });

  function renderKpis(data) {
    const c = data.compliance;
    const f = data.finops;
    const d = data.drift;

    document.getElementById("kpiCompliance").textContent = `${c.compliance_score_pct}%`;
    document.getElementById("kpiComplianceSub").textContent =
      `${c.compliant_resources}/${c.total_resources} compliant (${c.severity_counts.critical} critical)`;

    document.getElementById("kpiSpend").textContent = `${f.projected_monthly_eur} EUR`;
    document.getElementById("kpiSpendSub").textContent =
      `${f.budget_utilization_pct}% of ${f.monthly_budget_eur} EUR budget`;

    document.getElementById("kpiSavings").textContent = `${f.potential_annual_savings_eur} EUR`;
    document.getElementById("kpiSavingsSub").textContent =
      `${f.recommendations.length} right-sizing opportunity(ies)`;

    document.getElementById("kpiDrift").textContent = `${d.sync_pct}%`;
    document.getElementById("kpiDriftSub").textContent =
      `${d.counts.drifted} drifted, ${d.counts.unmanaged} unmanaged`;

    document.getElementById("alertsCountPill").textContent = String(data.unacknowledged_alerts || 0);
  }

  function renderFinops(f) {
    document.getElementById("anomalyBadge").textContent = `${f.anomalies.length} anomaly(ies)`;
    const series = f.daily_series || [];
    const anomalyDates = new Set(f.anomalies.map((a) => a.date));
    const maxVal = Math.max(...series.map((s) => s.amount_eur), 1);
    const w = 640;
    const h = 190;
    const barW = Math.max(12, Math.floor((w - 30) / Math.max(series.length, 1)) - 6);

    const bars = series
      .map((pt, i) => {
        const bh = Math.max(4, Math.round((pt.amount_eur / maxVal) * (h - 36)));
        const x = 16 + i * (barW + 6);
        const y = h - 22 - bh;
        const fill = anomalyDates.has(pt.date) ? "#ef4444" : "#3b82f6";
        return `
          <g>
            <rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="4" fill="${fill}">
              <title>${pt.date}: ${pt.amount_eur} EUR</title>
            </rect>
            ${i % 4 === 0 ? `<text x="${x}" y="${h - 6}" fill="#94a3b8" font-size="10">${pt.date.slice(5)}</text>` : ""}
          </g>`;
      })
      .join("");

    document.getElementById("costChart").innerHTML =
      `<svg viewBox="0 0 ${w} ${h}" width="100%" height="190">${bars}</svg>`;

    const maxSvc = Math.max(...f.service_breakdown.map((s) => s.total_eur), 1);
    document.getElementById("serviceBreakdown").innerHTML = f.service_breakdown
      .map((s) => {
        const pct = Math.round((s.total_eur / maxSvc) * 100);
        return `
          <div class="bar-row">
            <div class="bar-top"><span>${esc(s.service)}</span><strong>${s.total_eur} EUR</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          </div>`;
      })
      .join("");

    const recBox = document.getElementById("recommendationsBox");
    if (!f.recommendations.length) {
      recBox.innerHTML = '<p class="muted">No underutilized resources found. Great FinOps hygiene!</p>';
    } else {
      recBox.innerHTML = `
        <table>
          <thead><tr><th>Resource</th><th>Current SKU</th><th>Avg CPU</th><th>Est. Savings / Mo</th><th>Action</th></tr></thead>
          <tbody>
            ${f.recommendations
              .map(
                (r) => `
              <tr>
                <td><strong>${esc(r.resource_name)}</strong></td>
                <td><code>${esc(r.current_sku)}</code></td>
                <td>${r.cpu_avg_pct}%</td>
                <td class="accent-green"><strong>${r.estimated_monthly_savings_eur} EUR</strong></td>
                <td>${esc(r.action)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>`;
    }
  }

  function renderCompliance(c, audits) {
    document.getElementById("severitySummary").textContent =
      `Critical: ${c.severity_counts.critical} | High: ${c.severity_counts.high} | Medium: ${c.severity_counts.medium}`;

    const q = (findingsSearch.value || "").trim().toLowerCase();
    const sev = severityFilter.value;
    const rows = [];
    for (const r of c.results) {
      for (const f of r.findings) {
        if (sev !== "all" && f.severity !== sev) continue;
        const hay = `${f.rule_id} ${r.name} ${f.message}`.toLowerCase();
        if (q && !hay.includes(q)) continue;
        rows.push(`
          <tr>
            <td><code>${esc(f.rule_id)}</code></td>
            <td><span class="badge badge-${esc(f.severity)}">${esc(f.severity)}</span></td>
            <td><strong>${esc(r.name)}</strong></td>
            <td>${esc(f.message)}</td>
            <td class="muted">${esc(f.remediation)}</td>
          </tr>`);
      }
    }

    document.getElementById("findingsTable").innerHTML = rows.length
      ? `<table><thead><tr><th>Rule</th><th>Severity</th><th>Resource</th><th>Finding</th><th>Remediation</th></tr></thead><tbody>${rows.join("")}</tbody></table>`
      : '<p class="muted">No matching findings.</p>';

    document.getElementById("auditsHistory").innerHTML = audits.length
      ? `<table><thead><tr><th>Run ID</th><th>Triggered By</th><th>Score</th><th>Critical</th><th>Timestamp</th></tr></thead><tbody>
          ${audits
            .map(
              (a) => `<tr><td>#${a.id}</td><td>${esc(a.triggered_by)}</td><td><strong>${a.compliance_score_pct}%</strong></td><td>${a.critical_findings}</td><td class="muted">${esc(a.created_at.slice(0, 19).replace("T", " "))}</td></tr>`
            )
            .join("")}
        </tbody></table>`
      : '<p class="muted">No audit runs persisted yet. Click "Run Compliance Audit".</p>';
  }

  findingsSearch.addEventListener("input", () => {
    if (currentOverview) renderCompliance(currentOverview.compliance, currentOverview.recent_audits);
  });
  severityFilter.addEventListener("change", () => {
    if (currentOverview) renderCompliance(currentOverview.compliance, currentOverview.recent_audits);
  });

  function renderAlerts(alerts) {
    const box = document.getElementById("alertsList");
    const canAck = currentUser && currentUser.role !== "viewer";
    if (!alerts.length) {
      box.innerHTML = '<p class="muted">No alerts recorded yet. Click "Evaluate & Dispatch" to run alert rules.</p>';
      return;
    }
    box.innerHTML = alerts
      .map(
        (a) => `
      <div class="drift-item">
        <div class="drift-top">
          <div>
            <span class="badge badge-${esc(a.severity)}">${esc(a.severity)}</span>
            <strong style="margin-left:6px;">${esc(a.title)}</strong>
          </div>
          ${
            a.acknowledged
              ? `<span class="badge badge-ok">Ack by ${esc(a.acknowledged_by)}</span>`
              : canAck
              ? `<button class="btn btn-ghost btn-sm ack-btn" data-id="${a.id}">Acknowledge</button>`
              : `<span class="badge badge-warning">Open</span>`
          }
        </div>
        <div class="muted">${esc(a.details)}</div>
      </div>`
      )
      .join("");

    box.querySelectorAll(".ack-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api(`/api/alerts/${btn.dataset.id}/ack`, { method: "POST", body: "{}" });
          showToast(`Alert #${btn.dataset.id} acknowledged`);
          await loadOverview();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function loadWebhooks() {
    const res = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/webhooks`);
    const canDel = currentUser && currentUser.role === "admin";
    const box = document.getElementById("webhooksList");
    if (!res.webhooks.length) {
      box.innerHTML = '<p class="muted">No notification webhooks configured for this tenant.</p>';
      return;
    }
    box.innerHTML = res.webhooks
      .map(
        (w) => `
      <div class="drift-item">
        <div class="drift-top">
          <div><code>${esc(w.channel_type.toUpperCase())}</code> <strong>${esc(w.name)}</strong></div>
          ${canDel ? `<button class="btn btn-danger btn-sm del-wh" data-id="${w.id}">Delete</button>` : ""}
        </div>
        <div class="muted">${esc(w.url)}</div>
      </div>`
      )
      .join("");

    box.querySelectorAll(".del-wh").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api(`/api/webhooks/${btn.dataset.id}`, { method: "DELETE" });
          showToast("Webhook deleted");
          await loadWebhooks();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  webhookForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/webhooks`, {
        method: "POST",
        body: JSON.stringify({
          name: document.getElementById("whName").value.trim(),
          channel_type: document.getElementById("whChannel").value,
          url: document.getElementById("whUrl").value.trim(),
        }),
      });
      webhookForm.reset();
      showToast("Webhook saved");
      await loadWebhooks();
    } catch (err) {
      showToast(err.message);
    }
  });

  evaluateAlertsBtn.addEventListener("click", async () => {
    try {
      const res = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/alerts/evaluate`, {
        method: "POST",
        body: "{}",
      });
      showToast(`Generated ${res.created_count} alert(s), ${res.webhook_deliveries.length} webhook(s) dispatched`);
      await loadOverview();
    } catch (err) {
      showToast(err.message);
    }
  });

  function renderDrift(d) {
    document.getElementById("driftList").innerHTML = d.items
      .map((item) => {
        const diffsHtml = item.diffs.length
          ? `<ul>${item.diffs
              .map(
                (df) =>
                  `<li><code>${esc(df.attribute)}</code>: desired <code>${esc(df.desired)}</code> vs live <code>${esc(df.actual)}</code></li>`
              )
              .join("")}</ul>`
          : "";
        return `
          <div class="drift-item">
            <div class="drift-top">
              <strong>${esc(item.name)}</strong>
              <span class="badge badge-${esc(item.status)}">${esc(item.status)}</span>
            </div>
            ${diffsHtml}
            <div class="muted">${esc(item.suggestion)}</div>
          </div>`;
      })
      .join("");
  }

  async function loadInventory() {
    const res = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/resources`);
    currentResources = res.resources || [];
    renderInventoryTable();
  }

  function renderInventoryTable() {
    const q = (inventorySearch.value || "").trim().toLowerCase();
    const list = q
      ? currentResources.filter((r) => `${r.name} ${r.resource_type} ${r.sku}`.toLowerCase().includes(q))
      : currentResources;
    const canDelete = currentUser && currentUser.role === "admin";
    document.getElementById("inventoryTable").innerHTML = `
      <table>
        <thead><tr><th>Name</th><th>Provider</th><th>Type</th><th>SKU</th><th>Cost / Mo</th><th>CPU</th>${canDelete ? "<th>Action</th>" : ""}</tr></thead>
        <tbody>
          ${list
            .map(
              (r) => `
            <tr>
              <td><strong>${esc(r.name)}</strong></td>
              <td><code>${esc(r.provider.toUpperCase())}</code></td>
              <td class="muted">${esc(r.resource_type)}</td>
              <td><code>${esc(r.sku)}</code></td>
              <td>${r.monthly_cost_eur} EUR</td>
              <td>${r.cpu_avg_pct}%</td>
              ${canDelete ? `<td><button class="btn btn-danger btn-sm del-res" data-id="${esc(r.id)}">Delete</button></td>` : ""}
            </tr>`
            )
            .join("")}
        </tbody>
      </table>`;

    document.querySelectorAll(".del-res").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api(`/api/resources/${encodeURIComponent(btn.dataset.id)}`, { method: "DELETE" });
          showToast("Resource deleted");
          await loadOverview();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  inventorySearch.addEventListener("input", renderInventoryTable);

  // Topbar Actions & Exports
  syncCloudBtn.addEventListener("click", async () => {
    try {
      const res = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/sync`, { method: "POST", body: "{}" });
      showToast(`Synced ${res.resources_synced} resource(s) via ${res.provider.toUpperCase()} (${res.mode})`);
      await loadOverview();
    } catch (err) {
      showToast(err.message);
    }
  });

  runAuditBtn.addEventListener("click", async () => {
    try {
      const res = await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/audit`, { method: "POST" });
      showToast(`Audit #${res.audit_id} saved (${res.compliance_score_pct}% compliant)`);
      await loadOverview();
    } catch (err) {
      showToast(err.message);
    }
  });

  exportReportBtn.addEventListener("click", () => {
    downloadAuthenticatedFile(
      `/api/tenants/${encodeURIComponent(currentTenantId)}/export/report.html`,
      `${currentTenantId}-report.html`,
      true
    ).catch((err) => showToast(err.message));
  });

  document.getElementById("exportComplianceCsvBtn").addEventListener("click", () => {
    downloadAuthenticatedFile(
      `/api/tenants/${encodeURIComponent(currentTenantId)}/export/compliance.csv`,
      `${currentTenantId}-compliance.csv`
    ).catch((err) => showToast(err.message));
  });

  document.getElementById("exportFinopsCsvBtn").addEventListener("click", () => {
    downloadAuthenticatedFile(
      `/api/tenants/${encodeURIComponent(currentTenantId)}/export/finops.csv`,
      `${currentTenantId}-finops.csv`
    ).catch((err) => showToast(err.message));
  });

  // Add Resource Modal
  openAddResourceBtn.addEventListener("click", () => resourceModal.classList.remove("hidden"));
  closeModalBtn.addEventListener("click", () => resourceModal.classList.add("hidden"));
  resourceForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(`/api/tenants/${encodeURIComponent(currentTenantId)}/resources`, {
        method: "POST",
        body: JSON.stringify({
          name: document.getElementById("resName").value.trim(),
          resource_type: document.getElementById("resType").value.trim(),
          sku: document.getElementById("resSku").value.trim(),
          monthly_cost_eur: Number(document.getElementById("resCost").value),
          cpu_avg_pct: Number(document.getElementById("resCpu").value),
          https_only: document.getElementById("resHttps").checked,
          public_access: document.getElementById("resPublic").checked,
          rbac_enabled: document.getElementById("resRbac").checked,
          backup_enabled: document.getElementById("resBackup").checked,
          environment: "prod",
          tags: { environment: "prod", owner: currentUser.sub, cost_center: "cc-ops", managed_by: "terraform" },
        }),
      });
      resourceModal.classList.add("hidden");
      resourceForm.reset();
      showToast("Resource saved");
      await loadOverview();
    } catch (err) {
      showToast(err.message);
    }
  });

  // Tabs
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      tab.classList.add("active");
      document.getElementById(`tab-${tab.dataset.tab}`).classList.remove("hidden");
    });
  });

  // Multi-AZ SLA Calculator
  const slaRows = document.getElementById("slaRows");
  function addSlaRow(name = "Azure Function App", sla = 99.95, replicas = 2) {
    const row = document.createElement("div");
    row.className = "sla-row";
    row.innerHTML = `
      <input type="text" class="sla-name" value="${esc(name)}" placeholder="Component" />
      <input type="number" class="sla-pct" step="0.01" min="1" max="100" value="${sla}" />
      <input type="number" class="sla-rep" min="1" max="10" value="${replicas}" title="Replicas (Multi-AZ)" />
      <button type="button" class="btn btn-ghost btn-sm remove-sla">&times;</button>
    `;
    row.querySelector(".remove-sla").addEventListener("click", () => row.remove());
    slaRows.appendChild(row);
  }

  function initSlaDefaults() {
    if (slaRows.children.length > 0) return;
    addSlaRow("Azure Front Door / CDN", 99.99, 1);
    addSlaRow("Container App (Multi-AZ)", 99.95, 2);
    addSlaRow("Managed SQL Database", 99.99, 1);
  }

  document.getElementById("addSlaRowBtn").addEventListener("click", () => addSlaRow("New Service", 99.9, 1));
  document.getElementById("calcSlaBtn").addEventListener("click", async () => {
    const components = Array.from(slaRows.querySelectorAll(".sla-row")).map((row) => ({
      name: row.querySelector(".sla-name").value.trim() || "Component",
      availability_pct: Number(row.querySelector(".sla-pct").value),
      replicas: Number(row.querySelector(".sla-rep").value),
    }));
    try {
      const res = await api("/api/sla/calculate", {
        method: "POST",
        body: JSON.stringify({ components }),
      });
      document.getElementById("slaResult").innerHTML = `
        <div class="sla-big">${res.composite_sla_pct}%</div>
        <div class="muted">Monthly error budget: <strong>${res.monthly_error_budget_minutes} min</strong> | Annual: <strong>${res.annual_error_budget_hours} hrs</strong> (${res.annual_error_budget_minutes} min)</div>
        <table>
          <thead><tr><th>Component</th><th>Single SLA</th><th>Replicas</th><th>Effective SLA</th></tr></thead>
          <tbody>
            ${res.components
              .map(
                (c) => `<tr><td>${esc(c.name)}</td><td>${c.single_sla_pct}%</td><td>${c.replicas}x</td><td><strong>${c.effective_sla_pct}%</strong></td></tr>`
              )
              .join("")}
          </tbody>
        </table>`;
    } catch (err) {
      showToast(err.message);
    }
  });

  if (token) bootConsole();
})();
