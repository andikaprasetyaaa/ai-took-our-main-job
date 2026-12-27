"""Stdlib loopback HTTP JSON bridge and read-only HTML status dashboard."""
from __future__ import annotations

import hmac
import html
import json
import secrets
import uuid
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from doomscroller.adapters.storage.local_store import JsonlEventStore
from doomscroller.domain.models import (
    ActionType,
    InterestProfile,
    VideoEvent,
    VideoItem,
    utc_now_iso,
)
from doomscroller.domain.rules import decide_action, extract_hashtags, video_fingerprint
from doomscroller.ports.contracts import ClassifierPort

_MAX_BODY_BYTES = 262_144  # 256 KB
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_ALLOWED_ORIGIN_PREFIXES = (
    "chrome-extension://",
    "moz-extension://",
    "http://127.0.0.1",
    "http://localhost",
)


class BridgeState:
    """Shared state accessed by HTTP request handlers."""

    def __init__(
        self,
        classifier: ClassifierPort,
        storage: JsonlEventStore,
        profile: InterestProfile,
        token: Optional[str] = None,
        dry_run: bool = True,
    ) -> None:
        self.classifier = classifier
        self.storage = storage
        self.profile = profile
        self.token = token or secrets.token_urlsafe(24)
        self.dry_run = dry_run
        self.session_id = f"bridge-{uuid.uuid4().hex[:8]}"

    def verify_token(self, candidate: Optional[str]) -> bool:
        if not candidate:
            return False
        return hmac.compare_digest(candidate.encode("utf-8"), self.token.encode("utf-8"))

    def evaluate_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        caption = str(payload.get("caption", ""))[:4000]
        creator = str(payload.get("creator", ""))[:128]
        url = str(payload.get("url", ""))[:1024]
        raw_text = str(payload.get("raw_text", ""))[:8000]
        source = str(payload.get("source", "web_extension"))[:64]
        search_query = str(payload.get("search_query", "")).strip()[:80]

        raw_tags = payload.get("hashtags")
        tags_list: List[str] = []
        if isinstance(raw_tags, list):
            for t in raw_tags:
                clean = str(t).strip().lower()
                if clean:
                    tags_list.append(clean if clean.startswith("#") else f"#{clean}")
        for t in extract_hashtags(f"{caption} {raw_text}"):
            if t not in tags_list:
                tags_list.append(t)

        metadata = {"search_query": search_query} if search_query else {}
        item = VideoItem(
            source=source,
            caption=caption,
            creator=creator,
            hashtags=tuple(tags_list),
            url=url,
            raw_text=raw_text,
            metadata=metadata,
        )
        result = self.classifier.classify(item, self.profile)
        decision = decide_action(item=item, result=result, profile=self.profile)
        executed = (
            ActionType.PAUSE_MANUAL.value
            if decision.challenge_detected
            else (
                "DRY_RUN_MATCH"
                if (self.dry_run and decision.action != ActionType.SKIP)
                else decision.action.value
            )
        )
        event = VideoEvent(
            session_id=self.session_id,
            fingerprint=video_fingerprint(item),
            timestamp=utc_now_iso(),
            source=item.source,
            profile_name=self.profile.name,
            creator=item.creator,
            caption=item.caption,
            hashtags=list(item.hashtags),
            url=item.url,
            classifier_name=result.classifier_name,
            score=round(decision.score, 4),
            label=result.label,
            planned_action=decision.action.value,
            executed_action=executed,
            dry_run=self.dry_run,
            dwell_seconds=decision.dwell_seconds,
            matched_hashtags=list(result.matched_hashtags),
            matched_keywords=list(result.matched_keywords),
            matched_topics=list(result.matched_topics),
            reason=decision.reason,
            saved_to_disk=False,
        )
        saved_new = self.storage.record_event(event)
        return {
            "fingerprint": event.fingerprint,
            "action": decision.action.value,
            "score": round(decision.score, 4),
            "label": result.label,
            "dwell_seconds": decision.dwell_seconds,
            "challenge_detected": decision.challenge_detected,
            "matched_hashtags": list(result.matched_hashtags),
            "matched_keywords": list(result.matched_keywords),
            "matched_topics": list(result.matched_topics),
            "reason": decision.reason,
            "dry_run": self.dry_run,
            "saved_to_disk": saved_new,
        }

    def save_manual_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        caption = str(payload.get("caption", ""))[:4000]
        creator = str(payload.get("creator", ""))[:128]
        url = str(payload.get("url", ""))[:1024]
        source = str(payload.get("source", "web_extension_manual"))[:64]
        tags = list(extract_hashtags(caption))
        item = VideoItem(source=source, caption=caption, creator=creator, hashtags=tuple(tags), url=url)
        event = VideoEvent(
            session_id=self.session_id,
            fingerprint=video_fingerprint(item),
            timestamp=utc_now_iso(),
            source=source,
            profile_name=self.profile.name,
            creator=creator,
            caption=caption,
            hashtags=tags,
            url=url,
            classifier_name="manual",
            score=1.0,
            label="manual_save",
            planned_action=ActionType.SAVE.value,
            executed_action=ActionType.SAVE.value,
            dry_run=False,
            dwell_seconds=0.0,
            matched_hashtags=tags,
            matched_keywords=[],
            matched_topics=[],
            reason="manual_save_from_extension",
            saved_to_disk=False,
        )
        saved_new = self.storage.record_event(event)
        return {"ok": True, "fingerprint": event.fingerprint, "saved_new": saved_new}

    def render_dashboard_html(self) -> str:
        stats = self.storage.get_stats()
        rows_html = []
        for ev in stats["recent_events"][:15]:
            rows_html.append(
                "<tr>"
                f"<td>{html.escape(str(ev.get('source', '')))}</td>"
                f"<td>{html.escape(str(ev.get('creator', '')))}</td>"
                f"<td>{html.escape(str(ev.get('caption', '')))}</td>"
                f"<td>{html.escape(str(ev.get('score', '')))}</td>"
                f"<td><span class='badge'>{html.escape(str(ev.get('planned_action', '')))}</span></td>"
                f"<td>{html.escape(str(ev.get('reason', '')))}</td>"
                "</tr>"
            )
        rows = "\n".join(rows_html) or "<tr><td colspan='6' class='muted'>No events logged yet.</td></tr>"
        mode_text = "DRY-RUN" if self.dry_run else "LIVE"
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="5">
<title>Doom Scroller Local Bridge</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #0d1117; color: #e6edf3; margin: 24px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 16px 0; }}
  .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 10px; padding: 14px; }}
  .num {{ font-size: 26px; font-weight: 700; color: #58a6ff; }}
  .muted {{ color: #8b949e; font-size: 13px; }}
  table {{ width: 100%; border-collapse: collapse; background: #161b22; border-radius: 10px; overflow: hidden; }}
  th, td {{ padding: 10px; border-bottom: 1px solid #21262d; text-align: left; font-size: 13px; }}
  th {{ color: #8b949e; font-weight: 600; }}
  .badge {{ background: #1f6feb33; color: #79c0ff; padding: 2px 8px; border-radius: 999px; font-size: 12px; }}
</style>
</head>
<body>
  <h1>Doom Scroller Local Bridge</h1>
  <p class="muted">
    Profile: <strong>{html.escape(self.profile.name)}</strong> |
    Mode: <strong>{mode_text}</strong> |
    API auth: <code>X-Bridge-Token</code> (printed in terminal only)
  </p>
  <div class="grid">
    <div class="card"><div class="muted">Total Events</div><div class="num">{int(stats['total_events'])}</div></div>
    <div class="card"><div class="muted">Saved (Dedup)</div><div class="num">{int(stats['total_saved'])}</div></div>
    <div class="card"><div class="muted">Likes Planned</div><div class="num">{int(stats['likes_planned'])}</div></div>
    <div class="card"><div class="muted">Saves Planned</div><div class="num">{int(stats['saves_planned'])}</div></div>
    <div class="card"><div class="muted">Skips</div><div class="num">{int(stats['skips'])}</div></div>
    <div class="card"><div class="muted">Manual Pauses</div><div class="num">{int(stats['pauses'])}</div></div>
  </div>
  <h2>Recent Events</h2>
  <table>
    <thead><tr><th>Source</th><th>Creator</th><th>Caption</th><th>Score</th><th>Action</th><th>Reason</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</body>
</html>"""


class LocalBridgeServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, server_address: Tuple[str, int], state: BridgeState) -> None:
        self.state = state
        super().__init__(server_address, _BridgeRequestHandler)


def _allowed_origin(origin: Optional[str]) -> Optional[str]:
    if not origin:
        return None
    if any(origin.startswith(prefix) for prefix in _ALLOWED_ORIGIN_PREFIXES):
        return origin
    return None


class _BridgeRequestHandler(BaseHTTPRequestHandler):
    server: LocalBridgeServer

    def log_message(self, format: str, *args: Any) -> None:
        # Keep stdout clean; callers log summaries as needed.
        return

    def _set_cors_headers(self) -> None:
        origin = _allowed_origin(self.headers.get("Origin"))
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Token")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _send_json(self, status: int, body: Dict[str, Any]) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._set_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, status: int, body: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(raw)

    def _require_auth(self) -> bool:
        token = self.headers.get("X-Bridge-Token")
        if not self.server.state.verify_token(token):
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Invalid or missing X-Bridge-Token"})
            return False
        return True

    def _read_json_body(self) -> Optional[Dict[str, Any]]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
            return None
        if length < 0 or length > _MAX_BODY_BYTES:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Payload too large"})
            return None
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body"})
            return None
        if not isinstance(parsed, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON body must be an object"})
            return None
        return parsed

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send_html(HTTPStatus.OK, self.server.state.render_dashboard_html())
            return
        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "service": "doomscroller-bridge",
                    "profile": self.server.state.profile.name,
                    "dry_run": self.server.state.dry_run,
                },
            )
            return
        if path == "/api/stats":
            if not self._require_auth():
                return
            self._send_json(HTTPStatus.OK, self.server.state.storage.get_stats())
            return
        if path == "/api/saved":
            if not self._require_auth():
                return
            self._send_json(HTTPStatus.OK, {"items": self.server.state.storage.list_saved()})
            return
        if path == "/api/profile":
            if not self._require_auth():
                return
            p = self.server.state.profile
            self._send_json(
                HTTPStatus.OK,
                {
                    "name": p.name,
                    "description": p.description,
                    "hashtags": list(p.hashtags),
                    "keywords": list(p.keywords),
                    "blocked_keywords": list(p.blocked_keywords),
                    "like_threshold": p.like_threshold,
                    "save_threshold": p.save_threshold,
                    "dry_run": self.server.state.dry_run,
                },
            )
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in ("/api/evaluate", "/api/save"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        if not self._require_auth():
            return
        payload = self._read_json_body()
        if payload is None:
            return
        if path == "/api/evaluate":
            self._send_json(HTTPStatus.OK, self.server.state.evaluate_payload(payload))
            return
        self._send_json(HTTPStatus.OK, self.server.state.save_manual_payload(payload))


def create_bridge_server(
    host: str,
    port: int,
    classifier: ClassifierPort,
    storage: JsonlEventStore,
    profile: InterestProfile,
    token: Optional[str] = None,
    dry_run: bool = True,
) -> LocalBridgeServer:
    """Create a strictly loopback-bound HTTP bridge server."""
    if host not in _LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing to bind bridge to non-loopback host '{host}'. Use 127.0.0.1 or localhost."
        )
    state = BridgeState(
        classifier=classifier,
        storage=storage,
        profile=profile,
        token=token,
        dry_run=dry_run,
    )
    return LocalBridgeServer((host, port), state)
