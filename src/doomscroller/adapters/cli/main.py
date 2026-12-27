"""Unified CLI for running the doom scroller across sim, ADB, and bridge modes."""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import List, Optional

from doomscroller.adapters.android_adb.controller import AndroidAdbFeedAdapter
from doomscroller.adapters.bridge.http_bridge import create_bridge_server
from doomscroller.adapters.classifiers.clip_topic import ClipTopicClassifier
from doomscroller.adapters.classifiers.composite import CompositeClassifier
from doomscroller.adapters.classifiers.metadata import MetadataKeywordClassifier
from doomscroller.adapters.simulation.controller import SimulationFeedAdapter
from doomscroller.adapters.storage.local_store import JsonlEventStore
from doomscroller.application.service import ScrollLoopService
from doomscroller.config import load_adb_layout, load_profiles
from doomscroller.domain.models import SafetyLimits, VideoEvent
from doomscroller.ports.contracts import ClassifierPort


def build_classifier(use_clip: bool = False) -> ClassifierPort:
    meta = MetadataKeywordClassifier()
    if not use_clip:
        return meta
    clip = ClipTopicClassifier()
    if not clip.available:
        print(
            "[warn] Optional CLIP vision dependencies not installed; falling back to metadata classifier. "
            "Install extras with: pip install -e '.[vision]'",
            file=sys.stderr,
        )
        return meta
    return CompositeClassifier(metadata_classifier=meta, visual_classifier=clip)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doomscroller",
        description="Safe, local-first AI doom scroller curator (Simulation, Android ADB, and Web Extension Bridge).",
    )
    parser.add_argument(
        "--mode",
        choices=("sim", "adb", "bridge"),
        default="sim",
        help="Execution surface: sim (offline demo), adb (Android device), or bridge (Web Extension API).",
    )
    parser.add_argument("--config", default="config/profiles.example.json", help="Profile JSON/YAML file.")
    parser.add_argument("--profile", default=None, help="Profile name override.")
    parser.add_argument(
        "--search",
        default=None,
        help="Search-first query to open on TikTok before scrolling and liking.",
    )
    parser.add_argument(
        "--search-boost",
        type=float,
        default=None,
        help="Optional relevance boost (0..1) applied to videos coming from --search.",
    )
    parser.add_argument("--adb-layout", default="config/adb_layout.example.json", help="ADB layout JSON file.")
    parser.add_argument("--adb-path", default=os.environ.get("ADB_PATH", "adb"), help="Path to adb binary.")
    parser.add_argument("--adb-serial", default=os.environ.get("ADB_SERIAL") or None, help="Target ADB device serial.")
    parser.add_argument("--capture-frames", action="store_true", help="Capture screenshots via adb screencap.")
    parser.add_argument("--no-foreground-check", action="store_true", help="Skip TikTok foreground package check.")
    parser.add_argument("--use-clip", action="store_true", help="Enable optional local CLIP topic scoring.")
    parser.add_argument("--data-dir", default="data", help="Directory for logs, saved videos, and captures.")
    parser.add_argument(
        "--live-actions",
        action="store_true",
        help="Opt in to real Like/Save taps (default is dry-run).",
    )
    parser.add_argument("--max-videos", type=int, default=30)
    parser.add_argument("--max-likes", type=int, default=10)
    parser.add_argument("--max-saves", type=int, default=8)
    parser.add_argument("--max-actions-per-hour", type=int, default=40)
    parser.add_argument("--min-interval", type=float, default=2.0)
    parser.add_argument("--max-interval", type=float, default=5.0)
    parser.add_argument("--no-like", action="store_true", help="Disable Like planning.")
    parser.add_argument("--no-save", action="store_true", help="Disable Save/Bookmark planning.")
    parser.add_argument("--bridge-host", default=os.environ.get("BRIDGE_HOST", "127.0.0.1"))
    parser.add_argument("--bridge-port", type=int, default=int(os.environ.get("BRIDGE_PORT", "8765")))
    parser.add_argument("--bridge-token", default=os.environ.get("BRIDGE_TOKEN") or None)
    parser.add_argument("--quiet", action="store_true", help="Suppress per-video console lines.")
    return parser


def _print_event(event: VideoEvent) -> None:
    caption_short = event.caption.replace("\n", " ")[:70]
    print(
        f"[{event.source}] score={event.score:.2f} planned={event.planned_action} "
        f"exec={event.executed_action} saved={event.saved_to_disk} | "
        f"{event.creator} {caption_short!r} ({event.reason})"
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    active_name, profiles = load_profiles(Path(args.config))
    profile_name = args.profile or active_name
    if profile_name not in profiles:
        print(f"[error] Profile '{profile_name}' not found. Available: {list(profiles.keys())}", file=sys.stderr)
        return 2
    profile = profiles[profile_name]
    if args.search_boost is not None:
        profile = replace(profile, search_boost=max(0.0, min(1.0, float(args.search_boost))))

    dry_run = not args.live_actions
    data_dir = Path(args.data_dir)
    storage = JsonlEventStore(data_dir)
    classifier = build_classifier(use_clip=args.use_clip)

    if args.mode == "bridge":
        server = create_bridge_server(
            host=args.bridge_host,
            port=args.bridge_port,
            classifier=classifier,
            storage=storage,
            profile=profile,
            token=args.bridge_token,
            dry_run=dry_run,
        )
        print(f"Doom Scroller Bridge listening at http://{args.bridge_host}:{args.bridge_port}/")
        print(f"Profile: {profile.name} | Mode: {'DRY-RUN' if dry_run else 'LIVE'}")
        print(f"X-Bridge-Token: {server.state.token}")
        print("Paste the token into the Chrome/Edge extension Options page. Press Ctrl+C to stop.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping bridge...")
        finally:
            server.server_close()
        return 0

    limits = SafetyLimits(
        dry_run=dry_run,
        max_videos=args.max_videos,
        max_likes=args.max_likes,
        max_saves=args.max_saves,
        max_actions_per_hour=args.max_actions_per_hour,
        min_interval_seconds=0.0 if args.mode == "sim" else args.min_interval,
        max_interval_seconds=0.0 if args.mode == "sim" else args.max_interval,
        matched_dwell_min_seconds=0.0 if args.mode == "sim" else 4.0,
        matched_dwell_max_seconds=0.0 if args.mode == "sim" else 9.0,
        skip_dwell_min_seconds=0.0 if args.mode == "sim" else 0.8,
        skip_dwell_max_seconds=0.0 if args.mode == "sim" else 2.2,
        enable_like=not args.no_like,
        enable_save=not args.no_save,
    )

    if args.mode == "sim":
        feed = SimulationFeedAdapter(dry_run=dry_run)
    else:
        layout_path = Path(args.adb_layout)
        layout = load_adb_layout(layout_path) if layout_path.is_file() else {}
        feed = AndroidAdbFeedAdapter(
            adb_path=args.adb_path,
            serial=args.adb_serial,
            dry_run=dry_run,
            layout=layout,
            capture_frames=args.capture_frames,
            captures_dir=data_dir / "captures",
            verify_foreground=not args.no_foreground_check,
        )

    service = ScrollLoopService(
        feed=feed,
        classifier=classifier,
        storage=storage,
        profile=profile,
        limits=limits,
        on_event=None if args.quiet else _print_event,
        search_query=args.search,
    )
    summary = service.run()
    print("\nSession summary:")
    print(json.dumps(asdict(summary), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
