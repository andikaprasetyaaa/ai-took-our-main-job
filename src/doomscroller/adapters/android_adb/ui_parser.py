"""Parser for Android `uiautomator dump` XML hierarchies."""
from __future__ import annotations

import random
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from doomscroller.domain.rules import detect_challenge_text, extract_hashtags

_BOUNDS_RE = re.compile(r"^\[(\d+),(\d+)\]\[(\d+),(\d+)\]$")
_CREATOR_RE = re.compile(r"^@([A-Za-z0-9._]{2,32})$")

DEFAULT_LIKE_DESC: Tuple[str, ...] = ("like", "suka", "digg")
DEFAULT_SAVE_DESC: Tuple[str, ...] = ("favorite", "bookmark", "add to favorites", "simpan", "favorit")
DEFAULT_SHARE_DESC: Tuple[str, ...] = ("share", "bagikan")
DEFAULT_CAPTION_IDS: Tuple[str, ...] = ("desc", "caption", "title")
DEFAULT_CREATOR_IDS: Tuple[str, ...] = ("author", "username", "user_name", "title")
DEFAULT_LIKE_IDS: Tuple[str, ...] = ("like", "digg")
DEFAULT_SAVE_IDS: Tuple[str, ...] = ("favorite", "collect", "bookmark")
DEFAULT_SEARCH_DESC: Tuple[str, ...] = ("search", "cari")
DEFAULT_SEARCH_IDS: Tuple[str, ...] = ("search_btn", "search_icon", "iv_search", "et_search", "search_input")
DEFAULT_VIDEOS_TAB_KEYWORDS: Tuple[str, ...] = ("videos", "video")


@dataclass(frozen=True)
class Bounds:
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def width(self) -> int:
        return max(0, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(0, self.y2 - self.y1)

    def center(self) -> Tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)

    def sample_point(self, jitter_px: int = 4, rng: Optional[random.Random] = None) -> Tuple[int, int]:
        cx, cy = self.center()
        if jitter_px <= 0 or self.width < 4 or self.height < 4:
            return (cx, cy)
        r = rng or random.Random()
        max_jx = min(jitter_px, max(0, (self.width // 2) - 1))
        max_jy = min(jitter_px, max(0, (self.height // 2) - 1))
        return (
            cx + r.randint(-max_jx, max_jx),
            cy + r.randint(-max_jy, max_jy),
        )


@dataclass(frozen=True)
class ParsedFeedScreen:
    creator: str
    caption: str
    hashtags: Tuple[str, ...]
    raw_text: str
    like_bounds: Optional[Bounds]
    save_bounds: Optional[Bounds]
    share_bounds: Optional[Bounds]
    challenge_reason: Optional[str]
    search_bounds: Optional[Bounds] = None
    videos_tab_bounds: Optional[Bounds] = None
    first_video_bounds: Optional[Bounds] = None


def parse_bounds(bounds_str: str) -> Optional[Bounds]:
    if not bounds_str:
        return None
    m = _BOUNDS_RE.match(bounds_str.strip())
    if not m:
        return None
    x1, y1, x2, y2 = (int(m.group(i)) for i in range(1, 5))
    if x2 <= x1 or y2 <= y1:
        return None
    return Bounds(x1=x1, y1=y1, x2=x2, y2=y2)


def _matches_any(value: str, needles: Sequence[str]) -> bool:
    low = value.lower()
    return any(n.lower() in low for n in needles if n)


def _extract_creator(text: str, res_id: str, creator_ids: Sequence[str]) -> Optional[str]:
    clean = text.strip()
    if not clean:
        return None
    if _CREATOR_RE.match(clean):
        return clean
    if res_id and _matches_any(res_id, creator_ids) and len(clean) <= 36 and " " not in clean:
        return clean if clean.startswith("@") else f"@{clean}"
    return None


def parse_ui_dump(
    xml_text: str,
    layout: Optional[Dict[str, Any]] = None,
) -> ParsedFeedScreen:
    """Extract caption, creator, hashtags, button bounds, and challenge flags."""
    if not xml_text or not xml_text.strip():
        return ParsedFeedScreen("", "", (), "", None, None, None, None)

    upper_head = xml_text[:1024].upper()
    if "<!DOCTYPE" in upper_head or "<!ENTITY" in upper_head:
        raise ValueError("Refusing XML payload containing DTD/ENTITY declarations.")

    # Trim any leading shell chatter before the XML declaration or root node.
    xml_start = xml_text.find("<?xml")
    if xml_start < 0:
        xml_start = xml_text.find("<hierarchy")
    if xml_start > 0:
        xml_text = xml_text[xml_start:]

    root = ET.fromstring(xml_text)

    cfg = layout or {}
    like_desc = tuple(cfg.get("like_content_desc_keywords", DEFAULT_LIKE_DESC))
    save_desc = tuple(cfg.get("save_content_desc_keywords", DEFAULT_SAVE_DESC))
    share_desc = tuple(cfg.get("share_content_desc_keywords", DEFAULT_SHARE_DESC))
    caption_ids = tuple(cfg.get("caption_resource_id_hints", DEFAULT_CAPTION_IDS))
    creator_ids = tuple(cfg.get("creator_resource_id_hints", DEFAULT_CREATOR_IDS))
    like_ids = tuple(cfg.get("like_resource_id_hints", DEFAULT_LIKE_IDS))
    save_ids = tuple(cfg.get("save_resource_id_hints", DEFAULT_SAVE_IDS))
    search_desc = tuple(cfg.get("search_content_desc_keywords", DEFAULT_SEARCH_DESC))
    search_ids = tuple(cfg.get("search_resource_id_hints", DEFAULT_SEARCH_IDS))
    videos_tab_kws = tuple(cfg.get("videos_tab_keywords", DEFAULT_VIDEOS_TAB_KEYWORDS))

    text_chunks: List[str] = []
    caption_candidates: List[Tuple[int, str]] = []
    creator = ""
    like_bounds: Optional[Bounds] = None
    save_bounds: Optional[Bounds] = None
    share_bounds: Optional[Bounds] = None
    search_bounds: Optional[Bounds] = None
    videos_tab_bounds: Optional[Bounds] = None
    video_card_candidates: List[Tuple[int, int, int, Bounds]] = []
    video_card_hints = ("cover", "thumb", "video", "player", "image", "card", "item")
    first_video_bounds: Optional[Bounds] = None

    for node in root.iter("node"):
        text = (node.attrib.get("text") or "").strip()
        desc = (node.attrib.get("content-desc") or "").strip()
        res_id = (node.attrib.get("resource-id") or "").strip()
        bounds = parse_bounds(node.attrib.get("bounds") or "")

        if text:
            text_chunks.append(text)
        if desc:
            text_chunks.append(desc)

        if not creator and text:
            found = _extract_creator(text, res_id, creator_ids)
            if found:
                creator = found

        if text:
            priority = 0
            if "#" in text:
                priority += 3
            if res_id and _matches_any(res_id, caption_ids):
                priority += 2
            if len(text) >= 18:
                priority += 1
            if priority > 0 and not _CREATOR_RE.match(text):
                caption_candidates.append((priority * 1000 + len(text), text))

        if bounds is not None:
            if like_bounds is None and (
                (desc and _matches_any(desc, like_desc))
                or (res_id and _matches_any(res_id, like_ids))
            ):
                like_bounds = bounds
            elif save_bounds is None and (
                (desc and _matches_any(desc, save_desc))
                or (res_id and _matches_any(res_id, save_ids))
            ):
                save_bounds = bounds
            elif share_bounds is None and desc and _matches_any(desc, share_desc):
                share_bounds = bounds
            elif search_bounds is None and (
                (desc and _matches_any(desc, search_desc))
                or (res_id and _matches_any(res_id, search_ids))
            ):
                search_bounds = bounds
            elif videos_tab_bounds is None and text and text.strip().lower() in {k.lower() for k in videos_tab_kws}:
                videos_tab_bounds = bounds

            clickable = (node.attrib.get("clickable") or "").lower() == "true"
            has_card_hint = bool(res_id and _matches_any(res_id, video_card_hints))
            if (
                (clickable or has_card_hint)
                and bounds.y1 >= 260
                and 200 <= bounds.width < 1000
                and 260 <= bounds.height < 1800
            ):
                # Prefer cards carrying explicit cover/video hints, then top-left ordering.
                score_rank = 0 if has_card_hint else 1
                video_card_candidates.append((score_rank, bounds.y1, bounds.x1, bounds))

    video_card_candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    first_video_bounds = video_card_candidates[0][3] if video_card_candidates else None

    caption_candidates.sort(key=lambda pair: pair[0], reverse=True)
    caption = caption_candidates[0][1] if caption_candidates else ""
    raw_text = " | ".join(text_chunks)
    hashtags = extract_hashtags(f"{caption} {raw_text}")
    challenge_reason = detect_challenge_text(raw_text)

    return ParsedFeedScreen(
        creator=creator,
        caption=caption,
        hashtags=hashtags,
        raw_text=raw_text,
        like_bounds=like_bounds,
        save_bounds=save_bounds,
        share_bounds=share_bounds,
        challenge_reason=challenge_reason,
        search_bounds=search_bounds,
        videos_tab_bounds=videos_tab_bounds,
        first_video_bounds=first_video_bounds,
    )
