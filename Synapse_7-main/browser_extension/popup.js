"use strict";

const extState = {
  serverUrl: "http://127.0.0.1:8000",
  theme: "rose",
  scanMode: "github",
  conversationId: null,
  lastReport: null,
  grabbedCode: "",
};

const el = {
  serverStatus: document.getElementById("ext-server-status"),
  themeBtn: document.getElementById("ext-theme-btn"),
  settingsBtn: document.getElementById("ext-settings-btn"),
  openWebBtn: document.getElementById("ext-open-web-btn"),
  settingsBar: document.getElementById("ext-settings-bar"),
  serverUrlInput: document.getElementById("ext-server-url"),
  saveUrlBtn: document.getElementById("ext-save-url-btn"),
  offlineBanner: document.getElementById("ext-offline-banner"),
  retryBtn: document.getElementById("ext-retry-btn"),
  tabBtns: document.querySelectorAll("[data-ext-tab]"),
  panels: {
    scan: document.getElementById("ext-tab-scan"),
    chat: document.getElementById("ext-tab-chat"),
    tools: document.getElementById("ext-tab-tools"),
  },
  modePills: document.querySelectorAll("[data-scan-mode]"),
  detectedBadge: document.getElementById("ext-detected-badge"),
  scanForm: document.getElementById("ext-scan-form"),
  scanTarget: document.getElementById("ext-scan-target"),
  scanThreshold: document.getElementById("ext-scan-threshold"),
  scanBtn: document.getElementById("ext-scan-btn"),
  sampleBtns: document.querySelectorAll("[data-sample]"),
  scanError: document.getElementById("ext-scan-error"),
  scanResults: document.getElementById("ext-scan-results"),
  kpiPassed: document.getElementById("ext-kpi-passed"),
  kpiFiles: document.getElementById("ext-kpi-files"),
  kpiCrit: document.getElementById("ext-kpi-crit"),
  kpiWarn: document.getElementById("ext-kpi-warn"),
  repoTitle: document.getElementById("ext-repo-title"),
  findingsList: document.getElementById("ext-findings-list"),
  askAiRepoBtn: document.getElementById("ext-ask-ai-repo-btn"),
  chatMode: document.getElementById("ext-chat-mode"),
  chatLang: document.getElementById("ext-chat-lang"),
  chatRepoPill: document.getElementById("ext-chat-repo-pill"),
  grabSelectionBtn: document.getElementById("ext-grab-selection-btn"),
  clearChatBtn: document.getElementById("ext-clear-chat-btn"),
  promptChips: document.querySelectorAll(".ext-prompt-chip"),
  chatStream: document.getElementById("ext-chat-stream"),
  chatError: document.getElementById("ext-chat-error"),
  chatForm: document.getElementById("ext-chat-form"),
  chatInput: document.getElementById("ext-chat-input"),
  chatSend: document.getElementById("ext-chat-send"),
  toolsGrabBtn: document.getElementById("ext-tools-grab-btn"),
  toolsCode: document.getElementById("ext-tools-code"),
  btnExplain: document.getElementById("ext-btn-explain"),
  btnDebug: document.getElementById("ext-btn-debug"),
  btnReview: document.getElementById("ext-btn-review"),
  apiFramework: document.getElementById("ext-api-framework"),
  apiPrompt: document.getElementById("ext-api-prompt"),
  btnGenApi: document.getElementById("ext-btn-gen-api"),
  toolsOutput: document.getElementById("ext-tools-output"),
};

function escapeHtml(val) {
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderSafeMarkdown(rawText) {
  const text = String(rawText || "");
  const fence = /```([a-zA-Z0-9_+#.-]*)\n([\s\S]*?)```/g;
  let last = 0;
  let out = "";
  let m;
  while ((m = fence.exec(text)) !== null) {
    const before = text.slice(last, m.index);
    if (before) out += formatInlineSafe(before);
    out += `<pre><code>${escapeHtml(m[2].replace(/\n$/, ""))}</code></pre>`;
    last = fence.lastIndex;
  }
  const tail = text.slice(last);
  if (tail) out += formatInlineSafe(tail);
  return out;
}

function formatInlineSafe(raw) {
  return escapeHtml(raw)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\n/g, "<br/>");
}

function storageGet(keys) {
  return new Promise((resolve) => {
    if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.local) {
      chrome.storage.local.get(keys, resolve);
    } else {
      const out = {};
      keys.forEach((k) => {
        out[k] = localStorage.getItem(k);
      });
      resolve(out);
    }
  });
}

function storageSet(obj) {
  if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.local) {
    chrome.storage.local.set(obj);
  } else {
    Object.entries(obj).forEach(([k, v]) => localStorage.setItem(k, String(v)));
  }
}

function applyTheme(theme) {
  extState.theme = theme === "velvet" ? "velvet" : "rose";
  document.body.dataset.theme = extState.theme;
  el.themeBtn.textContent = extState.theme === "velvet" ? "Plum" : "Rose";
  storageSet({ synapse_ext_theme: extState.theme });
}

function switchTab(name) {
  el.tabBtns.forEach((b) => b.classList.toggle("active", b.dataset.extTab === name));
  Object.entries(el.panels).forEach(([k, panel]) => {
    panel.classList.toggle("active", k === name);
  });
}

function setScanMode(mode) {
  extState.scanMode = mode === "local" ? "local" : "github";
  el.modePills.forEach((p) => p.classList.toggle("active", p.dataset.scanMode === extState.scanMode));
  el.scanTarget.placeholder =
    extState.scanMode === "github"
      ? "https://github.com/owner/repo"
      : "Local folder path (e.g. samples/good)";
}

async function checkServerHealth() {
  try {
    const resp = await fetch(`${extState.serverUrl}/api/health`);
    if (!resp.ok) throw new Error("Unhealthy");
    el.serverStatus.textContent = "Online";
    el.serverStatus.className = "status-dot online";
    el.offlineBanner.classList.add("hidden");
    return true;
  } catch {
    el.serverStatus.textContent = "Offline";
    el.serverStatus.className = "status-dot offline";
    el.offlineBanner.classList.remove("hidden");
    return false;
  }
}

async function detectActiveGitHubTab() {
  if (typeof chrome === "undefined" || !chrome.tabs || !chrome.tabs.query) return;
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const activeUrl = tabs && tabs[0] ? tabs[0].url || "" : "";
    const match = activeUrl.match(/^https?:\/\/github\.com\/([A-Za-z0-9_.-]+)\/([A-Za-z0-9_.-]+)/i);
    if (match) {
      const repoUrl = `https://github.com/${match[1]}/${match[2].replace(/\.git$/, "")}`;
      setScanMode("github");
      el.scanTarget.value = repoUrl;
      el.detectedBadge.classList.remove("hidden");
    }
  } catch {
    // Ignore tab access failure
  }
}

async function grabPageSelection() {
  if (typeof chrome === "undefined" || !chrome.tabs || !chrome.scripting) {
    return "";
  }
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    const tabId = tabs && tabs[0] ? tabs[0].id : null;
    if (!tabId) return "";
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: () => (window.getSelection ? window.getSelection().toString() : ""),
    });
    return (results && results[0] && results[0].result ? String(results[0].result) : "").trim();
  } catch {
    return "";
  }
}

function appendBubble(role, text, meta = "") {
  const div = document.createElement("div");
  div.className = `chat-bubble ${role}`;
  div.innerHTML = `
    <div class="ext-row">
      <small class="role-lbl">${role === "user" ? "YOU" : "SYNAPSE AI"}${meta ? " · " + escapeHtml(meta) : ""}</small>
      ${role === "ai" ? '<button type="button" class="btn-ghost btn-xs ext-copy-msg">Copy</button>' : ""}
    </div>
    <div>${role === "user" ? escapeHtml(text) : renderSafeMarkdown(text)}</div>
  `;
  el.chatStream.appendChild(div);
  div.querySelector(".ext-copy-msg")?.addEventListener("click", async (e) => {
    try {
      await navigator.clipboard.writeText(text);
      e.target.textContent = "Copied";
    } catch {
      // Ignore clipboard issue
    }
  });
  el.chatStream.scrollTop = el.chatStream.scrollHeight;
}

el.tabBtns.forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.extTab)));
el.modePills.forEach((pill) => pill.addEventListener("click", () => setScanMode(pill.dataset.scanMode)));

el.sampleBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    setScanMode("local");
    el.scanTarget.value = btn.dataset.sample;
    el.detectedBadge.classList.add("hidden");
  });
});

el.themeBtn.addEventListener("click", () => {
  applyTheme(extState.theme === "rose" ? "velvet" : "rose");
});

el.settingsBtn.addEventListener("click", () => {
  el.settingsBar.classList.toggle("hidden");
});

el.saveUrlBtn.addEventListener("click", async () => {
  const raw = (el.serverUrlInput.value || "").trim().replace(/\/+$/, "");
  if (!/^https?:\/\/[^/\s]+$/i.test(raw)) {
    el.scanError.textContent = "Use a valid backend URL such as http://127.0.0.1:8000 or https://your-app.onrender.com";
    el.scanError.classList.remove("hidden");
    return;
  }
  extState.serverUrl = raw;
  storageSet({ synapse_ext_server: raw });
  el.settingsBar.classList.add("hidden");
  await checkServerHealth();
});

el.retryBtn.addEventListener("click", checkServerHealth);

el.openWebBtn.addEventListener("click", () => {
  const url = extState.serverUrl;
  if (typeof chrome !== "undefined" && chrome.tabs && chrome.tabs.create) {
    chrome.tabs.create({ url });
  } else {
    window.open(url, "_blank", "noopener");
  }
});

el.scanForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  el.scanError.classList.add("hidden");
  const target = el.scanTarget.value.trim();
  const threshold = Number(el.scanThreshold.value || 1.0);
  if (!target) return;

  el.scanBtn.disabled = true;
  el.scanBtn.textContent = "Scanning...";
  try {
    const resp = await fetch(`${extState.serverUrl}/api/scan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: extState.scanMode, target, threshold_mib: threshold }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.report) {
      throw new Error(data.error || `Scan failed (HTTP ${resp.status})`);
    }
    const r = data.report;
    extState.lastReport = r;
    el.kpiPassed.textContent = `${r.summary.checks_passed}/${r.summary.total_core_checks}`;
    el.kpiFiles.textContent = String(r.summary.files_scanned);
    el.kpiCrit.textContent = String(r.summary.critical_findings);
    el.kpiWarn.textContent = String(r.summary.high_findings + r.summary.medium_findings);
    el.repoTitle.textContent = `${r.repository} — Top Findings (${r.findings.length})`;
    el.findingsList.innerHTML = r.findings.length
      ? r.findings
          .slice(0, 6)
          .map(
            (f) =>
              `<li><span class="sev-tag sev-${escapeHtml(f.severity)}">[${escapeHtml(f.severity)}]</span>${escapeHtml(f.title)}</li>`
          )
          .join("")
      : "<li>No warnings or issues found.</li>";
    el.scanResults.classList.remove("hidden");
    el.chatRepoPill.textContent = `Repo: ${r.repository}`;
  } catch (err) {
    el.scanError.textContent = err.message || "Scan request failed.";
    el.scanError.classList.remove("hidden");
  } finally {
    el.scanBtn.disabled = false;
    el.scanBtn.textContent = "Scan Repository →";
  }
});

el.askAiRepoBtn.addEventListener("click", () => {
  switchTab("chat");
  el.chatMode.value = "repo_health";
  el.chatInput.value = "Summarize the scanned repository health findings, security .env risks, and top fixes.";
  el.chatForm.requestSubmit();
});

el.grabSelectionBtn.addEventListener("click", async () => {
  const selected = await grabPageSelection();
  if (!selected) {
    el.chatError.textContent = "Highlight code on the active browser page first, then click Grab Page Selection.";
    el.chatError.classList.remove("hidden");
    return;
  }
  el.chatError.classList.add("hidden");
  extState.grabbedCode = selected.slice(0, 12000);
  el.toolsCode.value = extState.grabbedCode;
  el.chatInput.value = el.chatInput.value || "Explain this grabbed code selection.";
});

el.toolsGrabBtn.addEventListener("click", async () => {
  const selected = await grabPageSelection();
  if (selected) {
    el.toolsCode.value = selected.slice(0, 12000);
  }
});

el.promptChips.forEach((chip) => {
  chip.addEventListener("click", () => {
    el.chatMode.value = chip.dataset.mode || "general";
    el.chatInput.value = chip.dataset.prompt;
    el.chatForm.requestSubmit();
  });
});

el.clearChatBtn.addEventListener("click", async () => {
  if (extState.conversationId) {
    await fetch(`${extState.serverUrl}/api/chat/history?conversation_id=${encodeURIComponent(extState.conversationId)}`, {
      method: "DELETE",
    }).catch(() => {});
  }
  extState.conversationId = null;
  extState.grabbedCode = "";
  el.chatStream.innerHTML = '<div class="chat-bubble ai"><small class="role-lbl">SYNAPSE AI</small><p>Conversation cleared.</p></div>';
});

el.chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  el.chatError.classList.add("hidden");
  const message = el.chatInput.value.trim();
  if (!message) return;

  appendBubble("user", message);
  el.chatInput.value = "";
  el.chatSend.disabled = true;

  try {
    const resp = await fetch(`${extState.serverUrl}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        conversation_id: extState.conversationId || undefined,
        mode: el.chatMode.value,
        language: el.chatLang.value || undefined,
        code: extState.grabbedCode || undefined,
        report_dict: extState.lastReport || undefined,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || `Chat failed (${resp.status})`);
    extState.conversationId = data.conversation_id;
    extState.grabbedCode = "";
    appendBubble("ai", data.reply || "", `${data.mode_label} · ${data.language}`);
  } catch (err) {
    el.chatError.textContent = err.message || "Could not reach assistant.";
    el.chatError.classList.remove("hidden");
  } finally {
    el.chatSend.disabled = false;
  }
});

async function runToolEndpoint(path, payload) {
  el.toolsOutput.classList.remove("hidden");
  el.toolsOutput.innerHTML = "<p>Analyzing...</p>";
  try {
    const resp = await fetch(`${extState.serverUrl}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || `Request failed (${resp.status})`);
    el.toolsOutput.innerHTML = renderSafeMarkdown(data.reply || "");
  } catch (err) {
    el.toolsOutput.innerHTML = `<div class="error-banner">${escapeHtml(err.message || "Tool error")}</div>`;
  }
}

el.btnExplain.addEventListener("click", () => {
  const code = el.toolsCode.value;
  if (code.trim()) runToolEndpoint("/api/code/explain", { code });
});
el.btnDebug.addEventListener("click", () => {
  const code = el.toolsCode.value;
  if (code.trim()) runToolEndpoint("/api/code/debug", { code });
});
el.btnReview.addEventListener("click", () => {
  const code = el.toolsCode.value;
  if (code.trim()) runToolEndpoint("/api/code/review", { code });
});
el.btnGenApi.addEventListener("click", () => {
  const prompt = (el.apiPrompt.value || "Create REST CRUD endpoints with JWT authentication").trim();
  runToolEndpoint("/api/api-assistant/generate", {
    prompt,
    framework: el.apiFramework.value,
  });
});

(async function initPopup() {
  const saved = await storageGet(["synapse_ext_theme", "synapse_ext_server"]);
  if (saved.synapse_ext_server) {
    extState.serverUrl = saved.synapse_ext_server;
    el.serverUrlInput.value = saved.synapse_ext_server;
  }
  applyTheme(saved.synapse_ext_theme || "rose");
  await checkServerHealth();
  await detectActiveGitHubTab();
})();
