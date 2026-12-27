"""Local-first append-only JSONL/CSV logging with deduplicated saves."""
from __future__ import annotations

import csv
import json
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Set

from doomscroller.domain.models import ActionType, SessionMetrics, VideoEvent

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

CSV_HEADERS: List[str] = [
    "timestamp",
    "session_id",
    "fingerprint",
    "source",
    "profile_name",
    "creator",
    "caption",
    "hashtags",
    "url",
    "classifier_name",
    "score",
    "label",
    "planned_action",
    "executed_action",
    "dry_run",
    "dwell_seconds",
    "reason",
    "saved_to_disk",
]


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection on untrusted text values."""
    text = str(value) if value is not None else ""
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


class JsonlEventStore:
    """Persists events, saved videos (deduplicated), and session summaries."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.logs_dir = self.base_dir / "logs"
        self.saved_dir = self.base_dir / "saved"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.saved_dir.mkdir(parents=True, exist_ok=True)

        self.events_jsonl_path = self.logs_dir / "events.jsonl"
        self.events_csv_path = self.logs_dir / "events.csv"
        self.summary_json_path = self.logs_dir / "session_summary.json"
        self.saved_jsonl_path = self.saved_dir / "saved_videos.jsonl"

        self._lock = threading.Lock()
        self._saved_fingerprints: Set[str] = self._load_saved_fingerprints()
        self._stats: Dict[str, Any] = {
            "total_events": 0,
            "total_saved": len(self._saved_fingerprints),
            "likes_planned": 0,
            "saves_planned": 0,
            "skips": 0,
            "pauses": 0,
            "last_summary": None,
            "recent_events": [],
        }

    def _load_saved_fingerprints(self) -> Set[str]:
        fps: Set[str] = set()
        if not self.saved_jsonl_path.is_file():
            return fps
        with self.saved_jsonl_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                    fp = payload.get("fingerprint")
                    if fp:
                        fps.add(str(fp))
                except json.JSONDecodeError:
                    continue
        return fps

    def record_event(self, event: VideoEvent) -> bool:
        """Append event to JSONL/CSV and save matched videos once by fingerprint."""
        saved_new = False
        should_save = event.planned_action in (
            ActionType.LIKE.value,
            ActionType.SAVE.value,
            ActionType.LIKE_AND_SAVE.value,
        )
        with self._lock:
            if should_save and event.fingerprint not in self._saved_fingerprints:
                saved_new = True
                self._saved_fingerprints.add(event.fingerprint)

            payload = asdict(event)
            payload["saved_to_disk"] = saved_new or (event.fingerprint in self._saved_fingerprints and should_save)

            with self.events_jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, ensure_ascii=False) + "\n")

            write_header = not self.events_csv_path.is_file() or self.events_csv_path.stat().st_size == 0
            with self.events_csv_path.open("a", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                if write_header:
                    writer.writerow(CSV_HEADERS)
                writer.writerow([
                    sanitize_csv_cell(payload["timestamp"]),
                    sanitize_csv_cell(payload["session_id"]),
                    sanitize_csv_cell(payload["fingerprint"]),
                    sanitize_csv_cell(payload["source"]),
                    sanitize_csv_cell(payload["profile_name"]),
                    sanitize_csv_cell(payload["creator"]),
                    sanitize_csv_cell(payload["caption"]),
                    sanitize_csv_cell(" ".join(payload["hashtags"])),
                    sanitize_csv_cell(payload["url"]),
                    sanitize_csv_cell(payload["classifier_name"]),
                    sanitize_csv_cell(payload["score"]),
                    sanitize_csv_cell(payload["label"]),
                    sanitize_csv_cell(payload["planned_action"]),
                    sanitize_csv_cell(payload["executed_action"]),
                    sanitize_csv_cell(payload["dry_run"]),
                    sanitize_csv_cell(payload["dwell_seconds"]),
                    sanitize_csv_cell(payload["reason"]),
                    sanitize_csv_cell(payload["saved_to_disk"]),
                ])

            if saved_new:
                saved_entry = {
                    "fingerprint": event.fingerprint,
                    "saved_at": event.timestamp,
                    "source": event.source,
                    "profile_name": event.profile_name,
                    "creator": event.creator,
                    "caption": event.caption,
                    "hashtags": event.hashtags,
                    "url": event.url,
                    "score": event.score,
                    "planned_action": event.planned_action,
                    "reason": event.reason,
                }
                with self.saved_jsonl_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(saved_entry, ensure_ascii=False) + "\n")

            self._stats["total_events"] += 1
            self._stats["total_saved"] = len(self._saved_fingerprints)
            if event.planned_action in (ActionType.LIKE.value, ActionType.LIKE_AND_SAVE.value):
                self._stats["likes_planned"] += 1
            if event.planned_action in (ActionType.SAVE.value, ActionType.LIKE_AND_SAVE.value):
                self._stats["saves_planned"] += 1
            if event.planned_action == ActionType.SKIP.value:
                self._stats["skips"] += 1
            if event.planned_action == ActionType.PAUSE_MANUAL.value:
                self._stats["pauses"] += 1

            recent = self._stats["recent_events"]
            recent.insert(
                0,
                {
                    "timestamp": event.timestamp,
                    "source": event.source,
                    "creator": event.creator,
                    "caption": event.caption[:120],
                    "score": event.score,
                    "planned_action": event.planned_action,
                    "executed_action": event.executed_action,
                    "reason": event.reason,
                },
            )
            del recent[25:]

        return saved_new

    def save_summary(self, metrics: SessionMetrics) -> None:
        payload = asdict(metrics)
        with self._lock:
            self.summary_json_path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            self._stats["last_summary"] = payload

    def list_saved(self, limit: int = 100) -> List[Dict[str, Any]]:
        if not self.saved_jsonl_path.is_file():
            return []
        rows: List[Dict[str, Any]] = []
        with self._lock:
            with self.saved_jsonl_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        return list(reversed(rows[-limit:]))

    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "total_events": self._stats["total_events"],
                "total_saved": self._stats["total_saved"],
                "likes_planned": self._stats["likes_planned"],
                "saves_planned": self._stats["saves_planned"],
                "skips": self._stats["skips"],
                "pauses": self._stats["pauses"],
                "last_summary": self._stats["last_summary"],
                "recent_events": list(self._stats["recent_events"]),
            }
