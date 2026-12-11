"use strict";

const state = {
  mode: "local",
  authMode: "login",
  authChannel: "email",
  authProviderPending: null,
  demoOtp: null,
  theme: "rose",
  activeTab: "scanner",
  lastPayload: null,
  activeSeverity: "All",
  selectedFindingIndex: 0,
  samplePaths: {},
  assistantConversationId: null,
  assistantCapabilities: null,
  assistantUploadedFilename: "",
  assistantRepoContext: null,
  apiBase: "",
  folderSnapshot: null,
  folderSnapshotLabel: "",
};

function normalizeApiBase(raw) {
  const cleaned = String(raw || "").trim().replace(/\/+$/, "");
  if (!cleaned) return "";
  if (/^https?:\/\/[^/\s]+$/i.test(cleaned)) return cleaned;
  return "";
}

function resolveInitialApiBase() {
  try {
    const params = new URLSearchParams(window.location.search);
    const qp = normalizeApiBase(params.get("api"));
    if (qp) return qp;
    const stored = normalizeApiBase(localStorage.getItem("synapse_api_base"));
    if (stored) return stored;
  } catch {
    // Ignore storage issues
  }
  return normalizeApiBase(typeof window !== "undefined" ? window.SYNAPSE_API_BASE : "");
}

function apiUrl(path) {
  const p = String(path || "");
  if (/^https?:\/\//i.test(p)) return p;
  return `${state.apiBase}${p}`;
}

const VALID_TABS = new Set(["scanner", "errors", "security", "fixes", "xray", "demo", "assistant", "about", "account"]);
const TAB_ALIASES = {
  telemetry: "errors",
  findings: "errors",
  inspection: "xray",
  chat: "assistant",
  chatbot: "assistant",
};
const NO_SCAN_REQUIRED_TABS = new Set(["scanner", "demo", "assistant", "about", "account"]);

const els = {
  form: document.getElementById("scan-form"),
  modeButtons: document.querySelectorAll(".mode-btn"),
  targetInput: document.getElementById("target-input"),
  browseFolderBtn: document.getElementById("browse-folder-btn"),
  folderPickerInput: document.getElementById("folder-picker-input"),
  thresholdInput: document.getElementById("threshold-input"),
  tokenRow: document.getElementById("token-row"),
  tokenInput: document.getElementById("token-input"),
  sampleChips: document.getElementById("sample-chips"),
  scanSubmit: document.getElementById("scan-submit"),
  errorBanner: document.getElementById("scan-error-banner"),
  pipeNodes: document.querySelectorAll(".pipe-node"),
  pipeInput: document.getElementById("pipe-status-input"),
  pipeScanner: document.getElementById("pipe-status-scanner"),
  pipeGit: document.getElementById("pipe-status-git"),
  pipeReport: document.getElementById("pipe-status-report"),
  pipeTimeInput: document.getElementById("pipe-time-input"),
  pipeTimeScanner: document.getElementById("pipe-time-scanner"),
  pipeTimeGit: document.getElementById("pipe-time-git"),
  pipeTimeReport: document.getElementById("pipe-time-report"),
  navLinks: document.querySelectorAll(".nav-link"),
  navTabTriggers: document.querySelectorAll("[data-tab-target], [data-tab-jump]"),
  navStartCta: document.getElementById("nav-start-cta"),
  navAccountBtn: document.getElementById("nav-account-btn"),
  themeToggleBtn: document.getElementById("theme-toggle-btn"),
  themeToggleLabel: document.getElementById("theme-toggle-label"),
  viewPanels: {
    scanner: document.getElementById("view-scanner"),
    errors: document.getElementById("view-errors"),
    security: document.getElementById("view-security"),
    fixes: document.getElementById("view-fixes"),
    xray: document.getElementById("view-xray"),
    demo: document.getElementById("view-demo"),
    assistant: document.getElementById("view-assistant"),
    about: document.getElementById("view-about"),
    account: document.getElementById("view-account"),
  },
  repoTitle: document.getElementById("report-repo-title"),
  metaLine: document.getElementById("report-meta-line"),
  securityRepoTitle: document.getElementById("security-repo-title"),
  securityMetaLine: document.getElementById("security-meta-line"),
  secTrackedCount: document.getElementById("sec-tracked-count"),
  secLocalCount: document.getElementById("sec-local-count"),
  secTemplateCount: document.getElementById("sec-template-count"),
  securityContent: document.getElementById("security-content"),
  fixesRepoTitle: document.getElementById("fixes-repo-title"),
  fixesMetaLine: document.getElementById("fixes-meta-line"),
  fixStepsContainer: document.getElementById("fix-steps-container"),
  cleanupSuggestionsContainer: document.getElementById("cleanup-suggestions-container"),
  xrayRepoTitle: document.getElementById("xray-repo-title"),
  xrayMetaLine: document.getElementById("xray-meta-line"),
  kpiFiles: document.getElementById("kpi-files"),
  kpiBytes: document.getElementById("kpi-bytes"),
  kpiFindings: document.getElementById("kpi-findings"),
  kpiPassed: document.getElementById("kpi-passed"),
  kpiCritical: document.getElementById("kpi-critical"),
  kpiWarnings: document.getElementById("kpi-warnings"),
  xrayTotalFiles: document.getElementById("xray-total-files"),
  xrayTotalFolders: document.getElementById("xray-total-folders"),
  xrayGapsCount: document.getElementById("xray-gaps-count"),
  xrayCategoryBars: document.getElementById("xray-category-bars"),
  xrayGapsList: document.getElementById("xray-gaps-list"),
  xrayTreeContainer: document.getElementById("xray-tree-container"),
  findingsCategoryChart: document.getElementById("findings-category-chart"),
  findingsSeverityChart: document.getElementById("findings-severity-chart"),
  reviewHeadline: document.getElementById("review-headline"),
  reviewPositives: document.getElementById("review-positives"),
  reviewAttention: document.getElementById("review-attention"),
  reviewNextAction: document.getElementById("review-next-action"),
  reviewDisclaimer: document.getElementById("review-disclaimer"),
  copyReviewBtn: document.getElementById("copy-review-btn"),
  coreChecksList: document.getElementById("core-checks-list"),
  severityFilters: document.getElementById("severity-filters"),
  findingsTbody: document.getElementById("findings-tbody"),
  findingInspector: document.getElementById("finding-inspector"),
  inspectorBadge: document.getElementById("inspector-badge"),
  inspectorTitle: document.getElementById("inspector-title"),
  inspectorPaths: document.getElementById("inspector-paths"),
  inspectorReason: document.getElementById("inspector-reason"),
  inspectorEvidence: document.getElementById("inspector-evidence"),
  inspectorRecommendation: document.getElementById("inspector-recommendation"),
  tabButtons: document.querySelectorAll(".tab-btn"),
  tabPanels: document.querySelectorAll(".tab-panel"),
  exportButtons: document.querySelectorAll("[data-export]"),
  openReportButtons: document.querySelectorAll("[data-open-report]"),
  runDemoCompareBtn: document.getElementById("run-demo-compare-btn"),
  demoLiveStatus: document.getElementById("demo-live-status"),
  demoCompareOutput: document.getElementById("demo-compare-output"),
  authModeButtons: document.querySelectorAll(".auth-mode-btn"),
  authForm: document.getElementById("auth-form"),
  authCardTitle: document.getElementById("auth-card-title"),
  authChannelButtons: document.querySelectorAll(".auth-channel-btn"),
  authNameWrap: document.getElementById("auth-name-wrap"),
  authEmailWrap: document.getElementById("auth-email-wrap"),
  authPhoneWrap: document.getElementById("auth-phone-wrap"),
  authOtpWrap: document.getElementById("auth-otp-wrap"),
  authPasswordWrap: document.getElementById("auth-password-wrap"),
  authConfirmWrap: document.getElementById("auth-confirm-wrap"),
  authRoleWrap: document.getElementById("auth-role-wrap"),
  authName: document.getElementById("auth-name"),
  authEmail: document.getElementById("auth-email"),
  authCountryCode: document.getElementById("auth-country-code"),
  authPhone: document.getElementById("auth-phone"),
  authSendOtpBtn: document.getElementById("auth-send-otp-btn"),
  authOtp: document.getElementById("auth-otp"),
  authPassword: document.getElementById("auth-password"),
  authConfirmPassword: document.getElementById("auth-confirm-password"),
  authRole: document.getElementById("auth-role"),
  authMessage: document.getElementById("auth-message"),
  authSubmitBtn: document.getElementById("auth-submit-btn"),
  authLogoutBtn: document.getElementById("auth-logout-btn"),
  authGithubBtn: document.getElementById("auth-github-btn"),
  authGoogleBtn: document.getElementById("auth-google-btn"),
  authProviderPrompt: document.getElementById("auth-provider-prompt"),
  authProviderLabel: document.getElementById("auth-provider-label"),
  authProviderInput: document.getElementById("auth-provider-input"),
  authProviderConfirm: document.getElementById("auth-provider-confirm"),
  authSwitchPrompt: document.getElementById("auth-switch-prompt"),
  authSwitchLink: document.getElementById("auth-switch-link"),
  authEyeButtons: document.querySelectorAll("[data-toggle-pass]"),
  assistantModeSelect: document.getElementById("assistant-mode-select"),
  assistantModeDesc: document.getElementById("assistant-mode-desc"),
  assistantLangSelect: document.getElementById("assistant-lang-select"),
  assistantRepoStatus: document.getElementById("assistant-repo-status"),
  assistantRepoTarget: document.getElementById("assistant-repo-target"),
  assistantAnalyzeRepoBtn: document.getElementById("assistant-analyze-repo-btn"),
  assistantHistoryList: document.getElementById("assistant-history-list"),
  assistantNewChatBtn: document.getElementById("assistant-new-chat-btn"),
  assistantClearChatBtn: document.getElementById("assistant-clear-chat-btn"),
  assistantProviderMeta: document.getElementById("assistant-provider-meta"),
  assistantActiveModeBadge: document.getElementById("assistant-active-mode-badge"),
  assistantActiveLangBadge: document.getElementById("assistant-active-lang-badge"),
  assistantActiveRepoBadge: document.getElementById("assistant-active-repo-badge"),
  assistantStreamToggle: document.getElementById("assistant-stream-toggle"),
  assistantMessages: document.getElementById("assistant-messages"),
  assistantTyping: document.getElementById("assistant-typing"),
  assistantErrorBanner: document.getElementById("assistant-error-banner"),
  assistantToggleCodeBtn: document.getElementById("assistant-toggle-code-btn"),
  assistantFileInput: document.getElementById("assistant-file-input"),
  assistantFileTag: document.getElementById("assistant-file-tag"),
  assistantCodePanel: document.getElementById("assistant-code-panel"),
  assistantCodeInput: document.getElementById("assistant-code-input"),
  assistantExplainCodeBtn: document.getElementById("assistant-explain-code-btn"),
  assistantDebugCodeBtn: document.getElementById("assistant-debug-code-btn"),
  assistantReviewCodeBtn: document.getElementById("assistant-review-code-btn"),
  assistantForm: document.getElementById("assistant-form"),
  assistantPromptInput: document.getElementById("assistant-prompt-input"),
  assistantSendBtn: document.getElementById("assistant-send-btn"),
  assistantChips: document.querySelectorAll(".assistant-chip"),
  apiConfigBtn: document.getElementById("api-config-btn"),
  apiConfigDrawer: document.getElementById("api-config-drawer"),
  apiConfigStatus: document.getElementById("api-config-status"),
  apiBaseInput: document.getElementById("api-base-input"),
  apiSaveBtn: document.getElementById("api-save-btn"),
  apiResetBtn: document.getElementById("api-reset-btn"),
};

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function severityClass(severity) {
  const s = String(severity || "info").toLowerCase();
  if (s === "critical") return "sev-critical";
  if (s === "high") return "sev-high";
  if (s === "medium") return "sev-medium";
  if (s === "low") return "sev-low";
  if (s === "pass") return "sev-pass";
  return "sev-info";
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

function applyTheme(themeName) {
  const safeTheme = themeName === "velvet" ? "velvet" : "rose";
  state.theme = safeTheme;
  document.body.dataset.theme = safeTheme;

  if (els.themeToggleLabel) {
    els.themeToggleLabel.textContent = safeTheme === "velvet" ? "Plum Blush" : "Rose Pink";
  }
  if (typeof window.setRepoHealthPalette === "function") {
    window.setRepoHealthPalette(safeTheme);
  }
  try {
    localStorage.setItem("repohealth_theme", safeTheme);
  } catch {
    // Ignore storage issues
  }
  if (state.lastPayload && state.lastPayload.report) {
    renderFindingsCharts(state.lastPayload.report);
  }
}

function resolveTabName(raw) {
  const mapped = TAB_ALIASES[raw] || raw;
  return VALID_TABS.has(mapped) ? mapped : "scanner";
}

function syncBackgroundForView() {
  const isSignupBg = state.activeTab === "account" && state.authMode === "signup";
  document.body.classList.toggle("account-page-active", isSignupBg);
  if (typeof window.setRepoHealthSceneMode === "function") {
    window.setRepoHealthSceneMode(isSignupBg ? "sculpt" : "aurora");
  }
}

function showViewTab(tabName) {
  const safeTab = resolveTabName(tabName);
  state.activeTab = safeTab;

  Object.entries(els.viewPanels).forEach(([key, panel]) => {
    if (panel) panel.classList.toggle("active", key === safeTab);
  });

  els.navLinks.forEach((link) => {
    link.classList.toggle("active", link.dataset.tabTarget === safeTab);
  });
  if (els.navAccountBtn) {
    els.navAccountBtn.classList.toggle("active", safeTab === "account");
  }

  const url = new URL(window.location.href);
  url.searchParams.set("tab", safeTab);
  window.history.replaceState({}, "", url.toString());

  syncBackgroundForView();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function activateDeepDiveTab(tabKey) {
  els.tabButtons.forEach((b) => b.classList.toggle("active", b.dataset.tab === tabKey));
  els.tabPanels.forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabKey}`);
  });
}

function setMode(mode) {
  state.mode = mode;
  els.modeButtons.forEach((btn) => {
    const isActive = btn.dataset.mode === mode;
    btn.classList.toggle("active", isActive);
    btn.setAttribute("aria-selected", String(isActive));
  });

  if (mode === "github") {
    state.folderSnapshot = null;
    state.folderSnapshotLabel = "";
    els.targetInput.placeholder = "Enter GitHub URL (e.g., https://github.com/AiNexus-Club/Synapse_7)";
    if (!els.targetInput.value.includes("github.com")) {
      els.targetInput.value = "https://github.com/AiNexus-Club/Synapse_7";
    }
    els.tokenRow.classList.remove("hidden");
    if (els.browseFolderBtn) els.browseFolderBtn.classList.add("hidden");
  } else {
    els.targetInput.placeholder = "Enter local folder path or click Browse Folder";
    if (els.targetInput.value.includes("github.com")) {
      els.targetInput.value = "";
    }
    els.tokenRow.classList.add("hidden");
    if (els.browseFolderBtn) els.browseFolderBtn.classList.remove("hidden");
  }
}

async function loadSamples() {
  try {
    const resp = await fetch(apiUrl("/api/samples"));
    if (!resp.ok) return;
    const data = await resp.json();
    const samples = data.samples || [];
    els.sampleChips.innerHTML = "";
    samples.forEach((sample, idx) => {
      state.samplePaths[sample.id] = sample.path;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn";
      btn.textContent = sample.label;
      btn.addEventListener("click", () => {
        state.folderSnapshot = null;
        state.folderSnapshotLabel = "";
        setMode("local");
        els.targetInput.value = sample.path;
      });
      els.sampleChips.appendChild(btn);
      if (idx === 0 && !els.targetInput.value) {
        els.targetInput.value = sample.path;
      }
    });
  } catch {
    // Non-fatal if offline/static preview
  }
}

function showError(message) {
  els.errorBanner.textContent = message;
  els.errorBanner.classList.remove("hidden");
}

function clearError() {
  els.errorBanner.textContent = "";
  els.errorBanner.classList.add("hidden");
}

function setPipelineRunning(isRunning, report, telemetry) {
  if (typeof window.setRepoHealth3DBurst === "function") {
    window.setRepoHealth3DBurst(isRunning);
  }
  if (isRunning) {
    els.pipeNodes.forEach((n) => n.classList.add("active"));
    els.pipeInput.textContent = "VALIDATING";
    els.pipeScanner.textContent = "SCANNING";
    els.pipeGit.textContent = "CHECKING";
    els.pipeReport.textContent = "BUILDING";
    els.pipeTimeInput.textContent = "Resolving target...";
    els.pipeTimeScanner.textContent = "Traversing tree...";
    els.pipeTimeGit.textContent = "Querying Git index...";
    els.pipeTimeReport.textContent = "Scoring findings...";
    return;
  }

  if (report) {
    const stages = (telemetry && telemetry.stages_ms) || {};
    els.pipeNodes.forEach((n) => n.classList.add("active"));
    els.pipeInput.textContent = report.source_kind === "github" ? "GITHUB API" : "VERIFIED";
    els.pipeScanner.textContent = `${report.summary.files_scanned} FILES`;
    els.pipeGit.textContent = report.checks.git_tracking.available ? "INDEXED" : "DISK ONLY";
    els.pipeReport.textContent = `${report.findings.length} FINDINGS`;

    els.pipeTimeInput.textContent = stages.connect !== undefined ? `${stages.connect} ms connect` : "Validated";
    els.pipeTimeScanner.textContent =
      stages.tree !== undefined ? `${stages.tree} ms tree scan` : `${report.summary.files_scanned} files`;
    els.pipeTimeGit.textContent =
      stages.git_tracking !== undefined ? `${stages.git_tracking} ms git check` : "Zero .env reads";
    els.pipeTimeReport.textContent =
      telemetry && telemetry.total_ms !== undefined ? `Total: ${telemetry.total_ms} ms` : "Export ready";
  }
}

function renderCoreChecks(report) {
  const checks = report.checks;
  const rows = [
    {
      name: "README Documentation",
      detail: checks.documentation.path || "Not found at root",
      pill: checks.documentation.status,
      sev: checks.documentation.status === "Present" ? "pass" : "medium",
    },
    {
      name: "Software Licence",
      detail: checks.license.path || "Not found at root",
      pill: checks.license.status,
      sev: checks.license.status === "Present" ? "pass" : "low",
    },
    {
      name: ".gitignore Rules",
      detail: checks.gitignore.path || "Not found at root",
      pill: checks.gitignore.status,
      sev: checks.gitignore.status === "Present" ? "pass" : "medium",
    },
    {
      name: `Large Files (> ${report.threshold_mib} MiB)`,
      detail: checks.large_files.oversized.length
        ? `${checks.large_files.oversized.length} oversized`
        : "All within threshold",
      pill: checks.large_files.oversized.length ? "Warning" : "Pass",
      sev: checks.large_files.oversized.length ? "high" : "pass",
    },
    {
      name: ".env & Git Tracking",
      detail: checks.git_tracking.tracked_and_on_disk.length
        ? `${checks.git_tracking.tracked_and_on_disk.length} tracked by Git`
        : checks.git_tracking.on_disk_only.length
          ? `${checks.git_tracking.on_disk_only.length} local only`
          : "No sensitive .env paths",
      pill: checks.git_tracking.tracked_and_on_disk.length
        ? "Critical"
        : checks.git_tracking.on_disk_only.length
          ? "High"
          : "Pass",
      sev: checks.git_tracking.tracked_and_on_disk.length
        ? "critical"
        : checks.git_tracking.on_disk_only.length
          ? "high"
          : "pass",
    },
    {
      name: "Automated Tests",
      detail: checks.tests.has_tests
        ? `${checks.tests.test_files.length} test file(s)`
        : "Presence check only",
      pill: checks.tests.status,
      sev: checks.tests.has_tests ? "pass" : "low",
    },
  ];

  els.coreChecksList.innerHTML = rows
    .map(
      (r) => `
      <div class="core-row">
        <div>
          <div class="core-name">${escapeHtml(r.name)}</div>
          <div class="core-detail">${escapeHtml(r.detail)}</div>
        </div>
        <span class="sev-pill ${severityClass(r.sev)}">${escapeHtml(r.pill)}</span>
      </div>
    `
    )
    .join("");
}

function renderSecurityTab(report) {
  const gt = report.checks.git_tracking;
  const gi = report.checks.gitignore;
  const templates = report.checks.env_detection.template_paths || [];

  const trackedCount = gt.tracked_and_on_disk.length + gt.committed_only.length;
  els.secTrackedCount.textContent = String(trackedCount);
  els.secLocalCount.textContent = String(gt.on_disk_only.length);
  els.secTemplateCount.textContent = String(templates.length);

  const envRows = [
    ...gt.tracked_and_on_disk.map((p) => ({ p, disk: "Yes", git: "Yes", sev: "critical", cls: "Critical — Tracked in Git" })),
    ...gt.committed_only.map((p) => ({ p, disk: "No", git: "Yes (HEAD/Index)", sev: "critical", cls: "Critical — Committed in Git" })),
    ...gt.on_disk_only.map((p) => ({ p, disk: "Yes", git: "No", sev: "high", cls: "High — Local .env only" })),
    ...templates.map((p) => ({ p, disk: "Yes", git: "Template", sev: "info", cls: "Info — Safe placeholder" })),
  ];

  const ignoresEnvText =
    gi.present && gi.patterns_checked
      ? gi.ignores_env
        ? "Root `.gitignore` includes a `.env` exclusion rule."
        : "Warning: Root `.gitignore` does NOT match a `.env` ignore rule."
      : gi.present
        ? "Root `.gitignore` is present (patterns not inspected on remote API scan)."
        : "Warning: No root `.gitignore` found to protect local `.env` files.";

  const secFindings = (report.findings || []).filter((f) =>
    ["tracked_env", "committed_env", "env_file", "env_not_ignored", "env_template_only"].includes(f.type)
  );

  els.securityContent.innerHTML = `
    <article class="glass-card about-section">
      <span class="section-kicker">GIT TRACKING &amp; .ENV METADATA</span>
      <h3>Detected Environment Paths</h3>
      <p class="about-copy">
        <strong>Git state checked:</strong> <code>${escapeHtml(gt.git_state_checked)}</code><br/>
        <strong>Ignore protection:</strong> ${escapeHtml(ignoresEnvText)}<br/>
        <strong>Privacy &amp; Safety Rule:</strong> RepoHealth inspects filenames and Git index metadata only; <code>.env</code> contents are never opened or printed.
      </p>
      ${envRows.length
      ? `<div class="table-wrap"><table class="findings-table">
              <thead><tr><th>Path</th><th>On Disk</th><th>Git Tracked</th><th>Risk</th></tr></thead>
              <tbody>${envRows
        .map(
          (r) =>
            `<tr><td class="mono-text">${escapeHtml(r.p)}</td><td>${escapeHtml(r.disk)}</td><td>${escapeHtml(r.git)}</td><td><span class="sev-pill ${severityClass(r.sev)}">${escapeHtml(r.cls)}</span></td></tr>`
        )
        .join("")}</tbody>
            </table></div>`
      : `<div class="ba-box ba-after"><strong>Clean:</strong> No sensitive <code>.env</code> or <code>.env.*</code> paths detected.</div>`
    }
    </article>

    <article class="glass-card about-section">
      <span class="section-kicker">SECURITY FINDINGS &amp; GUIDANCE</span>
      <h3>Actionable Security Risk Summary</h3>
      ${secFindings.length
      ? secFindings
        .map(
          (f) => `
              <div class="fix-card" style="margin-bottom:0.8rem;">
                <div class="inspector-top">
                  <span class="sev-pill ${severityClass(f.severity)}">${escapeHtml(f.severity)}</span>
                  <h4>${escapeHtml(f.title)}</h4>
                </div>
                <p><strong>Evidence:</strong> ${escapeHtml(f.evidence)}</p>
                <p class="rec-highlight"><strong>Action:</strong> ${escapeHtml(f.recommendation)}</p>
              </div>
            `
        )
        .join("")
      : `<p class="about-copy">No exposed or tracked <code>.env</code> security risks flagged in this scan. Remember to pair this first pass with manual code review before deploying.</p>`
    }
    </article>
  `;
}

function buildFixCommandForFinding(finding) {
  const firstPath = finding.paths && finding.paths.length ? finding.paths[0] : ".env";
  if (finding.type === "tracked_env" || finding.type === "committed_env") {
    return `git rm --cached ${firstPath}\necho ".env" >> .gitignore\ngit commit -m "Stop tracking ${firstPath}"`;
  }
  if (finding.type === "env_file" || finding.type === "env_not_ignored") {
    return `echo ".env" >> .gitignore\necho ".env.*" >> .gitignore\necho "!.env.example" >> .gitignore`;
  }
  if (finding.type === "missing_gitignore" || finding.type === "empty_gitignore") {
    return `printf "__pycache__/\\n.venv/\\nvenv/\\n.env\\n.env.*\\n!.env.example\\n*.log\\n" > .gitignore`;
  }
  if (finding.type === "missing_readme" || finding.type === "empty_readme") {
    return `# Create README.md with:\n## Overview\n## Installation\n## Usage`;
  }
  if (finding.type === "large_file") {
    return `# Review oversized path manually:\ngit lfs track "${firstPath}"   # if required binary`;
  }
  if (finding.type === "missing_license" || finding.type === "empty_license") {
    return `# Add a LICENSE file (e.g., MIT / Apache-2.0) at repository root`;
  }
  if (finding.type === "missing_tests") {
    return `mkdir tests\n# Add tests/test_app.py using unittest or pytest`;
  }
  return "";
}

function renderFixesAndCleanupTab(report) {
  const actionable = (report.findings || []).filter((f) => f.severity !== "Info");
  els.fixStepsContainer.innerHTML = actionable.length
    ? actionable
      .map((f, idx) => {
        const cmd = buildFixCommandForFinding(f);
        return `
            <div class="fix-card">
              <div class="inspector-top">
                <span class="toc-num">STEP ${String(idx + 1).padStart(2, "0")}</span>
                <span class="sev-pill ${severityClass(f.severity)}">${escapeHtml(f.severity)}</span>
              </div>
              <h4>${escapeHtml(f.title)}</h4>
              <p>${escapeHtml(f.recommendation)}</p>
              ${cmd ? `<pre class="copy-cmd-block">${escapeHtml(cmd)}</pre>` : ""}
            </div>
          `;
      })
      .join("")
    : `<div class="ba-box ba-after"><strong>All baseline checks look clean!</strong> No mandatory fixes suggested right now.</div>`;

  const cleanups = report.cleanup_suggestions || [];
  els.cleanupSuggestionsContainer.innerHTML = cleanups.length
    ? `
      <div class="table-wrap">
        <table class="findings-table">
          <thead>
            <tr>
              <th>Path</th>
              <th>Category</th>
              <th>Size</th>
              <th>Reason &amp; Manual Cleanup Suggestion</th>
            </tr>
          </thead>
          <tbody>
            ${cleanups
      .map(
        (item) => `
                <tr>
                  <td class="mono-text">${escapeHtml(item.path)}</td>
                  <td><span class="sev-pill sev-medium">${escapeHtml(item.category)}</span></td>
                  <td class="mono-text">${escapeHtml(item.size_label)}</td>
                  <td>
                    <strong>${escapeHtml(item.reason)}</strong><br/>
                    <span class="mono-text">${escapeHtml(item.suggested_action)}</span>
                  </td>
                </tr>
              `
      )
      .join("")}
          </tbody>
        </table>
      </div>
    `
    : `<div class="ba-box ba-after"><strong>Clean workspace:</strong> No oversized bloat, temp logs, OS junk, or generated cache folders detected.</div>`;
}

function renderTreeNodeHtml(node, depth = 0) {
  if (node.type === "file") {
    const tagClass = node.is_env ? "cat-tag cat-env" : "cat-tag";
    const tagLabel = node.is_env ? ".env Path" : node.category;
    return `
      <div class="tree-file">
        <span>📄 ${escapeHtml(node.name)}</span>
        <span class="tree-file-right">
          <span class="${tagClass}">${escapeHtml(tagLabel)}</span>
          <span class="mono-text">${escapeHtml(formatSize(node.size_bytes || 0))}</span>
        </span>
      </div>
    `;
  }

  const childrenHtml = (node.children || [])
    .map((child) => renderTreeNodeHtml(child, depth + 1))
    .join("");
  const openAttr = depth < 2 ? " open" : "";
  return `
    <details class="tree-dir"${openAttr}>
      <summary>📁 ${escapeHtml(node.name)}</summary>
      ${childrenHtml || '<div class="tree-file"><span>(empty folder)</span></div>'}
    </details>
  `;
}

function renderXRay(report) {
  const xray = report.xray || { total_files: 0, total_folders: 0, categories: {}, tree: null };
  els.xrayTotalFiles.textContent = Number(xray.total_files || 0).toLocaleString();
  els.xrayTotalFolders.textContent = Number(xray.total_folders || 0).toLocaleString();

  const gaps = [];
  if (report.checks.documentation.status !== "Present") gaps.push("Missing or empty root README");
  if (report.checks.license.status !== "Present") gaps.push("Missing or empty root LICENSE/LICENCE");
  if (report.checks.gitignore.status !== "Present") gaps.push("Missing or empty root .gitignore");
  if (!report.checks.tests.has_tests) gaps.push("No automated test directory or test files detected");
  if (report.checks.large_files.oversized.length) {
    gaps.push(`${report.checks.large_files.oversized.length} file(s) exceed ${report.threshold_mib} MiB`);
  }
  if (report.checks.env_detection.sensitive_paths.length) {
    gaps.push(`${report.checks.env_detection.sensitive_paths.length} sensitive .env path(s) detected`);
  }

  els.xrayGapsCount.textContent = String(gaps.length);
  els.xrayGapsList.innerHTML = gaps.length
    ? gaps.map((g) => `<li>${escapeHtml(g)}</li>`).join("")
    : "<li>No major structural gaps detected.</li>";

  const totalFiles = Math.max(1, Number(xray.total_files || 0));
  const categoryOrder = ["Source code", "Tests", "Documentation", "Configuration", "Other"];
  els.xrayCategoryBars.innerHTML = categoryOrder
    .map((cat) => {
      const count = Number((xray.categories && xray.categories[cat]) || 0);
      const pct = Math.round((count / totalFiles) * 100);
      return `
        <div class="xray-bar-row">
          <div class="xray-bar-meta">
            <strong>${escapeHtml(cat)}</strong>
            <span class="mono-text">${count} file(s) · ${pct}%</span>
          </div>
          <div class="size-bar-track">
            <div class="size-bar-fill" style="width:${count ? Math.max(4, pct) : 0}%"></div>
          </div>
        </div>
      `;
    })
    .join("");

  els.xrayTreeContainer.innerHTML = xray.tree
    ? renderTreeNodeHtml(xray.tree, 0)
    : '<p class="mono-text">No files available to map.</p>';
}

function findingCategoryLabel(type) {
  if (type === "tracked_env" || type === "committed_env" || type === "env_file" || type === "env_template_only") {
    return "Environment Exposure";
  }
  if (type === "large_file" || type === "empty_file") {
    return "File Size & Bloat";
  }
  if (type === "missing_readme" || type === "empty_readme" || type === "missing_license" || type === "empty_license") {
    return "Missing Essential Files";
  }
  if (type === "missing_gitignore" || type === "empty_gitignore" || type === "env_not_ignored") {
    return "Ignore & Config Gaps";
  }
  if (type === "missing_tests") {
    return "Test Availability";
  }
  return "Scan Coverage";
}

function renderFindingsCharts(report) {
  const findings = report.findings || [];

  const catOrder = [
    "Environment Exposure",
    "Missing Essential Files",
    "Ignore & Config Gaps",
    "File Size & Bloat",
    "Test Availability",
    "Scan Coverage",
  ];
  const catCounts = Object.fromEntries(catOrder.map((c) => [c, 0]));
  findings.forEach((f) => {
    const label = findingCategoryLabel(f.type);
    catCounts[label] = (catCounts[label] || 0) + 1;
  });
  const maxCount = Math.max(1, ...Object.values(catCounts));

  els.findingsCategoryChart.innerHTML = catOrder
    .map((cat) => {
      const val = catCounts[cat];
      const pct = Math.round((val / maxCount) * 100);
      return `
        <div class="xray-bar-row">
          <div class="xray-bar-meta">
            <span>${escapeHtml(cat)}</span>
            <span class="mono-text">${val}</span>
          </div>
          <div class="size-bar-track">
            <div class="size-bar-fill" style="width:${val ? Math.max(8, pct) : 0}%"></div>
          </div>
        </div>
      `;
    })
    .join("");

  const sevMeta = [
    { key: "Critical", color: "#fb7185" },
    { key: "High", color: "#fb923c" },
    { key: "Medium", color: "#facc15" },
    { key: "Low", color: "#60a5fa" },
    { key: "Info", color: state.theme === "velvet" ? "#DFB6B2" : "#f089a3" },
  ];
  const sevCounts = sevMeta.map((s) => ({
    ...s,
    count: findings.filter((f) => f.severity === s.key).length,
  }));
  const total = sevCounts.reduce((acc, s) => acc + s.count, 0);

  const radius = 58;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  const arcs = total
    ? sevCounts
      .filter((s) => s.count > 0)
      .map((s) => {
        const segLen = (s.count / total) * circumference;
        const arc = `<circle cx="82" cy="82" r="${radius}" fill="none" stroke="${s.color}" stroke-width="18" stroke-dasharray="${segLen.toFixed(2)} ${circumference.toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 82 82)" />`;
        offset += segLen;
        return arc;
      })
      .join("")
    : `<circle cx="82" cy="82" r="${radius}" fill="none" stroke="${state.theme === "velvet" ? "#DFB6B2" : "#f089a3"}" stroke-width="18" opacity="0.35" />`;

  els.findingsSeverityChart.innerHTML = `
    <svg class="donut-svg" viewBox="0 0 164 164" aria-label="Severity distribution chart">
      <circle cx="82" cy="82" r="${radius}" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="18" />
      ${arcs}
      <text x="82" y="78" text-anchor="middle" fill="${state.theme === "velvet" ? "#FBE4D8" : "#fbf5f7"}" font-size="24" font-weight="800">${total}</text>
      <text x="82" y="96" text-anchor="middle" fill="${state.theme === "velvet" ? "#DFB6B2" : "#bdaab5"}" font-size="10" font-family="monospace">FINDINGS</text>
    </svg>
    <div class="donut-legend">
      ${sevCounts
      .map(
        (s) => `
          <div class="legend-item">
            <span class="legend-left">
              <span class="legend-dot" style="background:${s.color}"></span>
              <span>${escapeHtml(s.key)}</span>
            </span>
            <span class="mono-text">${s.count}</span>
          </div>
        `
      )
      .join("")}
    </div>
  `;
}

function renderFindingsSection(report) {
  renderFindingsCharts(report);

  const findings = report.findings || [];
  const order = ["All", "Critical", "High", "Medium", "Low", "Info"];
  const available = order.filter(
    (sev) => sev === "All" || findings.some((f) => f.severity === sev)
  );
  if (!available.includes(state.activeSeverity)) {
    state.activeSeverity = "All";
  }

  els.severityFilters.innerHTML = available
    .map(
      (sev) => `
      <button type="button" class="filter-pill ${state.activeSeverity === sev ? "active" : ""}" data-sev="${escapeHtml(sev)}">
        ${escapeHtml(sev)}
      </button>
    `
    )
    .join("");

  els.severityFilters.querySelectorAll(".filter-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeSeverity = btn.dataset.sev;
      state.selectedFindingIndex = 0;
      renderFindingsSection(report);
    });
  });

  const visible =
    state.activeSeverity === "All"
      ? findings
      : findings.filter((f) => f.severity === state.activeSeverity);

  if (!visible.length) {
    els.findingsTbody.innerHTML = `
      <tr>
        <td colspan="3" class="mono-text">No findings in this view — all first-pass checks look clean.</td>
      </tr>
    `;
    els.findingInspector.classList.add("hidden");
    return;
  }

  if (state.selectedFindingIndex >= visible.length) {
    state.selectedFindingIndex = 0;
  }

  els.findingsTbody.innerHTML = visible
    .map((f, idx) => {
      const pathText = f.paths && f.paths.length ? f.paths.join(", ") : "—";
      const isSelected = idx === state.selectedFindingIndex;
      return `
        <tr data-idx="${idx}" class="${isSelected ? "selected" : ""}">
          <td><strong>${escapeHtml(f.title)}</strong></td>
          <td><span class="sev-pill ${severityClass(f.severity)}">${escapeHtml(f.severity)}</span></td>
          <td class="mono-text">${escapeHtml(pathText)}</td>
        </tr>
      `;
    })
    .join("");

  els.findingsTbody.querySelectorAll("tr[data-idx]").forEach((row) => {
    row.addEventListener("click", () => {
      state.selectedFindingIndex = Number(row.dataset.idx);
      renderFindingsSection(report);
    });
  });

  const selected = visible[state.selectedFindingIndex];
  els.findingInspector.classList.remove("hidden");
  els.inspectorBadge.className = `sev-pill ${severityClass(selected.severity)}`;
  els.inspectorBadge.textContent = selected.severity;
  els.inspectorTitle.textContent = selected.title;
  els.inspectorPaths.textContent =
    selected.paths && selected.paths.length ? selected.paths.join(", ") : "Repository root / general";
  els.inspectorReason.textContent = selected.reason;
  els.inspectorEvidence.textContent = selected.evidence;
  els.inspectorRecommendation.textContent = selected.recommendation;
}

function renderDeepDiveTabs(report) {
  const { checks, coverage } = report;

  const lf = checks.large_files;
  const maxOversized = lf.oversized.length ? Math.max(...lf.oversized.map((o) => o.size_mib), 0.1) : 1;
  document.getElementById("tab-sizes").innerHTML = `
    <div class="detail-grid">
      <div class="detail-box">
        <h4>Size Summary</h4>
        <p><strong>Threshold:</strong> ${escapeHtml(lf.threshold_mib)} MiB (${escapeHtml(lf.threshold_bytes.toLocaleString())} bytes)</p>
        <p><strong>Regular Files:</strong> ${escapeHtml(lf.regular_file_count.toLocaleString())}</p>
        <p><strong>Largest File:</strong> ${escapeHtml(lf.largest_path || "None")} (${escapeHtml(lf.largest_bytes.toLocaleString())} bytes)</p>
        <p><strong>Empty Files:</strong> ${escapeHtml(lf.empty_files.length)}</p>
      </div>
      <div class="detail-box">
        <h4>Oversized Files (${lf.oversized.length})</h4>
        ${lf.oversized.length
      ? lf.oversized
        .map((item) => {
          const pct = Math.min(100, Math.max(8, (item.size_mib / maxOversized) * 100));
          return `
                    <div class="size-bar-row">
                      <div class="size-bar-meta">
                        <span>${escapeHtml(item.path)}</span>
                        <span>${escapeHtml(item.size_mib)} MiB</span>
                      </div>
                      <div class="size-bar-track"><div class="size-bar-fill" style="width:${pct}%"></div></div>
                    </div>
                  `;
        })
        .join("")
      : `<p>No files exceed the ${escapeHtml(lf.threshold_mib)} MiB cutoff.</p>`
    }
      </div>
    </div>
  `;

  document.getElementById("tab-docs").innerHTML = `
    <div class="detail-grid">
      <div class="detail-box">
        <h4>Documentation (README)</h4>
        <p><strong>Status:</strong> ${escapeHtml(checks.documentation.status)}</p>
        <p><strong>Path:</strong> <code>${escapeHtml(checks.documentation.path || "none")}</code></p>
        <p><strong>Sections detected:</strong> ${escapeHtml(
    checks.documentation.sections_checked
      ? checks.documentation.sections_found.join(", ") || "None matched"
      : "Metadata-only scan"
  )}</p>
      </div>
      <div class="detail-box">
        <h4>.gitignore &amp; Licence</h4>
        <p><strong>Licence:</strong> ${escapeHtml(checks.license.status)} (<code>${escapeHtml(checks.license.path || "none")}</code>)</p>
        <p><strong>.gitignore:</strong> ${escapeHtml(checks.gitignore.status)}</p>
        <p><strong>Patterns:</strong> ${escapeHtml(
    checks.gitignore.patterns_checked
      ? checks.gitignore.detected_patterns.join(", ") || "None matched"
      : "Not inspected"
  )}</p>
      </div>
      <div class="detail-box">
        <h4>Automated Tests (Presence Only)</h4>
        <p><strong>Status:</strong> ${escapeHtml(checks.tests.status)}</p>
        <p><strong>Test files:</strong> ${escapeHtml(checks.tests.test_files.length)}</p>
        <p><strong>Frameworks/Configs:</strong> ${escapeHtml(checks.tests.detected_frameworks.join(", ") || "None detected")}</p>
      </div>
    </div>
  `;

  document.getElementById("tab-coverage").innerHTML = `
    <div class="detail-grid">
      <div class="detail-box">
        <h4>Traversal Scope</h4>
        <p><strong>Folders opened:</strong> ${escapeHtml(coverage.folders_opened.toLocaleString())}</p>
        <p><strong>Completeness:</strong> ${coverage.truncated ? "Incomplete (truncated)" : "Complete"}</p>
        ${coverage.truncation_reason ? `<p>${escapeHtml(coverage.truncation_reason)}</p>` : ""}
        <p><strong>Read problems:</strong> ${escapeHtml(coverage.read_problems.length)}</p>
      </div>
      <div class="detail-box">
        <h4>Exclusions Applied</h4>
        <p><strong>Rule set:</strong> ${coverage.excluded_dir_rules.map((d) => `<code>${escapeHtml(d)}</code>`).join(" ")}</p>
        <p><strong>Matched excluded folders:</strong> ${coverage.excluded_paths.length
      ? coverage.excluded_paths.map((p) => `<code>${escapeHtml(p)}</code>`).join(" ")
      : "None encountered"
    }</p>
      </div>
    </div>
  `;
}

function recordScanHistory(report) {
  try {
    const key = "repohealth_scan_history";
    const items = JSON.parse(localStorage.getItem(key) || "[]");
    items.unshift({
      repo: report.repository,
      kind: report.source_kind,
      passed: `${report.summary.checks_passed}/${report.summary.total_core_checks}`,
      findings: report.findings.length,
      at: report.scanned_at_utc,
    });
    localStorage.setItem(key, JSON.stringify(items.slice(0, 6)));
    renderAccountStatus();
  } catch {
    // Ignore storage issues
  }
}

function renderReport(payload) {
  state.lastPayload = payload;
  const { report } = payload;
  const { summary, review_note: note } = report;

  setPipelineRunning(false, report, payload.telemetry);

  const metaSummary = `${report.source_kind.toUpperCase()} · ${report.target} · Scanned ${report.scanned_at_utc} · Threshold ${report.threshold_mib} MiB`;
  els.repoTitle.textContent = `Error Detection — ${report.repository}`;
  els.metaLine.textContent = metaSummary;
  els.securityRepoTitle.textContent = `Security Risk Audit — ${report.repository}`;
  els.securityMetaLine.textContent = metaSummary;
  els.fixesRepoTitle.textContent = `Fix & Cleanup Suggestions — ${report.repository}`;
  els.fixesMetaLine.textContent = metaSummary;
  els.xrayRepoTitle.textContent = `Repo X-Ray — ${report.repository}`;
  els.xrayMetaLine.textContent = metaSummary;

  els.kpiFiles.textContent = summary.files_scanned.toLocaleString();
  els.kpiBytes.textContent = `${summary.total_size_human} regular data`;
  els.kpiFindings.textContent = String(report.findings.length);
  els.kpiPassed.textContent = `${summary.checks_passed}/${summary.total_core_checks}`;
  els.kpiCritical.textContent = String(summary.critical_findings);
  els.kpiWarnings.textContent = String(summary.high_findings + summary.medium_findings);

  els.reviewHeadline.textContent = note.headline;
  els.reviewPositives.innerHTML = note.positives.length
    ? note.positives.map((p) => `<li>${escapeHtml(p)}</li>`).join("")
    : "<li>No baseline strengths recorded yet.</li>";
  els.reviewAttention.innerHTML = note.attention_items.length
    ? note.attention_items.map((a) => `<li>${escapeHtml(a)}</li>`).join("")
    : "<li>No urgent issues flagged.</li>";
  els.reviewNextAction.textContent = note.suggested_next_action;
  els.reviewDisclaimer.textContent = note.scope_disclaimer;

  renderCoreChecks(report);
  renderSecurityTab(report);
  renderFixesAndCleanupTab(report);
  renderXRay(report);
  renderFindingsSection(report);
  renderDeepDiveTabs(report);
  recordScanHistory(report);
  syncAssistantRepoBadge(report.repository);
}

function downloadFile(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

async function runScan(targetTab = "errors", explicitTarget = null, explicitMode = null) {
  clearError();

  if (explicitMode) setMode(explicitMode);
  if (explicitTarget !== null) els.targetInput.value = explicitTarget;

  const target = els.targetInput.value.trim();
  const threshold = Number(els.thresholdInput.value || 1.0);
  const token = els.tokenInput.value.trim();

  const useSnapshot =
    state.mode !== "github" &&
    state.folderSnapshot &&
    target === state.folderSnapshotLabel;

  els.scanSubmit.disabled = true;
  els.scanSubmit.querySelector(".btn-label").textContent = "Scanning...";
  setPipelineRunning(true, null);

  try {
    const requestPayload = useSnapshot
      ? {
          mode: "snapshot",
          target: state.folderSnapshot.repository,
          threshold_mib: threshold,
          snapshot: state.folderSnapshot,
        }
      : {
          mode: state.mode,
          target,
          threshold_mib: threshold,
          token: state.mode === "github" && token ? token : undefined,
        };

    const resp = await fetch(apiUrl("/api/scan"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestPayload),
    });
    const payload = await resp.json();
    if (!resp.ok) {
      throw new Error(payload.error || `Scan failed with HTTP ${resp.status}`);
    }
    renderReport(payload);
    if (targetTab) showViewTab(targetTab);
    return payload;
  } catch (err) {
    showError(err.message || "Could not complete scan.");
    showViewTab("scanner");
    setPipelineRunning(false, state.lastPayload ? state.lastPayload.report : null);
    return null;
  } finally {
    els.scanSubmit.disabled = false;
    els.scanSubmit.querySelector(".btn-label").textContent = "Run Scan";
  }
}

async function openTab(tabName) {
  const safeTab = resolveTabName(tabName);
  if (NO_SCAN_REQUIRED_TABS.has(safeTab)) {
    showViewTab(safeTab);
    if (safeTab === "scanner") {
      setTimeout(() => els.targetInput.focus(), 160);
    }
    return;
  }
  if (state.lastPayload) {
    showViewTab(safeTab);
    return;
  }
  await runScan(safeTab);
}

function setDemoLiveStatus(stepsHtml, subtitle = "") {
  if (!els.demoLiveStatus) return;
  els.demoLiveStatus.classList.remove("hidden");
  els.demoLiveStatus.innerHTML = `
    <div class="demo-live-steps">${stepsHtml}</div>
    ${subtitle ? `<span class="mono-text">${escapeHtml(subtitle)}</span>` : ""}
  `;
}

function buildCategoryPillsHtml(categories = {}) {
  const order = ["Source code", "Tests", "Documentation", "Configuration", "Other"];
  return order
    .map((cat) => `<span class="cat-tag">${escapeHtml(cat)}: ${Number(categories[cat] || 0)}</span>`)
    .join("");
}

async function runDemoComparison() {
  if (!els.runDemoCompareBtn || !els.demoCompareOutput) return;
  els.runDemoCompareBtn.disabled = true;
  els.runDemoCompareBtn.textContent = "Running Live Demo Scan...";
  if (typeof window.setRepoHealth3DBurst === "function") {
    window.setRepoHealth3DBurst(true);
  }

  const beforePath = state.samplePaths.demo_before || "samples/demo_before";
  const afterPath = state.samplePaths.demo_after || "samples/demo_after";

  setDemoLiveStatus(
    `<span class="demo-step-pill running">● 1. Scanning Pre-Fix Repo (demo_before)</span>` +
      `<span class="demo-step-pill running">● 2. Scanning Deployed Repo (demo_after)</span>` +
      `<span class="demo-step-pill">3. Hydrating Website Dashboard</span>`,
    "Executing live /api/scan checks..."
  );

  try {
    const respBefore = await fetch(apiUrl("/api/scan"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: "local", target: beforePath, threshold_mib: 1.0 }),
    });
    const beforeData = await respBefore.json();
    if (!respBefore.ok || !beforeData.report) {
      throw new Error(beforeData.error || `Pre-fix demo scan failed (HTTP ${respBefore.status}).`);
    }

    setDemoLiveStatus(
      `<span class="demo-step-pill done">✓ 1. Pre-Fix Scanned (${beforeData.report.findings.length} findings)</span>` +
        `<span class="demo-step-pill running">● 2. Scanning Deployed Repo (demo_after)</span>` +
        `<span class="demo-step-pill">3. Hydrating Website Dashboard</span>`,
      "Verifying post-deployment structure..."
    );

    const respAfter = await fetch(apiUrl("/api/scan"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: "local", target: afterPath, threshold_mib: 1.0 }),
    });
    const afterData = await respAfter.json();
    if (!respAfter.ok || !afterData.report) {
      throw new Error(afterData.error || `Post-fix demo scan failed (HTTP ${respAfter.status}).`);
    }

    const rBefore = beforeData.report;
    const rAfter = afterData.report;

    // Load the deployed post-fix scan into the live website right away so all tabs work immediately.
    let activePreview = "after";
    renderReport(afterData);
    if (els.targetInput) els.targetInput.value = afterPath;

    setDemoLiveStatus(
      `<span class="demo-step-pill done">✓ 1. Pre-Fix Scanned (${rBefore.summary.checks_passed}/${rBefore.summary.total_core_checks})</span>` +
        `<span class="demo-step-pill done">✓ 2. Post-Fix Scanned (${rAfter.summary.checks_passed}/${rAfter.summary.total_core_checks})</span>` +
        `<span class="demo-step-pill done">✓ 3. Live Website Demo Loaded</span>`,
      `Dashboard synced (${rAfter.xray.total_files} files mapped · 0 .env leaks)`
    );

    const beforeTrackedOrEnv =
      (rBefore.checks.git_tracking.tracked_and_on_disk || []).length +
      (rBefore.checks.git_tracking.on_disk_only || []).length;
    const afterTrackedOrEnv =
      (rAfter.checks.git_tracking.tracked_and_on_disk || []).length +
      (rAfter.checks.git_tracking.on_disk_only || []).length;

    els.demoCompareOutput.innerHTML = `
      <div class="demo-span-full demo-delta-grid">
        <div class="demo-delta-card">
          <span class="demo-delta-label">CORE HEALTH CHECKS</span>
          <div class="demo-delta-values">
            <span>${rBefore.summary.checks_passed}/${rBefore.summary.total_core_checks}</span>
            <span class="demo-delta-arrow">→</span>
            <span>${rAfter.summary.checks_passed}/${rAfter.summary.total_core_checks} PASS</span>
          </div>
          <span class="demo-delta-sub">README, Licence, .gitignore, Sizes, .env, Tests</span>
        </div>
        <div class="demo-delta-card">
          <span class="demo-delta-label">REPOSITORY SIZE</span>
          <div class="demo-delta-values">
            <span>${escapeHtml(rBefore.summary.total_size_human)}</span>
            <span class="demo-delta-arrow">→</span>
            <span>${escapeHtml(rAfter.summary.total_size_human)}</span>
          </div>
          <span class="demo-delta-sub">Removed ${rBefore.cleanup_suggestions.length} bloated archive/temp item(s)</span>
        </div>
        <div class="demo-delta-card">
          <span class="demo-delta-label">EXPOSED .ENV PATHS</span>
          <div class="demo-delta-values">
            <span>${beforeTrackedOrEnv} Flagged</span>
            <span class="demo-delta-arrow">→</span>
            <span>${afterTrackedOrEnv} Exposed</span>
          </div>
          <span class="demo-delta-sub">Replaced secret .env with safe .env.example</span>
        </div>
        <div class="demo-delta-card">
          <span class="demo-delta-label">HIGH &amp; MEDIUM ISSUES</span>
          <div class="demo-delta-values">
            <span>${rBefore.summary.high_findings + rBefore.summary.medium_findings}</span>
            <span class="demo-delta-arrow">→</span>
            <span>${rAfter.summary.high_findings + rAfter.summary.medium_findings}</span>
          </div>
          <span class="demo-delta-sub">${rAfter.checks.tests.test_files.length} automated test file(s) added</span>
        </div>
      </div>

      <div class="demo-span-full demo-tour-bar">
        <div class="demo-tour-head">
          <div>
            <span class="section-kicker">LIVE WEBSITE DEMO LOADED</span>
            <strong id="demo-active-dataset-label">Currently loaded into all website tabs: Post-Fix Deployed Repo (${escapeHtml(rAfter.repository)})</strong>
          </div>
          <div class="demo-tour-actions">
            <button type="button" class="btn-ghost btn-sm" id="demo-load-before-btn">Switch Website to Pre-Fix (Unhealthy)</button>
            <button type="button" class="btn-lime btn-sm" id="demo-load-after-btn">Switch Website to Post-Fix (Deployed)</button>
          </div>
        </div>
        <div class="demo-tour-actions">
          <button type="button" class="btn-ghost btn-sm" data-demo-nav="errors">1. Error Detection &amp; Charts →</button>
          <button type="button" class="btn-ghost btn-sm" data-demo-nav="security">2. Security Risk &amp; .env Audit →</button>
          <button type="button" class="btn-ghost btn-sm" data-demo-nav="fixes">3. Fix &amp; Cleanup Suggestions →</button>
          <button type="button" class="btn-ghost btn-sm" data-demo-nav="xray">4. Repo X-Ray Structure Map →</button>
          <button type="button" class="btn-ghost btn-sm" id="demo-open-html-report">5. Open Full HTML Report ↗</button>
        </div>
      </div>

      <div class="ba-box ba-before">
        <span class="ba-tag">BEFORE FIXES · ${escapeHtml(rBefore.repository)}</span>
        <h4>Checks Passed: ${rBefore.summary.checks_passed}/${rBefore.summary.total_core_checks} · ${rBefore.findings.length} Findings</h4>
        <p class="mono-text">Files: ${rBefore.xray.total_files} · Size: ${escapeHtml(rBefore.summary.total_size_human)} · Cleanup items: ${rBefore.cleanup_suggestions.length}</p>
        <div class="demo-cat-pills">${buildCategoryPillsHtml(rBefore.xray.categories)}</div>
        <ul class="review-list attention">
          ${rBefore.findings.map((f) => `<li><strong>[${escapeHtml(f.severity)}]</strong> ${escapeHtml(f.title)}</li>`).join("")}
        </ul>
        <div class="demo-tree-box">
          ${rBefore.xray.tree ? renderTreeNodeHtml(rBefore.xray.tree, 0) : '<p class="mono-text">No files mapped.</p>'}
        </div>
        <div class="card-footer-actions">
          <button type="button" class="btn-ghost btn-sm" id="inspect-demo-before">Inspect Errors &amp; Cleanup →</button>
        </div>
      </div>

      <div class="ba-box ba-after">
        <span class="ba-tag">AFTER FIXES · DEPLOYED REPO PREVIEW (${escapeHtml(rAfter.repository)})</span>
        <h4>Checks Passed: ${rAfter.summary.checks_passed}/${rAfter.summary.total_core_checks} · Clean Deployment Ready</h4>
        <p class="mono-text">Files: ${rAfter.xray.total_files} · Size: ${escapeHtml(rAfter.summary.total_size_human)} · Tracked .env: 0 · Cleanup items: ${rAfter.cleanup_suggestions.length}</p>
        <div class="demo-cat-pills">${buildCategoryPillsHtml(rAfter.xray.categories)}</div>
        <ul class="review-list positives">
          ${rAfter.review_note.positives.map((p) => `<li>${escapeHtml(p)}</li>`).join("")}
        </ul>
        <div class="demo-tree-box">
          ${rAfter.xray.tree ? renderTreeNodeHtml(rAfter.xray.tree, 0) : '<p class="mono-text">No files mapped.</p>'}
        </div>
        <div class="card-footer-actions">
          <button type="button" class="btn-lime btn-sm" id="inspect-demo-after">Inspect Clean Repo X-Ray →</button>
        </div>
      </div>

      <div class="demo-span-full demo-changelog-box">
        <span class="section-kicker">REMEDIATION DIFF · HOW THE REPO BECAME DEPLOYMENT-READY</span>
        <div class="demo-changelog-grid">
          <div class="demo-change-item"><strong>+ README.md</strong>Added project overview, installation &amp; usage sections.</div>
          <div class="demo-change-item"><strong>+ LICENSE</strong>Added MIT Licence defining reuse permissions.</div>
          <div class="demo-change-item"><strong>+ .gitignore</strong>Excluded <code>.env</code>, <code>__pycache__/</code>, and archives.</div>
          <div class="demo-change-item"><strong>~ .env → .env.example</strong>Removed secret file; kept safe placeholder template.</div>
          <div class="demo-change-item"><strong>- data/large_dataset.zip</strong>Removed 1.17 MiB archive exceeding the 1 MiB threshold.</div>
          <div class="demo-change-item"><strong>+ tests/test_utils.py</strong>Added automated unit test coverage file.</div>
        </div>
      </div>
    `;

    const datasetLabel = document.getElementById("demo-active-dataset-label");
    const syncActiveDataset = (which) => {
      activePreview = which;
      const chosenData = which === "before" ? beforeData : afterData;
      const chosenPath = which === "before" ? beforePath : afterPath;
      renderReport(chosenData);
      if (els.targetInput) els.targetInput.value = chosenPath;
      if (datasetLabel) {
        datasetLabel.textContent =
          which === "before"
            ? `Currently loaded into all website tabs: Pre-Fix Unhealthy Repo (${rBefore.repository})`
            : `Currently loaded into all website tabs: Post-Fix Deployed Repo (${rAfter.repository})`;
      }
    };

    document.getElementById("demo-load-before-btn")?.addEventListener("click", () => syncActiveDataset("before"));
    document.getElementById("demo-load-after-btn")?.addEventListener("click", () => syncActiveDataset("after"));

    els.demoCompareOutput.querySelectorAll("[data-demo-nav]").forEach((btn) => {
      btn.addEventListener("click", () => {
        syncActiveDataset(activePreview);
        showViewTab(btn.dataset.demoNav || "errors");
      });
    });

    document.getElementById("demo-open-html-report")?.addEventListener("click", () => {
      syncActiveDataset(activePreview);
      if (state.lastPayload && state.lastPayload.exports && state.lastPayload.exports.html) {
        const htmlBlob = new Blob([state.lastPayload.exports.html], { type: "text/html;charset=utf-8" });
        const url = URL.createObjectURL(htmlBlob);
        window.open(url, "_blank", "noopener");
      }
    });

    document.getElementById("inspect-demo-before")?.addEventListener("click", () => {
      syncActiveDataset("before");
      showViewTab("fixes");
    });
    document.getElementById("inspect-demo-after")?.addEventListener("click", () => {
      syncActiveDataset("after");
      showViewTab("xray");
    });

    els.demoCompareOutput.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    setDemoLiveStatus(
      `<span class="demo-step-pill running">! Live Demo Scan Error</span>`,
      err.message || "Could not connect to /api/scan"
    );
    els.demoCompareOutput.innerHTML = `<div class="demo-span-full error-banner">${escapeHtml(err.message || "Demo scan failed")}</div>`;
  } finally {
    if (typeof window.setRepoHealth3DBurst === "function") {
      window.setRepoHealth3DBurst(false);
    }
    els.runDemoCompareBtn.disabled = false;
    els.runDemoCompareBtn.textContent = "Run Live Deployment Demo Scan";
  }
}

// Local Prototype Login / Sign Up (Email, Phone OTP, GitHub, Google)
function syncAuthFields() {
  const isSignup = state.authMode === "signup";
  const isPhone = state.authChannel === "phone";

  if (els.authCardTitle) {
    els.authCardTitle.textContent = isSignup ? "Create Your Account" : "Sign In to Your Account";
  }

  els.authNameWrap.classList.toggle("hidden", !isSignup);
  if (els.authRoleWrap) els.authRoleWrap.classList.toggle("hidden", !isSignup);

  if (els.authEmailWrap) els.authEmailWrap.classList.toggle("hidden", isPhone);
  if (els.authPasswordWrap) els.authPasswordWrap.classList.toggle("hidden", isPhone);
  if (els.authConfirmWrap) els.authConfirmWrap.classList.toggle("hidden", isPhone || !isSignup);

  if (els.authPhoneWrap) els.authPhoneWrap.classList.toggle("hidden", !isPhone);
  if (els.authOtpWrap) els.authOtpWrap.classList.toggle("hidden", !isPhone);

  if (els.authEmail) els.authEmail.required = !isPhone;
  if (els.authPassword) els.authPassword.required = !isPhone;
  if (els.authConfirmPassword) els.authConfirmPassword.required = !isPhone && isSignup;
  if (els.authPhone) els.authPhone.required = isPhone;
  if (els.authOtp) els.authOtp.required = isPhone;

  if (els.authSubmitBtn) {
    if (isPhone) {
      els.authSubmitBtn.textContent = isSignup ? "Verify & Sign Up" : "Verify & Sign In";
    } else {
      els.authSubmitBtn.textContent = isSignup ? "Sign Up" : "Sign In";
    }
  }
  if (els.authSwitchPrompt && els.authSwitchLink) {
    els.authSwitchPrompt.textContent = isSignup ? "I'm already a member!" : "Don't have an account?";
    els.authSwitchLink.textContent = isSignup ? "Sign In" : "Sign Up";
  }
}

function setAuthMode(mode) {
  state.authMode = mode;
  syncAuthFields();
  els.authMessage.classList.add("hidden");
  syncBackgroundForView();
}

function setAuthChannel(channel) {
  state.authChannel = channel === "phone" ? "phone" : "email";
  els.authChannelButtons.forEach((b) => {
    const active = b.dataset.authChannel === state.authChannel;
    b.classList.toggle("active", active);
  });
  syncAuthFields();
  els.authMessage.classList.add("hidden");
}

function renderAccountStatus() {
  try {
    const user = JSON.parse(localStorage.getItem("repohealth_current_user") || "null");
    if (user && (user.email || user.phone || user.handle)) {
      if (els.authLogoutBtn) els.authLogoutBtn.classList.remove("hidden");
      if (els.navAccountBtn) {
        els.navAccountBtn.textContent = user.name ? user.name.split(" ")[0] : "Account";
      }
    } else {
      if (els.authLogoutBtn) els.authLogoutBtn.classList.add("hidden");
      if (els.navAccountBtn) {
        els.navAccountBtn.textContent = "Login / Sign Up";
      }
    }
  } catch {
    // Ignore storage issues
  }
}

els.authChannelButtons.forEach((btn) => {
  btn.addEventListener("click", () => setAuthChannel(btn.dataset.authChannel));
});

if (els.authSwitchLink) {
  els.authSwitchLink.addEventListener("click", () => {
    setAuthMode(state.authMode === "login" ? "signup" : "login");
  });
}

els.authEyeButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    const target = document.getElementById(btn.dataset.togglePass);
    if (!target) return;
    target.type = target.type === "password" ? "text" : "password";
  });
});

if (els.authSendOtpBtn) {
  els.authSendOtpBtn.addEventListener("click", () => {
    const digits = (els.authPhone?.value || "").replace(/\D+/g, "");
    if (digits.length < 7) {
      els.authMessage.textContent = "Enter a valid phone number (at least 7 digits) first.";
      els.authMessage.classList.remove("hidden");
      return;
    }
    const code = String(Math.floor(100000 + Math.random() * 900000));
    state.demoOtp = code;
    const fullPhone = `${els.authCountryCode?.value || "+91"} ${digits}`;
    els.authMessage.textContent = `Demo OTP for ${fullPhone} (local prototype, no SMS sent): ${code}`;
    els.authMessage.classList.remove("hidden");
    if (els.authOtp) els.authOtp.focus();
  });
}

function openProviderPrompt(provider) {
  state.authProviderPending = provider;
  if (!els.authProviderPrompt) return;
  els.authProviderPrompt.classList.remove("hidden");
  if (provider === "github") {
    els.authProviderLabel.textContent = "GITHUB USERNAME (LOCAL PROTOTYPE)";
    els.authProviderInput.type = "text";
    els.authProviderInput.placeholder = "e.g., octocat";
  } else {
    els.authProviderLabel.textContent = "GOOGLE EMAIL (LOCAL PROTOTYPE)";
    els.authProviderInput.type = "email";
    els.authProviderInput.placeholder = "e.g., developer@gmail.com";
  }
  els.authProviderInput.value = "";
  els.authProviderInput.focus();
}

if (els.authGithubBtn) {
  els.authGithubBtn.addEventListener("click", () => openProviderPrompt("github"));
}
if (els.authGoogleBtn) {
  els.authGoogleBtn.addEventListener("click", () => openProviderPrompt("google"));
}

if (els.authProviderConfirm) {
  els.authProviderConfirm.addEventListener("click", () => {
    const val = (els.authProviderInput?.value || "").trim();
    const provider = state.authProviderPending;
    if (!val) {
      els.authMessage.textContent = `Enter your ${provider === "github" ? "GitHub username" : "Google email"} to continue.`;
      els.authMessage.classList.remove("hidden");
      return;
    }
    const cleanHandle = provider === "github" ? val.replace(/^@/, "") : val;
    const role = els.authRole?.value || "Reviewer";
    const userObj =
      provider === "github"
        ? { name: `@${cleanHandle}`, handle: cleanHandle, provider: "github", role }
        : { name: cleanHandle.split("@")[0], email: cleanHandle, provider: "google", role };

    localStorage.setItem("repohealth_current_user", JSON.stringify(userObj));
    els.authProviderPrompt.classList.add("hidden");
    const actionLabel = state.authMode === "signup" ? "Signed up" : "Signed in";
    els.authMessage.textContent = `${actionLabel} via ${provider === "github" ? "GitHub" : "Google"} (local prototype) as ${userObj.name}.`;
    els.authMessage.classList.remove("hidden");
    renderAccountStatus();
  });
}

if (els.authForm) {
  els.authForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const users = JSON.parse(localStorage.getItem("repohealth_users") || "{}");
    const role = els.authRole?.value || "Reviewer";

    if (state.authChannel === "phone") {
      const digits = (els.authPhone?.value || "").replace(/\D+/g, "");
      const otpVal = (els.authOtp?.value || "").trim();
      if (digits.length < 7) {
        els.authMessage.textContent = "Enter a valid phone number.";
        els.authMessage.classList.remove("hidden");
        return;
      }
      if (!state.demoOtp) {
        els.authMessage.textContent = "Click 'Send OTP' to generate your demo verification code.";
        els.authMessage.classList.remove("hidden");
        return;
      }
      if (otpVal !== state.demoOtp) {
        els.authMessage.textContent = "Verification code does not match the generated demo OTP.";
        els.authMessage.classList.remove("hidden");
        return;
      }
      const fullPhone = `${els.authCountryCode?.value || "+91"}${digits}`;
      const name = els.authName.value.trim() || `User-${digits.slice(-4)}`;
      const userObj = { name, phone: fullPhone, provider: "phone", role };
      users[fullPhone] = userObj;
      localStorage.setItem("repohealth_users", JSON.stringify(users));
      localStorage.setItem("repohealth_current_user", JSON.stringify(userObj));
      els.authMessage.textContent = `${state.authMode === "signup" ? "Account created" : "Signed in"} locally with phone ${fullPhone}.`;
      els.authMessage.classList.remove("hidden");
      renderAccountStatus();
      return;
    }

    const email = els.authEmail.value.trim().toLowerCase();
    const password = els.authPassword.value;
    const confirmPassword = els.authConfirmPassword ? els.authConfirmPassword.value : password;
    const name = els.authName.value.trim() || email.split("@")[0];

    if (state.authMode === "signup") {
      if (password !== confirmPassword) {
        els.authMessage.textContent = "Passwords do not match. Please re-enter them.";
        els.authMessage.classList.remove("hidden");
        return;
      }
      users[email] = { name, email, role, provider: "email", passwordHashHint: password.length };
      localStorage.setItem("repohealth_users", JSON.stringify(users));
      localStorage.setItem("repohealth_current_user", JSON.stringify({ name, email, role, provider: "email" }));
      els.authMessage.textContent = `Account created and signed in locally as ${name} (${role}).`;
      els.authMessage.classList.remove("hidden");
    } else {
      const existing = users[email] || { name: email.split("@")[0], email, role: "Reviewer", provider: "email" };
      localStorage.setItem("repohealth_current_user", JSON.stringify(existing));
      els.authMessage.textContent = `Signed in locally as ${existing.name}.`;
      els.authMessage.classList.remove("hidden");
    }
    renderAccountStatus();
  });
}

if (els.authLogoutBtn) {
  els.authLogoutBtn.addEventListener("click", () => {
    localStorage.removeItem("repohealth_current_user");
    els.authMessage.textContent = "Signed out.";
    els.authMessage.classList.remove("hidden");
    renderAccountStatus();
  });
}

els.modeButtons.forEach((btn) => {
  btn.addEventListener("click", () => setMode(btn.dataset.mode));
});

els.tabButtons.forEach((btn) => {
  btn.addEventListener("click", () => activateDeepDiveTab(btn.dataset.tab));
});

els.exportButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    if (!state.lastPayload) return;
    const fmt = btn.dataset.export;
    const repoSlug = (state.lastPayload.report.repository || "repository").replace(/[^a-zA-Z0-9_-]+/g, "_");
    const exportsMap = state.lastPayload.exports;
    if (fmt === "json") downloadFile(exportsMap.json, `repo_health_${repoSlug}.json`, "application/json");
    if (fmt === "csv") downloadFile(exportsMap.csv, `repo_health_${repoSlug}.csv`, "text/csv");
    if (fmt === "html") downloadFile(exportsMap.html, `repo_health_${repoSlug}.html`, "text/html");
    if (fmt === "text") downloadFile(exportsMap.text, `repo_health_${repoSlug}.txt`, "text/plain");
  });
});

els.openReportButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    if (!state.lastPayload) return;
    const htmlBlob = new Blob([state.lastPayload.exports.html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(htmlBlob);
    window.open(url, "_blank", "noopener");
  });
});

els.copyReviewBtn.addEventListener("click", async () => {
  if (!state.lastPayload) return;
  try {
    await navigator.clipboard.writeText(state.lastPayload.report.review_note.plain_text);
    const orig = els.copyReviewBtn.textContent;
    els.copyReviewBtn.textContent = "Copied ✓";
    setTimeout(() => {
      els.copyReviewBtn.textContent = orig;
    }, 1800);
  } catch {
    // Clipboard blocked
  }
});

els.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await runScan("errors");
});

els.navTabTriggers.forEach((el) => {
  el.addEventListener("click", async (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button === 1) {
      return;
    }
    event.preventDefault();
    const targetTab = el.dataset.tabTarget || el.dataset.tabJump || "scanner";
    await openTab(targetTab);
  });
});

els.pipeNodes.forEach((node) => {
  node.style.cursor = "pointer";
  node.addEventListener("click", async () => {
    const step = node.dataset.pipeStep;
    if (step === "input") {
      await openTab("scanner");
      return;
    }
    if (step === "scanner") {
      await openTab("errors");
    } else if (step === "git") {
      await openTab("security");
    } else if (step === "report") {
      await openTab("fixes");
    }
  });
});

if (els.navStartCta) {
  els.navStartCta.addEventListener("click", async () => {
    await openTab("scanner");
  });
}

if (els.runDemoCompareBtn) {
  els.runDemoCompareBtn.addEventListener("click", runDemoComparison);
}

const SNAPSHOT_EXCLUDED_DIRS = new Set([
  ".git",
  ".hg",
  ".svn",
  "__pycache__",
  ".mypy_cache",
  ".pytest_cache",
  ".ruff_cache",
  ".tox",
  ".nox",
  ".venv",
  "venv",
  "env",
  "node_modules",
  "dist",
  "build",
  "target",
  ".idea",
  ".vscode",
]);

const SNAPSHOT_README_NAMES = new Set([
  "readme.md",
  "readme",
  "readme.rst",
  "readme.txt",
  "readme.adoc",
  "readme.markdown",
]);

async function buildSnapshotFromFileList(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return null;

  const firstParts = (files[0].webkitRelativePath || files[0].name).split("/").filter(Boolean);
  const repoName = firstParts.length > 1 ? firstParts[0] : "selected-folder";
  const entries = [];
  const excludedSet = new Set();
  let readmeText = null;
  let gitignoreText = null;

  for (const file of files) {
    if (entries.length >= 15000) break;
    const rawRel = (file.webkitRelativePath || file.name).replace(/\\/g, "/");
    const parts = rawRel.split("/").filter(Boolean);
    const relParts = parts.length > 1 && parts[0] === repoName ? parts.slice(1) : parts;
    if (!relParts.length) continue;

    const exIdx = relParts.slice(0, -1).findIndex((p) => SNAPSHOT_EXCLUDED_DIRS.has(p.toLowerCase()));
    if (exIdx !== -1) {
      excludedSet.add(relParts.slice(0, exIdx + 1).join("/"));
      continue;
    }

    const relPath = relParts.join("/");
    entries.push({
      path: relPath,
      size_bytes: Number(file.size || 0),
      directory: false,
    });

    // Safely inspect only root README and root .gitignore text (never .env* or arbitrary files)
    if (relParts.length === 1 && file.size <= 64 * 1024) {
      const lowerName = relParts[0].toLowerCase();
      if (readmeText === null && SNAPSHOT_README_NAMES.has(lowerName)) {
        try {
          readmeText = await file.text();
        } catch {
          readmeText = null;
        }
      } else if (gitignoreText === null && lowerName === ".gitignore") {
        try {
          gitignoreText = await file.text();
        } catch {
          gitignoreText = null;
        }
      }
    }
  }

  return {
    repository: repoName,
    entries,
    excluded_paths: Array.from(excludedSet),
    readme_text: readmeText,
    gitignore_text: gitignoreText,
    truncated: files.length > 15000,
  };
}

if (els.browseFolderBtn && els.folderPickerInput) {
  els.browseFolderBtn.addEventListener("click", () => {
    els.folderPickerInput.value = "";
    els.folderPickerInput.click();
  });

  els.folderPickerInput.addEventListener("change", async () => {
    clearError();
    const files = els.folderPickerInput.files;
    if (!files || !files.length) return;
    setMode("local");
    const snapshot = await buildSnapshotFromFileList(files);
    if (!snapshot) return;
    state.folderSnapshot = snapshot;
    state.folderSnapshotLabel = `Browser Folder: ${snapshot.repository} (${snapshot.entries.length} files)`;
    els.targetInput.value = state.folderSnapshotLabel;
    await runScan("errors");
  });
}

if (els.targetInput) {
  els.targetInput.addEventListener("input", () => {
    if (state.folderSnapshot && els.targetInput.value !== state.folderSnapshotLabel) {
      state.folderSnapshot = null;
      state.folderSnapshotLabel = "";
    }
  });
}

if (els.themeToggleBtn) {
  els.themeToggleBtn.addEventListener("click", () => {
    applyTheme(state.theme === "rose" ? "velvet" : "rose");
  });
}

// ---------- SYNAPSE AI Coding Assistant UI ----------
const DEFAULT_ASSISTANT_WELCOME = `
  <div class="chat-msg chat-ai">
    <div class="chat-msg-head">
      <span class="chat-role-badge">SYNAPSE AI</span>
      <span class="mono-text">Ready · Multi-Language · Full-Stack · Repository-Aware</span>
    </div>
    <div class="chat-msg-body">
      <p>Ask any programming question, design a REST/GraphQL/WebSocket/gRPC API, architect a database schema, debug pasted code, or inspect your scanned repository.</p>
      <p class="mono-text">Security rule: Untrusted code is never executed automatically and .env file contents are never accessed or leaked.</p>
    </div>
  </div>
`;

function syncAssistantRepoBadge(repoName) {
  const label = repoName || (state.assistantRepoContext && state.assistantRepoContext.repository) || (state.lastPayload && state.lastPayload.report && state.lastPayload.report.repository);
  if (els.assistantRepoStatus) {
    els.assistantRepoStatus.textContent = label
      ? `Synced repo context: ${label} (paths & health metadata only)`
      : "No repository synced yet. Run a scan or analyze below.";
  }
  if (els.assistantActiveRepoBadge) {
    els.assistantActiveRepoBadge.textContent = label ? `Repo: ${label}` : "No Repo Context";
  }
}

function showAssistantError(msg) {
  if (!els.assistantErrorBanner) return;
  els.assistantErrorBanner.textContent = msg;
  els.assistantErrorBanner.classList.remove("hidden");
}

function clearAssistantError() {
  if (!els.assistantErrorBanner) return;
  els.assistantErrorBanner.textContent = "";
  els.assistantErrorBanner.classList.add("hidden");
}

function highlightCodeSafe(escapedCode) {
  let out = escapedCode;
  out = out.replace(/(#.*$|\/\/.*$)/gm, '<span class="tok-com">$1</span>');
  out = out.replace(/(&quot;[^&]*?&quot;|&#39;[^&]*?&#39;)/g, '<span class="tok-str">$1</span>');
  out = out.replace(
    /\b(def|class|return|import|from|as|if|elif|else|for|while|try|except|finally|with|async|await|const|let|var|function|export|default|public|private|interface|struct|impl|fn|func|package|SELECT|CREATE|TABLE|FROM|WHERE|INSERT|INTO|VALUES|UPDATE|DELETE|JOIN|INDEX)\b/g,
    '<span class="tok-kw">$1</span>'
  );
  out = out.replace(/\b(\d+(?:\.\d+)?)\b/g, '<span class="tok-num">$1</span>');
  return out;
}

function formatInlineMarkdownSafe(escapedText) {
  return escapedText
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function renderMarkdownBlocksSafe(escapedChunk) {
  const lines = escapedChunk.split(/\r?\n/);
  const htmlParts = [];
  let inUl = false;
  let inOl = false;

  const closeLists = () => {
    if (inUl) {
      htmlParts.push("</ul>");
      inUl = false;
    }
    if (inOl) {
      htmlParts.push("</ol>");
      inOl = false;
    }
  };

  lines.forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed) {
      closeLists();
      return;
    }
    if (trimmed.startsWith("#### ")) {
      closeLists();
      htmlParts.push(`<h4>${formatInlineMarkdownSafe(trimmed.slice(5))}</h4>`);
    } else if (trimmed.startsWith("### ")) {
      closeLists();
      htmlParts.push(`<h3>${formatInlineMarkdownSafe(trimmed.slice(4))}</h3>`);
    } else if (trimmed.startsWith("## ")) {
      closeLists();
      htmlParts.push(`<h3>${formatInlineMarkdownSafe(trimmed.slice(3))}</h3>`);
    } else if (trimmed.startsWith("&gt; ")) {
      closeLists();
      htmlParts.push(`<blockquote>${formatInlineMarkdownSafe(trimmed.slice(5))}</blockquote>`);
    } else if (/^[-*]\s+/.test(trimmed)) {
      if (inOl) {
        htmlParts.push("</ol>");
        inOl = false;
      }
      if (!inUl) {
        htmlParts.push("<ul>");
        inUl = true;
      }
      htmlParts.push(`<li>${formatInlineMarkdownSafe(trimmed.replace(/^[-*]\s+/, ""))}</li>`);
    } else if (/^\d+\.\s+/.test(trimmed)) {
      if (inUl) {
        htmlParts.push("</ul>");
        inUl = false;
      }
      if (!inOl) {
        htmlParts.push("<ol>");
        inOl = true;
      }
      htmlParts.push(`<li>${formatInlineMarkdownSafe(trimmed.replace(/^\d+\.\s+/, ""))}</li>`);
    } else {
      closeLists();
      htmlParts.push(`<p>${formatInlineMarkdownSafe(trimmed)}</p>`);
    }
  });
  closeLists();
  return htmlParts.join("");
}

function renderMarkdownSafe(rawMarkdown, codeStore = []) {
  const text = String(rawMarkdown || "");
  const fenceRegex = /```([a-zA-Z0-9_+#.-]*)\n([\s\S]*?)```/g;
  let lastIdx = 0;
  let resultHtml = "";
  let match;

  while ((match = fenceRegex.exec(text)) !== null) {
    const before = text.slice(lastIdx, match.index);
    if (before) {
      resultHtml += renderMarkdownBlocksSafe(escapeHtml(before));
    }
    const lang = (match[1] || "text").trim();
    const rawCode = match[2].replace(/\n$/, "");
    const codeIdx = codeStore.length;
    codeStore.push(rawCode);
    const highlighted = highlightCodeSafe(escapeHtml(rawCode));
    resultHtml += `
      <div class="code-block-wrap">
        <div class="code-block-head">
          <span class="code-lang-label">${escapeHtml(lang)}</span>
          <button type="button" class="copy-mini-btn" data-copy-code-idx="${codeIdx}">Copy Code</button>
        </div>
        <pre class="code-block-pre"><code>${highlighted}</code></pre>
      </div>
    `;
    lastIdx = fenceRegex.lastIndex;
  }

  const tail = text.slice(lastIdx);
  if (tail) {
    resultHtml += renderMarkdownBlocksSafe(escapeHtml(tail));
  }
  return resultHtml || "<p></p>";
}

function attachCopyHandlers(container, rawFullText, codeStore) {
  container.querySelectorAll("[data-copy-code-idx]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.dataset.copyCodeIdx);
      const snippet = codeStore[idx] || "";
      try {
        await navigator.clipboard.writeText(snippet);
        btn.textContent = "Copied ✓";
        setTimeout(() => {
          btn.textContent = "Copy Code";
        }, 1600);
      } catch {
        // Ignore clipboard denial
      }
    });
  });

  const fullBtn = container.querySelector("[data-copy-full-msg]");
  if (fullBtn) {
    fullBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(rawFullText);
        fullBtn.textContent = "Copied Response ✓";
        setTimeout(() => {
          fullBtn.textContent = "Copy Response";
        }, 1600);
      } catch {
        // Ignore clipboard denial
      }
    });
  }
}

function appendChatMessage(role, content, metaLabel = "", animateStream = false) {
  if (!els.assistantMessages) return;
  const card = document.createElement("div");
  card.className = `chat-msg ${role === "user" ? "chat-user" : "chat-ai"}`;

  const roleTitle = role === "user" ? "YOU" : "SYNAPSE AI";
  const copyBtnHtml = role === "assistant"
    ? '<button type="button" class="copy-mini-btn" data-copy-full-msg="1">Copy Response</button>'
    : "";

  card.innerHTML = `
    <div class="chat-msg-head">
      <span class="chat-role-badge">${roleTitle}</span>
      <div class="chat-msg-actions">
        ${metaLabel ? `<span class="mono-text">${escapeHtml(metaLabel)}</span>` : ""}
        ${copyBtnHtml}
      </div>
    </div>
    <div class="chat-msg-body"></div>
  `;

  els.assistantMessages.appendChild(card);
  const bodyEl = card.querySelector(".chat-msg-body");

  const finalizeRender = (textToRender) => {
    const codeStore = [];
    bodyEl.innerHTML = role === "user"
      ? renderMarkdownBlocksSafe(escapeHtml(textToRender))
      : renderMarkdownSafe(textToRender, codeStore);
    attachCopyHandlers(card, content, codeStore);
    els.assistantMessages.scrollTop = els.assistantMessages.scrollHeight;
  };

  if (role === "assistant" && animateStream && content.length > 40) {
    const step = Math.max(28, Math.ceil(content.length / 18));
    let cursor = step;
    const tick = () => {
      if (cursor >= content.length) {
        finalizeRender(content);
        return;
      }
      bodyEl.textContent = content.slice(0, cursor) + " ▌";
      els.assistantMessages.scrollTop = els.assistantMessages.scrollHeight;
      cursor += step;
      setTimeout(tick, 22);
    };
    tick();
  } else {
    finalizeRender(content);
  }
}

function syncModeBadges() {
  if (!els.assistantModeSelect) return;
  const opt = els.assistantModeSelect.options[els.assistantModeSelect.selectedIndex];
  const modeLabel = opt ? opt.textContent.replace(/^\d+\.\s*/, "") : els.assistantModeSelect.value;
  if (els.assistantActiveModeBadge) {
    els.assistantActiveModeBadge.textContent = modeLabel;
  }
  if (state.assistantCapabilities && els.assistantModeDesc) {
    const found = (state.assistantCapabilities.modes || []).find((m) => m.id === els.assistantModeSelect.value);
    if (found) els.assistantModeDesc.textContent = found.description;
  }
  if (els.assistantActiveLangBadge && els.assistantLangSelect) {
    els.assistantActiveLangBadge.textContent = els.assistantLangSelect.value || "Auto-detect";
  }
}

async function refreshAssistantHistory() {
  if (!els.assistantHistoryList) return;
  try {
    const url = state.assistantConversationId
      ? `/api/chat/history?conversation_id=${encodeURIComponent(state.assistantConversationId)}`
      : "/api/chat/history";
    const resp = await fetch(apiUrl(url));
    if (!resp.ok) return;
    const data = await resp.json();
    const sessions = data.sessions || [];
    if (!sessions.length) {
      els.assistantHistoryList.innerHTML = '<p class="assistant-helper-text">No saved conversations yet.</p>';
      return;
    }
    els.assistantHistoryList.innerHTML = sessions
      .map((s) => `
        <button type="button" class="history-item-btn ${s.conversation_id === state.assistantConversationId ? "active" : ""}" data-conv-id="${escapeHtml(s.conversation_id)}">
          <span>${escapeHtml(s.title || "Conversation")}</span>
          <span class="history-item-meta">${escapeHtml(s.mode)} · ${s.message_count} msg(s)</span>
        </button>
      `)
      .join("");

    els.assistantHistoryList.querySelectorAll("[data-conv-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await loadConversation(btn.dataset.convId);
      });
    });
  } catch {
    // Non-fatal
  }
}

async function loadConversation(conversationId) {
  if (!conversationId || !els.assistantMessages) return;
  try {
    const resp = await fetch(apiUrl(`/api/chat/history?conversation_id=${encodeURIComponent(conversationId)}`));
    if (!resp.ok) return;
    const data = await resp.json();
    state.assistantConversationId = data.conversation_id;
    els.assistantMessages.innerHTML = "";
    const msgs = data.messages || [];
    if (!msgs.length) {
      els.assistantMessages.innerHTML = DEFAULT_ASSISTANT_WELCOME;
    } else {
      msgs.forEach((m) => {
        const meta = m.role === "assistant" ? `${m.mode || "general"} · ${m.language || "auto"}` : "";
        appendChatMessage(m.role, m.content, meta, false);
      });
    }
    await refreshAssistantHistory();
  } catch {
    // Non-fatal
  }
}

async function loadAssistantCapabilities() {
  try {
    const resp = await fetch(apiUrl("/api/assistant/capabilities"));
    if (!resp.ok) return;
    const data = await resp.json();
    state.assistantCapabilities = data;
    if (els.assistantProviderMeta) {
      els.assistantProviderMeta.textContent = `Provider: ${data.provider} (${data.model}) · ${data.modes.length} Modes · ${data.languages.length}+ Languages`;
    }
    syncModeBadges();
  } catch {
    // Non-fatal
  }
}

async function sendAssistantRequest(endpoint, bodyPayload, userEchoText) {
  clearAssistantError();
  if (!els.assistantPromptInput) return;

  const streamOn = Boolean(els.assistantStreamToggle && els.assistantStreamToggle.checked);
  if (userEchoText) {
    appendChatMessage("user", userEchoText, els.assistantLangSelect?.value || "auto", false);
  }

  if (els.assistantTyping) els.assistantTyping.classList.remove("hidden");
  if (els.assistantSendBtn) els.assistantSendBtn.disabled = true;

  try {
    const resp = await fetch(apiUrl(endpoint), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...bodyPayload,
        conversation_id: state.assistantConversationId || undefined,
        stream: streamOn,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || `Request failed with HTTP ${resp.status}`);
    }

    if (data.conversation_id) state.assistantConversationId = data.conversation_id;
    if (data.language && els.assistantActiveLangBadge) {
      els.assistantActiveLangBadge.textContent = `${data.language}${data.framework ? " · " + data.framework : ""}`;
    }
    if (data.has_repo_context) syncAssistantRepoBadge();

    const meta = `${data.mode_label || data.mode} · ${data.language || "auto"} · ${data.provider}`;
    appendChatMessage("assistant", data.reply || data.analysis_markdown || "", meta, streamOn);
    await refreshAssistantHistory();
  } catch (err) {
    showAssistantError(err.message || "Assistant request failed.");
  } finally {
    if (els.assistantTyping) els.assistantTyping.classList.add("hidden");
    if (els.assistantSendBtn) els.assistantSendBtn.disabled = false;
  }
}

if (els.assistantModeSelect) {
  els.assistantModeSelect.addEventListener("change", syncModeBadges);
}
if (els.assistantLangSelect) {
  els.assistantLangSelect.addEventListener("change", syncModeBadges);
}

if (els.assistantToggleCodeBtn && els.assistantCodePanel) {
  els.assistantToggleCodeBtn.addEventListener("click", () => {
    els.assistantCodePanel.classList.toggle("hidden");
  });
}

if (els.assistantFileInput) {
  els.assistantFileInput.addEventListener("change", async () => {
    clearAssistantError();
    const file = els.assistantFileInput.files && els.assistantFileInput.files[0];
    if (!file) return;
    const lower = file.name.toLowerCase();
    if (lower === ".env" || (lower.startsWith(".env.") && !lower.endsWith(".example"))) {
      showAssistantError("Blocked: .env secret files cannot be uploaded into chat.");
      els.assistantFileInput.value = "";
      return;
    }
    if (file.size > 128 * 1024) {
      showAssistantError("File exceeds 128 KiB limit for interactive code inspection.");
      els.assistantFileInput.value = "";
      return;
    }
    const content = await file.text();
    state.assistantUploadedFilename = file.name;
    if (els.assistantCodeInput) els.assistantCodeInput.value = content;
    if (els.assistantCodePanel) els.assistantCodePanel.classList.remove("hidden");
    if (els.assistantFileTag) els.assistantFileTag.textContent = `Loaded: ${file.name}`;
  });
}

if (els.assistantForm) {
  els.assistantForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = (els.assistantPromptInput?.value || "").trim();
    if (!message) return;
    const mode = els.assistantModeSelect ? els.assistantModeSelect.value : "general";
    const language = els.assistantLangSelect && els.assistantLangSelect.value ? els.assistantLangSelect.value : null;
    const code = els.assistantCodeInput ? els.assistantCodeInput.value : "";
    const endpoint = mode === "api_dev" ? "/api/api-assistant/generate" : "/api/chat";
    els.assistantPromptInput.value = "";
    await sendAssistantRequest(
      endpoint,
      {
        message,
        prompt: message,
        mode,
        language,
        code: code || undefined,
        filename: state.assistantUploadedFilename || undefined,
        repo_context: state.assistantRepoContext || undefined,
        report_dict: state.lastPayload ? state.lastPayload.report : undefined,
      },
      message
    );
  });
}

if (els.assistantPromptInput) {
  els.assistantPromptInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      els.assistantForm?.requestSubmit();
    }
  });
}

els.assistantChips.forEach((chip) => {
  chip.addEventListener("click", async () => {
    const promptText = chip.dataset.prompt || chip.textContent.trim();
    const targetMode = chip.dataset.mode || "general";
    const targetLang = chip.dataset.lang !== undefined ? chip.dataset.lang : "";
    if (els.assistantModeSelect) els.assistantModeSelect.value = targetMode;
    if (els.assistantLangSelect) els.assistantLangSelect.value = targetLang;
    syncModeBadges();
    if ((targetMode === "debugger" || promptText.toLowerCase().includes("explain")) && !(els.assistantCodeInput?.value.trim())) {
      if (els.assistantCodePanel) els.assistantCodePanel.classList.remove("hidden");
      if (els.assistantPromptInput) els.assistantPromptInput.value = promptText;
      els.assistantCodeInput?.focus();
      return;
    }
    if (els.assistantPromptInput) els.assistantPromptInput.value = promptText;
    els.assistantForm?.requestSubmit();
  });
});

async function runCodeAction(endpoint, echoLabel) {
  clearAssistantError();
  const code = els.assistantCodeInput ? els.assistantCodeInput.value : "";
  if (!code.trim()) {
    if (els.assistantCodePanel) els.assistantCodePanel.classList.remove("hidden");
    showAssistantError("Paste or upload source code first before running code explanation, debugging, or review.");
    return;
  }
  const language = els.assistantLangSelect && els.assistantLangSelect.value ? els.assistantLangSelect.value : null;
  await sendAssistantRequest(
    endpoint,
    {
      code,
      language,
      filename: state.assistantUploadedFilename || undefined,
    },
    echoLabel
  );
}

if (els.assistantExplainCodeBtn) {
  els.assistantExplainCodeBtn.addEventListener("click", () => runCodeAction("/api/code/explain", "Explain attached code line by line"));
}
if (els.assistantDebugCodeBtn) {
  els.assistantDebugCodeBtn.addEventListener("click", () => runCodeAction("/api/code/debug", "Debug attached code"));
}
if (els.assistantReviewCodeBtn) {
  els.assistantReviewCodeBtn.addEventListener("click", () => runCodeAction("/api/code/review", "Review attached code"));
}

if (els.assistantAnalyzeRepoBtn) {
  els.assistantAnalyzeRepoBtn.addEventListener("click", async () => {
    clearAssistantError();
    const target = (els.assistantRepoTarget?.value || els.targetInput?.value || "").trim();
    if (!target) {
      showAssistantError("Enter a local folder path or GitHub URL to analyze.");
      return;
    }
    const mode = target.toLowerCase().startsWith("http") ? "github" : "local";
    if (els.assistantTyping) els.assistantTyping.classList.remove("hidden");
    try {
      const resp = await fetch(apiUrl("/api/project/analyze"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          target,
          mode,
          conversation_id: state.assistantConversationId || undefined,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.error || `Project analysis failed (${resp.status})`);
      }
      state.assistantConversationId = data.conversation_id;
      state.assistantRepoContext = data.repository_context;
      if (data.report) {
        renderReport({ report: data.report, exports: state.lastPayload?.exports || {} });
      }
      syncAssistantRepoBadge(data.repository_context?.repository);
      appendChatMessage("assistant", data.analysis_markdown || "", `Repository Context · ${data.repository_context?.repository || target}`, true);
      await refreshAssistantHistory();
    } catch (err) {
      showAssistantError(err.message || "Could not analyze repository.");
    } finally {
      if (els.assistantTyping) els.assistantTyping.classList.add("hidden");
    }
  });
}

if (els.assistantNewChatBtn) {
  els.assistantNewChatBtn.addEventListener("click", async () => {
    state.assistantConversationId = null;
    clearAssistantError();
    if (els.assistantMessages) {
      els.assistantMessages.innerHTML = DEFAULT_ASSISTANT_WELCOME;
    }
    await refreshAssistantHistory();
  });
}

if (els.assistantClearChatBtn) {
  els.assistantClearChatBtn.addEventListener("click", async () => {
    clearAssistantError();
    const url = state.assistantConversationId
      ? `/api/chat/history?conversation_id=${encodeURIComponent(state.assistantConversationId)}`
      : "/api/chat/history";
    await fetch(apiUrl(url), { method: "DELETE" });
    state.assistantConversationId = null;
    if (els.assistantMessages) {
      els.assistantMessages.innerHTML = DEFAULT_ASSISTANT_WELCOME;
    }
    await refreshAssistantHistory();
  });
}

async function probeBackendConnection() {
  if (els.apiBaseInput) els.apiBaseInput.value = state.apiBase;
  const labelHost = state.apiBase ? state.apiBase.replace(/^https?:\/\//i, "") : "Local";
  try {
    const resp = await fetch(apiUrl("/api/health"));
    if (!resp.ok) throw new Error("Unhealthy");
    const info = await resp.json();
    const tag = info.runtime === "render" ? "Render" : state.apiBase ? "Remote" : "Local";
    if (els.apiConfigBtn) els.apiConfigBtn.textContent = `API: ${tag}`;
    if (els.apiConfigStatus) {
      els.apiConfigStatus.textContent = `Connected (${labelHost} · runtime=${info.runtime || "local"})`;
    }
    return true;
  } catch {
    if (els.apiConfigBtn) els.apiConfigBtn.textContent = "API: Offline";
    if (els.apiConfigStatus) {
      els.apiConfigStatus.textContent = "Backend unreachable. Paste your Render backend URL (e.g. https://your-api.onrender.com) and click Connect & Save.";
    }
    const isRemoteHost = !/^(127\.0\.0\.1|localhost)$/i.test(window.location.hostname || "");
    if (isRemoteHost && els.apiConfigDrawer) {
      els.apiConfigDrawer.classList.remove("hidden");
    }
    return false;
  }
}

if (els.apiConfigBtn && els.apiConfigDrawer) {
  els.apiConfigBtn.addEventListener("click", () => {
    els.apiConfigDrawer.classList.toggle("hidden");
    if (!els.apiConfigDrawer.classList.contains("hidden")) {
      els.apiBaseInput?.focus();
    }
  });
}

if (els.apiSaveBtn) {
  els.apiSaveBtn.addEventListener("click", async () => {
    const normalized = normalizeApiBase(els.apiBaseInput?.value);
    if (!normalized) {
      if (els.apiConfigStatus) {
        els.apiConfigStatus.textContent = "Enter a valid URL starting with http:// or https:// (e.g. https://synapse-repo-health-api.onrender.com).";
      }
      return;
    }
    state.apiBase = normalized;
    try {
      localStorage.setItem("synapse_api_base", normalized);
    } catch {
      // Ignore storage issues
    }
    const ok = await probeBackendConnection();
    if (ok) {
      await loadSamples();
      await loadAssistantCapabilities();
      await refreshAssistantHistory();
      els.apiConfigDrawer?.classList.add("hidden");
    }
  });
}

if (els.apiResetBtn) {
  els.apiResetBtn.addEventListener("click", async () => {
    state.apiBase = normalizeApiBase(window.SYNAPSE_API_BASE || "");
    try {
      localStorage.removeItem("synapse_api_base");
    } catch {
      // Ignore storage issues
    }
    const ok = await probeBackendConnection();
    if (ok) {
      await loadSamples();
      await loadAssistantCapabilities();
      await refreshAssistantHistory();
    }
  });
}

(async function init() {
  state.apiBase = resolveInitialApiBase();
  let savedTheme = "rose";
  try {
    savedTheme = localStorage.getItem("repohealth_theme") || "rose";
  } catch {
    savedTheme = "rose";
  }
  applyTheme(savedTheme);
  renderAccountStatus();
  await probeBackendConnection();
  await loadSamples();
  await loadAssistantCapabilities();
  await refreshAssistantHistory();
  const params = new URLSearchParams(window.location.search);
  const initialTab = params.get("tab");
  if (initialTab) {
    await openTab(initialTab);
  } else {
    showViewTab("scanner");
  }
})();
