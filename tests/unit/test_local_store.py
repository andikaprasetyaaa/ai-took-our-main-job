from __future__ import annotations

import csv
import json
from pathlib import Path

from doomscroller.adapters.storage.local_store import JsonlEventStore, sanitize_csv_cell
from doomscroller.domain.models import VideoEvent


def _make_event(fp: str, caption: str = "hello #kbeauty", action: str = "LIKE_AND_SAVE") -> VideoEvent:
    return VideoEvent(
        session_id="s1",
        fingerprint=fp,
        timestamp="2026-12-27T00:00:00+00:00",
        source="simulation",
        profile_name="style",
        creator="@demo",
        caption=caption,
        hashtags=["#kbeauty"],
        url="https://www.tiktok.com/@demo/video/1",
        classifier_name="metadata_keyword",
        score=0.92,
        label="match",
        planned_action=action,
        executed_action="DRY_RUN_MATCH",
        dry_run=True,
        dwell_seconds=4.0,
        matched_hashtags=["#kbeauty"],
        matched_keywords=[],
        matched_topics=[],
        reason="tags:#kbeauty",
    )


def test_sanitize_csv_cell_prefixes_formulas() -> None:
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'=CMD")
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("normal text") == "normal text"


def test_store_deduplicates_saved_videos_and_writes_csv(tmp_path: Path) -> None:
    store = JsonlEventStore(tmp_path)
    assert store.record_event(_make_event("fp1", caption="=SUM(1,2)")) is True
    assert store.record_event(_make_event("fp1", caption="duplicate")) is False
    assert store.record_event(_make_event("fp2", action="SKIP")) is False

    saved = store.list_saved()
    assert len(saved) == 1
    assert saved[0]["fingerprint"] == "fp1"

    with store.events_csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 3
    assert rows[0]["caption"].startswith("'=")

    stats = store.get_stats()
    assert stats["total_events"] == 3
    assert stats["total_saved"] == 1
    assert stats["skips"] == 1
