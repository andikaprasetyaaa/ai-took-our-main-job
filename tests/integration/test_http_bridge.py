from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from doomscroller.adapters.bridge.http_bridge import create_bridge_server
from doomscroller.adapters.classifiers.metadata import MetadataKeywordClassifier
from doomscroller.adapters.storage.local_store import JsonlEventStore
from doomscroller.domain.models import InterestProfile


def test_bridge_rejects_non_loopback_host(tmp_path: Path) -> None:
    profile = InterestProfile(name="p", hashtags=("#kbeauty",))
    with pytest.raises(ValueError):
        create_bridge_server("0.0.0.0", 0, MetadataKeywordClassifier(), JsonlEventStore(tmp_path), profile)


def test_bridge_auth_evaluate_save_and_dashboard(tmp_path: Path) -> None:
    profile = InterestProfile(
        name="style",
        hashtags=("#kbeauty", "#ootd"),
        keywords=("skincare",),
        like_threshold=0.55,
        save_threshold=0.80,
    )
    server = create_bridge_server(
        "127.0.0.1",
        0,
        MetadataKeywordClassifier(),
        JsonlEventStore(tmp_path),
        profile,
        token="test-token-123",
        dry_run=True,
    )
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"

        # Health endpoint works without auth.
        with urllib.request.urlopen(f"{base}/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["ok"] is True

        # Protected endpoint rejects missing token.
        req_no_auth = urllib.request.Request(
            f"{base}/api/evaluate",
            data=json.dumps({"caption": "hello"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req_no_auth)
        assert exc.value.code == 401

        # Evaluate matched video with valid token.
        req = urllib.request.Request(
            f"{base}/api/evaluate",
            data=json.dumps({
                "creator": "@demo",
                "caption": "<script>alert(1)</script> skincare #kbeauty #ootd",
                "url": "https://www.tiktok.com/@demo/video/42",
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-Bridge-Token": "test-token-123",
                "Origin": "chrome-extension://abcdef",
            },
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            assert resp.headers.get("Access-Control-Allow-Origin") == "chrome-extension://abcdef"
            body = json.loads(resp.read().decode("utf-8"))
            assert body["action"] == "LIKE_AND_SAVE"
            assert body["saved_to_disk"] is True

        # Dashboard escapes untrusted script tags.
        with urllib.request.urlopen(f"{base}/") as resp:
            html_body = resp.read().decode("utf-8")
            assert "<script>alert(1)</script>" not in html_body
            assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_body
    finally:
        server.shutdown()
        server.server_close()
