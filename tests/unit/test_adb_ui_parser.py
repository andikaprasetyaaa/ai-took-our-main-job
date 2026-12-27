from __future__ import annotations

from pathlib import Path

import pytest

from doomscroller.adapters.android_adb.ui_parser import parse_bounds, parse_ui_dump

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_parse_bounds_valid_and_invalid() -> None:
    b = parse_bounds("[940,1300][1044,1404]")
    assert b is not None
    assert b.center() == (992, 1352)
    assert parse_bounds("bad") is None
    assert parse_bounds("[10,10][5,5]") is None


def test_parse_ui_dump_extracts_metadata_and_button_bounds() -> None:
    xml_text = (FIXTURES / "sample_feed_ui.xml").read_text(encoding="utf-8")
    parsed = parse_ui_dump(xml_text)
    assert parsed.creator == "@seoul_style"
    assert "#kbeauty" in parsed.hashtags
    assert "#ootd" in parsed.hashtags
    assert "Morning skincare" in parsed.caption
    assert parsed.like_bounds is not None and parsed.like_bounds.center() == (992, 1352)
    assert parsed.save_bounds is not None and parsed.save_bounds.center() == (992, 1692)
    assert parsed.challenge_reason is None


def test_parse_ui_dump_detects_captcha() -> None:
    xml_text = (FIXTURES / "sample_captcha_ui.xml").read_text(encoding="utf-8")
    parsed = parse_ui_dump(xml_text)
    assert parsed.challenge_reason is not None


def test_parse_ui_dump_rejects_dtd() -> None:
    with pytest.raises(ValueError):
        parse_ui_dump("<!DOCTYPE foo><hierarchy></hierarchy>")
