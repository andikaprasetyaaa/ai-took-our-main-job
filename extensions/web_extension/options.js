/* Options page persistence and bridge health check. */
"use strict";

const statusEl = document.getElementById("status");

function splitList(raw) {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

function loadSettings() {
  chrome.storage.local.get(["settings"], (data) => {
    const s = data.settings || {};
    document.getElementById("mode").value = s.mode || "standalone";
    document.getElementById("bridgeUrl").value = s.bridgeUrl || "http://127.0.0.1:8765";
    document.getElementById("bridgeToken").value = s.bridgeToken || "";
    document.getElementById("hashtags").value = (s.hashtags || []).join(", ");
    document.getElementById("keywords").value = (s.keywords || []).join(", ");
    document.getElementById("blockedKeywords").value = (s.blockedKeywords || []).join(", ");
    document.getElementById("likeThreshold").value = s.likeThreshold ?? 0.55;
    document.getElementById("saveThreshold").value = s.saveThreshold ?? 0.80;
    document.getElementById("maxVideos").value = s.maxVideos ?? 30;
    document.getElementById("maxLikes").value = s.maxLikes ?? 10;
  });
}

document.getElementById("saveBtn").addEventListener("click", () => {
  chrome.storage.local.get(["settings"], (data) => {
    const prev = data.settings || {};
    const updated = {
      ...prev,
      mode: document.getElementById("mode").value,
      bridgeUrl: document.getElementById("bridgeUrl").value.trim() || "http://127.0.0.1:8765",
      bridgeToken: document.getElementById("bridgeToken").value.trim(),
      hashtags: splitList(document.getElementById("hashtags").value),
      keywords: splitList(document.getElementById("keywords").value),
      blockedKeywords: splitList(document.getElementById("blockedKeywords").value),
      likeThreshold: Number(document.getElementById("likeThreshold").value),
      saveThreshold: Number(document.getElementById("saveThreshold").value),
      maxVideos: Number(document.getElementById("maxVideos").value),
      maxLikes: Number(document.getElementById("maxLikes").value)
    };
    chrome.storage.local.set({ settings: updated }, () => {
      statusEl.textContent = "Settings saved locally.";
    });
  });
});

document.getElementById("testBridgeBtn").addEventListener("click", () => {
  const bridgeUrl = document.getElementById("bridgeUrl").value.trim();
  const token = document.getElementById("bridgeToken").value.trim();
  chrome.runtime.sendMessage({ type: "BRIDGE_HEALTH", bridgeUrl, token }, (res) => {
    if (!res || !res.ok || !res.data || !res.data.ok) {
      statusEl.textContent = `Bridge check failed: ${res ? res.error : "no response"}`;
      return;
    }
    if (!token) {
      statusEl.textContent = `Bridge reachable (profile: ${res.data.profile}). Paste X-Bridge-Token to authenticate.`;
      return;
    }
    chrome.runtime.sendMessage({ type: "BRIDGE_STATS", bridgeUrl, token }, (authRes) => {
      if (authRes && authRes.ok) {
        statusEl.textContent = `Bridge authenticated! Profile: ${res.data.profile} (${res.data.dry_run ? "DRY-RUN" : "LIVE"}), Events: ${authRes.data.total_events}`;
      } else {
        statusEl.textContent = `Bridge reachable, but token check failed: ${authRes ? authRes.error : "unauthorized"}`;
      }
    });
  });
});

loadSettings();
