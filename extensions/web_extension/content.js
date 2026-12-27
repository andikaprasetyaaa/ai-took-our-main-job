/* Content script for TikTok Web: DOM-safe overlay, topic evaluation, guarded actions, CAPTCHA pause. */
"use strict";

(() => {
  if (window.__doomScrollerLoaded) return;
  window.__doomScrollerLoaded = true;

  const CHALLENGE_PHRASES = [
    "verify you are human",
    "verify to continue",
    "slide to complete",
    "drag the puzzle",
    "complete the puzzle",
    "captcha",
    "security check",
    "unusual activity",
    "log in to continue",
    "login to continue",
    "verifikasi bahwa anda manusia",
    "verifikasi untuk melanjutkan",
    "geser untuk menyelesaikan",
    "selesaikan teka-teki",
    "masuk untuk melanjutkan"
  ];

  let running = false;
  let loopTimer = null;
  let currentSettings = null;
  let activeSearchQuery = "";
  let stats = { seen: 0, matched: 0, liked: 0, saved: 0, skipped: 0, paused: 0 };
  let lastUrlSeen = "";

  const overlay = document.createElement("div");
  overlay.id = "ds-overlay";

  const header = document.createElement("div");
  header.className = "ds-header";
  const titleEl = document.createElement("span");
  titleEl.textContent = "Doom Scroller";
  const pillEl = document.createElement("span");
  pillEl.className = "ds-pill";
  pillEl.textContent = "DRY-RUN";
  header.appendChild(titleEl);
  header.appendChild(pillEl);

  const statusEl = document.createElement("div");
  statusEl.className = "ds-status";
  statusEl.textContent = "Idle. Open For You feed and press Start.";

  const metricsEl = document.createElement("div");
  metricsEl.className = "ds-metrics";

  const actionsEl = document.createElement("div");
  actionsEl.className = "ds-actions";
  const startBtn = document.createElement("button");
  startBtn.className = "primary";
  startBtn.textContent = "Start";
  const saveNowBtn = document.createElement("button");
  saveNowBtn.textContent = "Save";
  const stopBtn = document.createElement("button");
  stopBtn.className = "danger";
  stopBtn.textContent = "Stop";
  actionsEl.appendChild(startBtn);
  actionsEl.appendChild(saveNowBtn);
  actionsEl.appendChild(stopBtn);

  overlay.appendChild(header);
  overlay.appendChild(statusEl);
  overlay.appendChild(metricsEl);
  overlay.appendChild(actionsEl);
  document.documentElement.appendChild(overlay);

  function renderMetrics() {
    metricsEl.textContent = `Seen ${stats.seen} | Match ${stats.matched} | Save ${stats.saved} | Skip ${stats.skipped}`;
  }

  function setStatus(text, pillText = null, pillClass = "") {
    statusEl.textContent = text;
    if (pillText !== null) {
      pillEl.textContent = pillText;
      pillEl.className = pillClass ? `ds-pill ${pillClass}` : "ds-pill";
    }
  }

  function randomBetween(minSec, maxSec) {
    const lo = Math.max(0.2, Math.min(minSec, maxSec));
    const hi = Math.max(lo, Math.max(minSec, maxSec));
    return (lo + Math.random() * (hi - lo)) * 1000;
  }

  function detectChallenge(text) {
    const low = (text || "").toLowerCase().replace(/\s+/g, " ");
    for (const phrase of CHALLENGE_PHRASES) {
      if (low.includes(phrase)) return phrase;
    }
    return null;
  }

  function getActiveContainer() {
    const candidates = Array.from(
      document.querySelectorAll('article, [data-e2e="recommend-list-item-container"]')
    );
    const vh = window.innerHeight || 800;
    let best = null;
    let bestOverlap = 0;
    for (const el of candidates) {
      const rect = el.getBoundingClientRect();
      const overlap = Math.max(0, Math.min(rect.bottom, vh) - Math.max(rect.top, 0));
      if (overlap > bestOverlap) {
        bestOverlap = overlap;
        best = el;
      }
    }
    return best || document.body;
  }

  function extractHashtags(text) {
    const matches = (text || "").match(/#([A-Za-z0-9_]+)/g) || [];
    return Array.from(new Set(matches.map((t) => t.toLowerCase())));
  }

  function extractActiveVideoData() {
    const container = getActiveContainer();
    const captionEl = container.querySelector('[data-e2e="video-desc"], [data-e2e="browse-video-desc"]');
    const creatorEl = container.querySelector('[data-e2e="video-author-uniqueid"], [data-e2e="browse-username"]');
    const linkEl = container.querySelector('a[href*="/video/"]');

    const caption = captionEl ? (captionEl.textContent || "").trim() : "";
    const rawText = (container.innerText || "").slice(0, 2000);
    const creatorRaw = creatorEl ? (creatorEl.textContent || "").trim() : "";
    const creator = creatorRaw ? (creatorRaw.startsWith("@") ? creatorRaw : `@${creatorRaw}`) : "";
    const url = linkEl && linkEl.href ? linkEl.href : window.location.href;
    const hashtags = extractHashtags(`${caption} ${rawText}`);

    return {
      source: "web_extension",
      container,
      creator,
      caption: caption || rawText.slice(0, 200),
      hashtags,
      url,
      raw_text: rawText
    };
  }

  function evaluateStandalone(video, settings) {
    const text = `${video.caption} ${video.raw_text}`.toLowerCase();
    const tags = new Set(video.hashtags.map((t) => t.toLowerCase()));
    const blocked = (settings.blockedKeywords || []).find((kw) => kw && text.includes(kw.toLowerCase()));
    if (blocked) {
      return { action: "SKIP", score: 0, label: "blocked", reason: `blocked_keyword:${blocked}`, challenge_detected: false };
    }

    const matchedTags = (settings.hashtags || [])
      .map((t) => (t.startsWith("#") ? t.toLowerCase() : `#${t.toLowerCase()}`))
      .filter((t) => tags.has(t));
    const matchedKeywords = (settings.keywords || [])
      .map((k) => k.trim().toLowerCase())
      .filter((k) => k && text.includes(k));

    let score = 0;
    if (activeSearchQuery) score += Math.max(0, Math.min(1, settings.searchBoost ?? 0.55));
    if (matchedTags.length > 0) score += Math.min(0.85, 0.55 + 0.15 * (matchedTags.length - 1));
    if (matchedKeywords.length > 0) score += Math.min(0.75, 0.35 + 0.18 * (matchedKeywords.length - 1));
    score = Math.min(1, Number(score.toFixed(4)));

    const likeOk = settings.enableLike && score >= (settings.likeThreshold ?? 0.55);
    const saveOk = settings.enableSave && score >= (settings.saveThreshold ?? 0.80);
    let action = "SKIP";
    if (likeOk && saveOk) action = "LIKE_AND_SAVE";
    else if (saveOk) action = "SAVE";
    else if (likeOk) action = "LIKE";

    const reasons = [];
    if (activeSearchQuery) reasons.push(`search_seed:${activeSearchQuery}`);
    if (matchedTags.length) reasons.push(`tags:${matchedTags.slice(0, 4).join(",")}`);
    if (matchedKeywords.length) reasons.push(`kw:${matchedKeywords.slice(0, 4).join(",")}`);

    return {
      action,
      score,
      label: action === "SKIP" ? "other" : "match",
      reason: reasons.join(";") || "no_metadata_match",
      challenge_detected: false
    };
  }

  function clickActionButton(container, selectors) {
    for (const sel of selectors) {
      const el = container.querySelector(sel);
      if (el) {
        const clickable = el.closest("button") || el;
        if (typeof clickable.click === "function") {
          clickable.click();
          return true;
        }
      }
    }
    return false;
  }

  function saveVideoLocally(video, evalResult) {
    return new Promise((resolve) => {
      chrome.storage.local.get(["savedVideos"], (data) => {
        const list = Array.isArray(data.savedVideos) ? data.savedVideos : [];
        const key = `${video.url}|${video.creator}|${video.caption.slice(0, 80)}`;
        if (list.some((item) => item.key === key)) {
          resolve(false);
          return;
        }
        list.unshift({
          key,
          saved_at: new Date().toISOString(),
          creator: video.creator,
          caption: video.caption.slice(0, 300),
          hashtags: video.hashtags,
          url: video.url,
          score: evalResult.score,
          action: evalResult.action,
          reason: evalResult.reason
        });
        chrome.storage.local.set({ savedVideos: list.slice(0, 500) }, () => resolve(true));
      });
    });
  }

  function persistStats() {
    chrome.storage.local.set({ stats });
    renderMetrics();
  }

  function stopLoop(reasonText, isWarning = false) {
    running = false;
    if (loopTimer) {
      clearTimeout(loopTimer);
      loopTimer = null;
    }
    const modeLabel = currentSettings && !currentSettings.dryRun ? "LIVE" : "DRY-RUN";
    setStatus(reasonText, isWarning ? "PAUSED" : modeLabel, isWarning ? "warn" : (modeLabel === "LIVE" ? "live" : ""));
  }

  function advanceToNextVideo() {
    const evt = new KeyboardEvent("keydown", {
      key: "ArrowDown",
      code: "ArrowDown",
      keyCode: 40,
      which: 40,
      bubbles: true
    });
    document.dispatchEvent(evt);
  }

  async function evaluateVideo(video, settings) {
    if (settings.mode === "bridge" && settings.bridgeToken) {
      const reply = await chrome.runtime.sendMessage({
        type: "BRIDGE_EVALUATE",
        bridgeUrl: settings.bridgeUrl,
        token: settings.bridgeToken,
        payload: {
          source: "web_extension",
          creator: video.creator,
          caption: video.caption,
          hashtags: video.hashtags,
          url: video.url,
          raw_text: video.raw_text,
          search_query: activeSearchQuery
        }
      });
      if (reply && reply.ok && reply.data) {
        return reply.data;
      }
      setStatus(`Bridge error (${reply ? reply.error : "offline"}); falling back to standalone.`, "WARN", "warn");
    }
    return evaluateStandalone(video, settings);
  }

  async function step() {
    if (!running || !currentSettings) return;
    if (stats.seen >= (currentSettings.maxVideos || 30)) {
      stopLoop("Session limit reached (max videos).");
      return;
    }

    const pageChallenge = detectChallenge(document.body ? document.body.innerText : "");
    if (pageChallenge) {
      stats.paused += 1;
      persistStats();
      stopLoop(`Challenge detected ("${pageChallenge}"). Solve manually before resuming.`, true);
      return;
    }

    const video = extractActiveVideoData();
    if (video.url && video.url === lastUrlSeen && stats.seen > 0) {
      loopTimer = setTimeout(step, 1500);
      return;
    }
    lastUrlSeen = video.url;

    const evalRes = await evaluateVideo(video, currentSettings);
    if (!running) return;

    if (evalRes.challenge_detected || evalRes.action === "PAUSE_MANUAL") {
      stats.paused += 1;
      persistStats();
      stopLoop(`Manual pause: ${evalRes.reason}`, true);
      return;
    }

    stats.seen += 1;
    const isMatch = evalRes.action === "LIKE" || evalRes.action === "SAVE" || evalRes.action === "LIKE_AND_SAVE";

    if (isMatch) {
      stats.matched += 1;
      if (video.container && video.container !== document.body) {
        video.container.classList.add("ds-match-highlight");
        setTimeout(() => video.container.classList.remove("ds-match-highlight"), 2500);
      }
      const savedNew = await saveVideoLocally(video, evalRes);
      if (savedNew) stats.saved += 1;

      if (!currentSettings.dryRun) {
        if ((evalRes.action === "LIKE" || evalRes.action === "LIKE_AND_SAVE") && stats.liked < (currentSettings.maxLikes || 10)) {
          if (clickActionButton(video.container, ['[data-e2e="like-icon"]', 'button[aria-label*="like" i]', 'button[aria-label*="suka" i]'])) {
            stats.liked += 1;
          }
        }
        if ((evalRes.action === "SAVE" || evalRes.action === "LIKE_AND_SAVE") && stats.saved <= (currentSettings.maxSaves || 8)) {
          clickActionButton(video.container, ['button[aria-label*="favorite" i]', 'button[aria-label*="bookmark" i]', 'button[aria-label*="favorit" i]', 'button[aria-label*="simpan" i]', '[data-e2e="undefined-icon"]']);
        }
      }
      setStatus(`${evalRes.action} (${evalRes.score}): ${evalRes.reason}`);
    } else {
      stats.skipped += 1;
      setStatus(`SKIP (${evalRes.score}): ${evalRes.reason}`);
    }

    persistStats();

    if (!running) return;
    if (currentSettings.autoScroll) {
      const waitMs = isMatch
        ? randomBetween(currentSettings.dwellMinSec ?? 3.5, currentSettings.dwellMaxSec ?? 7.0)
        : randomBetween(currentSettings.skipDelayMinSec ?? 1.2, currentSettings.skipDelayMaxSec ?? 2.5);
      loopTimer = setTimeout(() => {
        if (!running) return;
        advanceToNextVideo();
        loopTimer = setTimeout(step, 900);
      }, waitMs);
    } else {
      loopTimer = setTimeout(step, 2000);
    }
  }

  function isVideoPlayerOpen() {
    if (/\/video\/\d+/.test(window.location.pathname)) return true;
    const modal = document.querySelector(
      '[data-e2e="browse-video"], [data-e2e="browse-video-desc"], [data-e2e="browse-like-icon"], [class*="DivBrowserModeContainer"]'
    );
    if (modal) {
      const r = modal.getBoundingClientRect();
      if (r.width > 120 && r.height > 120) return true;
    }
    return false;
  }

  function isElementVisibleCard(el) {
    if (!el || typeof el.getBoundingClientRect !== "function") return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0) {
      return false;
    }
    const r = el.getBoundingClientRect();
    return r.width >= 60 && r.height >= 40;
  }

  function findFirstVisibleSearchCard() {
    const linkSelectors = [
      '[data-e2e="search_video-item"] a[href*="/video/"]',
      '[data-e2e="search_top-item"] a[href*="/video/"]',
      '[data-e2e="search_video-item-list"] a[href*="/video/"]',
      '[data-e2e="search-card-container"] a[href*="/video/"]',
      'main a[href*="/video/"]',
      'a[href*="/video/"]'
    ];
    for (const sel of linkSelectors) {
      const nodes = Array.from(document.querySelectorAll(sel));
      for (const node of nodes) {
        const href = node.getAttribute("href") || "";
        if (!href.includes("/video/")) continue;
        if (isElementVisibleCard(node)) {
          return { el: node, href: node.href };
        }
        const parentCard = node.closest('[data-e2e="search_video-item"], [data-e2e="search_top-item"], [class*="DivItemContainer"]');
        if (parentCard && isElementVisibleCard(parentCard)) {
          return { el: node, href: node.href, clickTarget: parentCard };
        }
      }
    }

    const cardSelectors = [
      '[data-e2e="search_video-item"]',
      '[data-e2e="search_top-item"]',
      '[data-e2e="search-card-desc"]',
      '[class*="DivItemContainerForSearch"]'
    ];
    for (const sel of cardSelectors) {
      const cards = Array.from(document.querySelectorAll(sel));
      for (const card of cards) {
        if (!isElementVisibleCard(card)) continue;
        const innerLink = card.querySelector('a[href*="/video/"]');
        return {
          el: innerLink || card,
          href: innerLink ? innerLink.href : "",
          clickTarget: card.querySelector('img, video') || innerLink || card
        };
      }
    }
    return null;
  }

  function simulateHumanClick(target) {
    if (!target) return;
    if (typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ behavior: "instant", block: "center" });
    }
    const r = target.getBoundingClientRect();
    const cx = Math.round(r.left + r.width / 2);
    const cy = Math.round(r.top + r.height / 2);
    const mouseOpts = { bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy, button: 0 };
    for (const evtName of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
      const Ctor = evtName.startsWith("pointer") && typeof PointerEvent === "function" ? PointerEvent : MouseEvent;
      target.dispatchEvent(new Ctor(evtName, mouseOpts));
    }
    if (typeof target.click === "function") {
      target.click();
    }
  }

  function isSafeTikTokVideoUrl(rawUrl) {
    if (!rawUrl) return false;
    try {
      const parsed = new URL(rawUrl, window.location.origin);
      return parsed.protocol === "https:" && /(^|\.)tiktok\.com$/i.test(parsed.hostname) && parsed.pathname.includes("/video/");
    } catch {
      return false;
    }
  }

  function openFirstSearchResultAndStart(query) {
    activeSearchQuery = query;
    if (isVideoPlayerOpen()) {
      startLoop(query, true);
      return;
    }
    const challenge = detectChallenge(document.body ? document.body.innerText : "");
    if (challenge) {
      stopLoop(`Challenge detected ("${challenge}"). Solve manually before resuming.`, true);
      return;
    }

    let attempts = 0;
    const tryClick = () => {
      attempts += 1;
      if (isVideoPlayerOpen()) {
        startLoop(query, true);
        return;
      }
      const ch = detectChallenge(document.body ? document.body.innerText : "");
      if (ch) {
        stopLoop(`Challenge detected ("${ch}"). Solve manually before resuming.`, true);
        return;
      }
      const found = findFirstVisibleSearchCard();
      if (found) {
        const target = found.clickTarget || found.el;
        setStatus(`Clicking first video for "${query}"...`);
        chrome.storage.local.set(
          { autoStartOnVideo: { query, expiresAt: Date.now() + 25000 } },
          () => {
            simulateHumanClick(target);
            setTimeout(() => {
              if (isVideoPlayerOpen()) {
                chrome.storage.local.remove("autoStartOnVideo");
                startLoop(query, true);
              } else if (isSafeTikTokVideoUrl(found.href)) {
                setStatus(`Opening video URL directly for "${query}"...`);
                window.location.href = found.href;
              } else {
                setStatus(`Clicked card for "${query}", waiting for player...`, "WARN", "warn");
              }
            }, 1800);
          }
        );
        return;
      }
      if (attempts === 4) {
        window.scrollBy(0, 320);
      }
      if (attempts < 20) {
        setStatus(`Waiting for video cards for "${query}" (${attempts}/20)...`);
        setTimeout(tryClick, 700);
      } else {
        setStatus(`No clickable video cards found for "${query}". Click a video manually and press Start.`, "WARN", "warn");
      }
    };
    tryClick();
  }

  function startLoop(searchQueryOverride = null, skipSearchOpen = false) {
    if (!skipSearchOpen && window.location.pathname.startsWith("/search") && !isVideoPlayerOpen()) {
      const q = searchQueryOverride !== null
        ? searchQueryOverride
        : (new URLSearchParams(window.location.search).get("q") || activeSearchQuery || "");
      openFirstSearchResultAndStart(q);
      return;
    }
    chrome.storage.local.get(["settings", "stats"], (data) => {
      currentSettings = data.settings || {};
      if (data.stats) stats = data.stats;
      if (searchQueryOverride !== null) {
        activeSearchQuery = searchQueryOverride;
      } else if (window.location.pathname.startsWith("/search")) {
        const q = new URLSearchParams(window.location.search).get("q") || "";
        activeSearchQuery = q;
      } else {
        activeSearchQuery = activeSearchQuery || "";
      }
      running = true;
      lastUrlSeen = "";
      const modeLabel = currentSettings.dryRun ? "DRY-RUN" : "LIVE";
      const seedLabel = activeSearchQuery ? ` [search: ${activeSearchQuery}]` : "";
      setStatus(`Running (${currentSettings.mode || "standalone"})${seedLabel}...`, modeLabel, currentSettings.dryRun ? "" : "live");
      renderMetrics();
      step();
    });
  }

  startBtn.addEventListener("click", () => {
    if (!running) startLoop();
  });

  stopBtn.addEventListener("click", () => stopLoop("Stopped by user."));

  saveNowBtn.addEventListener("click", async () => {
    const video = extractActiveVideoData();
    const res = { action: "MANUAL_SAVE", score: 1, reason: "manual_save_button" };
    await saveVideoLocally(video, res);
    stats.saved += 1;
    persistStats();
    chrome.storage.local.get(["settings"], (data) => {
      const s = data.settings || {};
      if (s.mode === "bridge" && s.bridgeToken) {
        chrome.runtime.sendMessage({
          type: "BRIDGE_SAVE",
          bridgeUrl: s.bridgeUrl,
          token: s.bridgeToken,
          payload: { creator: video.creator, caption: video.caption, url: video.url, source: "web_extension_manual" }
        });
      }
    });
    setStatus(`Saved ${video.creator || "current video"} locally.`);
  });

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (!msg || typeof msg !== "object") return false;
    if (msg.type === "DS_START") {
      if (!running) startLoop();
      sendResponse({ running: true, stats });
    } else if (msg.type === "DS_STOP") {
      stopLoop("Stopped from popup.");
      sendResponse({ running: false, stats });
    } else if (msg.type === "DS_GET_STATE") {
      sendResponse({ running, stats });
    }
    return false;
  });

  chrome.storage.local.get(["pendingSearchStart", "autoStartOnVideo"], (data) => {
    const q = data.pendingSearchStart;
    if (q && window.location.pathname.startsWith("/search")) {
      chrome.storage.local.remove("pendingSearchStart");
      setStatus(`Opening first search result for "${q}"...`);
      setTimeout(() => openFirstSearchResultAndStart(q), 1200);
      return;
    }
    const auto = data.autoStartOnVideo;
    if (auto && auto.expiresAt && Date.now() < auto.expiresAt && isVideoPlayerOpen()) {
      chrome.storage.local.remove("autoStartOnVideo");
      setStatus(`Video opened for "${auto.query || ""}". Starting...`);
      setTimeout(() => startLoop(auto.query || "", true), 900);
    }
  });

  renderMetrics();
})();
