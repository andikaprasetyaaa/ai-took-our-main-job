/* Background service worker: proxies strictly loopback bridge calls and stores defaults. */
"use strict";

const DEFAULT_SETTINGS = {
  mode: "standalone", // "standalone" | "bridge"
  dryRun: true,
  enableLike: true,
  enableSave: true,
  autoScroll: true,
  bridgeUrl: "http://127.0.0.1:8765",
  bridgeToken: "",
  hashtags: ["#kbeauty", "#jfashion", "#koreanstyle", "#tokyo", "#seoul", "#ootd", "#skincare", "#travelasia"],
  keywords: ["outfit", "skincare", "makeup tutorial", "lookbook", "cafe hopping", "grwm", "dance cover"],
  blockedKeywords: ["giveaway scam", "slot gacor", "judi online", "crypto pump"],
  likeThreshold: 0.55,
  saveThreshold: 0.80,
  searchQuery: "",
  searchBoost: 0.55,
  maxVideos: 30,
  maxLikes: 10,
  maxSaves: 8,
  dwellMinSec: 3.5,
  dwellMaxSec: 7.0,
  skipDelayMinSec: 1.2,
  skipDelayMaxSec: 2.5
};

chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.get(["settings", "savedVideos", "stats"], (data) => {
    const patch = {};
    if (!data.settings) patch.settings = DEFAULT_SETTINGS;
    if (!Array.isArray(data.savedVideos)) patch.savedVideos = [];
    if (!data.stats) patch.stats = { seen: 0, matched: 0, liked: 0, saved: 0, skipped: 0, paused: 0 };
    if (Object.keys(patch).length > 0) {
      chrome.storage.local.set(patch);
    }
  });
});

function isLoopbackUrl(rawUrl) {
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "http:" && (parsed.hostname === "127.0.0.1" || parsed.hostname === "localhost");
  } catch {
    return false;
  }
}

async function callBridge(bridgeUrl, path, token, method = "GET", body = null) {
  if (!isLoopbackUrl(bridgeUrl)) {
    return { ok: false, error: "Bridge URL must stay on http://127.0.0.1 or http://localhost" };
  }
  const base = bridgeUrl.replace(/\/+$/, "");
  const headers = { "Content-Type": "application/json" };
  if (token) headers["X-Bridge-Token"] = token;
  const init = { method, headers };
  if (body !== null && method !== "GET") {
    init.body = JSON.stringify(body);
  }
  try {
    const res = await fetch(`${base}${path}`, init);
    const json = await res.json().catch(() => ({}));
    if (!res.ok) {
      return { ok: false, status: res.status, error: json.error || `HTTP ${res.status}` };
    }
    return { ok: true, status: res.status, data: json };
  } catch (err) {
    return { ok: false, error: err && err.message ? err.message : "Bridge unreachable" };
  }
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || typeof message !== "object") return false;

  if (message.type === "BRIDGE_EVALUATE") {
    callBridge(message.bridgeUrl, "/api/evaluate", message.token, "POST", message.payload).then(sendResponse);
    return true;
  }
  if (message.type === "BRIDGE_SAVE") {
    callBridge(message.bridgeUrl, "/api/save", message.token, "POST", message.payload).then(sendResponse);
    return true;
  }
  if (message.type === "BRIDGE_HEALTH") {
    callBridge(message.bridgeUrl, "/health", "", "GET").then(sendResponse);
    return true;
  }
  if (message.type === "BRIDGE_STATS") {
    callBridge(message.bridgeUrl, "/api/stats", message.token, "GET").then(sendResponse);
    return true;
  }
  return false;
});
