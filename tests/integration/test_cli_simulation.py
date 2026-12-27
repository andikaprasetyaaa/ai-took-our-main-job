from __future__ import annotations

import json
from pathlib import Path

from doomscroller.adapters.cli.main import main


def test_cli_simulation_mode_end_to_end(tmp_path: Path, capsys) -> None:
    exit_code = main([
        "--mode", "sim",
        "--config", "config/profiles.example.json",
        "--data-dir", str(tmp_path),
        "--max-videos", "6",
        "--quiet",
    ])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Session summary:" in captured.out

    summary_path = tmp_path / "logs" / "session_summary.json"
    saved_path = tmp_path / "saved" / "saved_videos.jsonl"
    assert summary_path.is_file()
    assert saved_path.is_file()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["videos_seen"] == 6
    assert summary["dry_run"] is True
    assert summary["likes_executed"] == 0
    assert summary["likes_planned"] >= 3
