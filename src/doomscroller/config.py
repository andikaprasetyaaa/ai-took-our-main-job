"""Configuration loading for profiles and Android ADB layout."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

from doomscroller.domain.models import InterestProfile


def _read_config_file(path: Path) -> Dict[str, Any]:
    raw_text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "YAML config requires PyYAML. Use .json or install with: pip install -e '.[yaml]'"
            ) from exc
        loaded = yaml.safe_load(raw_text)
    else:
        loaded = json.loads(raw_text)
    if not isinstance(loaded, dict):
        raise ValueError(f"Config file {path} must contain a JSON/YAML object at top level.")
    return loaded


def _as_tuple(data: Any) -> Tuple[str, ...]:
    if not data:
        return ()
    return tuple(str(x).strip() for x in data if str(x).strip())


def load_profiles(path: Path) -> Tuple[str, Dict[str, InterestProfile]]:
    """Load active profile name and InterestProfile mapping from JSON/YAML."""
    doc = _read_config_file(Path(path))
    raw_profiles = doc.get("profiles", {})
    if not isinstance(raw_profiles, dict) or not raw_profiles:
        raise ValueError(f"Config {path} must define a non-empty 'profiles' object.")

    profiles: Dict[str, InterestProfile] = {}
    for name, cfg in raw_profiles.items():
        if not isinstance(cfg, dict):
            continue
        profiles[str(name)] = InterestProfile(
            name=str(name),
            description=str(cfg.get("description", "")),
            hashtags=_as_tuple(cfg.get("hashtags")),
            keywords=_as_tuple(cfg.get("keywords")),
            blocked_keywords=_as_tuple(cfg.get("blocked_keywords")),
            allowed_creators=_as_tuple(cfg.get("allowed_creators")),
            blocked_creators=_as_tuple(cfg.get("blocked_creators")),
            positive_visual_prompts=_as_tuple(cfg.get("positive_visual_prompts")),
            negative_visual_prompts=_as_tuple(cfg.get("negative_visual_prompts")),
            like_threshold=float(cfg.get("like_threshold", 0.55)),
            save_threshold=float(cfg.get("save_threshold", 0.80)),
            metadata_weight=float(cfg.get("metadata_weight", 0.70)),
            visual_weight=float(cfg.get("visual_weight", 0.30)),
            search_queries=_as_tuple(cfg.get("search_queries")),
            search_boost=float(cfg.get("search_boost", 0.55)),
        )

    active = str(doc.get("active_profile") or next(iter(profiles.keys())))
    if active not in profiles:
        raise ValueError(f"Active profile '{active}' not found in {path}.")
    return active, profiles


def load_adb_layout(path: Path) -> Dict[str, Any]:
    """Load Android ADB coordinate ratios and UI-node hints."""
    return _read_config_file(Path(path))
