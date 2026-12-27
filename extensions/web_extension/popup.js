/* Popup controls and JSON/CSV export for saved TikTok metadata. */
"use strict";

const modeBadge = document.getElementById("modeBadge");
const statsBox = document.getElementById("statsBox");
const searchInput = document.getElementById("searchInput");
const dryRunToggle = document.getElementById("dryRunToggle");
const autoScrollToggle = document.getElementById("autoScrollToggle");
const feedback = document.getElementById("feedback");

function csvCell(val) {
  let s = String(val ?? "");
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return `"${s.replace(/"/g, '""')}"`;
}

function downloadBlob(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function refreshUI() {
  chrome.storage.local.get(["settings", "stats", "savedVideos"], (data) => {
    const s = data.settings || { dryRun: true, autoScroll: true };
    const st = data.stats || { seen: 0, matched: 0, saved: 0, skipped: 0 };
    const savedCount = Array.isArray(data.savedVideos) ? data.savedVideos.length : st.saved;
    dryRunToggle.checked = s.dryRun !== false;
    autoScrollToggle.checked = s.autoScroll !== false;
    if (!searchInput.value && s.searchQuery) searchInput.value = s.searchQuery;
    modeBadge.textContent = dryRunToggle.checked ? "DRY-RUN" : "LIVE";
    modeBadge.className = dryRunToggle.checked ? "badge" : "badge live";
    statsBox.textContent = `Seen: ${st.seen} | Match: ${st.matched} | Saved: ${savedCount} | Skip: ${st.skipped}`;
  });
}

function sendToActiveTab(type) {
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) {
      feedback.textContent = "Open a tiktok.com tab first.";
      return;
    }
    chrome.tabs.sendMessage(tab.id, { type }, (res) => {
      if (chrome.runtime.lastError) {
        feedback.textContent = "Reload tiktok.com tab to activate overlay.";
        return;
      }
      feedback.textContent = res && res.running ? "Running on active tab." : "Stopped.";
      refreshUI();
    });
  });
}

document.getElementById("searchStartBtn").addEventListener("click", () => {
  const query = searchInput.value.trim();
  if (!query) {
    feedback.textContent = "Enter a search query first.";
    return;
  }
  const targetUrl = `https://www.tiktok.com/search/video?q=${encodeURIComponent(query)}`;
  chrome.storage.local.get(["settings"], (data) => {
    const settings = { ...(data.settings || {}), searchQuery: query };
    chrome.storage.local.set({ settings, pendingSearchStart: query }, () => {
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        const tab = tabs && tabs[0];
        if (tab && tab.id) {
          chrome.tabs.update(tab.id, { url: targetUrl });
        } else {
          chrome.tabs.create({ url: targetUrl });
        }
        feedback.textContent = `Searching "${query}"...`;
      });
    });
  });
});

document.getElementById("startBtn").addEventListener("click", () => sendToActiveTab("DS_START"));
document.getElementById("stopBtn").addEventListener("click", () => sendToActiveTab("DS_STOP"));

dryRunToggle.addEventListener("change", () => {
  chrome.storage.local.get(["settings"], (data) => {
    const settings = { ...(data.settings || {}), dryRun: dryRunToggle.checked };
    chrome.storage.local.set({ settings }, refreshUI);
  });
});

autoScrollToggle.addEventListener("change", () => {
  chrome.storage.local.get(["settings"], (data) => {
    const settings = { ...(data.settings || {}), autoScroll: autoScrollToggle.checked };
    chrome.storage.local.set({ settings }, refreshUI);
  });
});

document.getElementById("exportJsonBtn").addEventListener("click", () => {
  chrome.storage.local.get(["savedVideos"], (data) => {
    const items = Array.isArray(data.savedVideos) ? data.savedVideos : [];
    downloadBlob("saved_videos.json", JSON.stringify(items, null, 2), "application/json");
    feedback.textContent = `Exported ${items.length} videos as JSON.`;
  });
});

document.getElementById("exportCsvBtn").addEventListener("click", () => {
  chrome.storage.local.get(["savedVideos"], (data) => {
    const items = Array.isArray(data.savedVideos) ? data.savedVideos : [];
    const header = ["saved_at", "creator", "caption", "hashtags", "url", "score", "action", "reason"].join(",");
    const rows = items.map((v) =>
      [v.saved_at, v.creator, v.caption, (v.hashtags || []).join(" "), v.url, v.score, v.action, v.reason]
        .map(csvCell)
        .join(",")
    );
    downloadBlob("saved_videos.csv", [header, ...rows].join("\n"), "text/csv");
    feedback.textContent = `Exported ${items.length} videos as CSV.`;
  });
});

document.getElementById("resetStatsBtn").addEventListener("click", () => {
  chrome.storage.local.set({ stats: { seen: 0, matched: 0, liked: 0, saved: 0, skipped: 0, paused: 0 } }, () => {
    feedback.textContent = "Stats reset.";
    refreshUI();
  });
});

document.getElementById("openOptionsBtn").addEventListener("click", () => {
  chrome.runtime.openOptionsPage();
});

refreshUI();
