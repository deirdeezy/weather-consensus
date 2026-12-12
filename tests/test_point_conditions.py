"""Tests for plain point conditions, snow share and sunny breaks parity fixtures."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402
from wxc import hourly as hr  # noqa: E402


def test_conditions_expected_files_match_fresh_run():
    cfg = pf.load_sources_config()
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        fresh = pf.build_conditions_expected(reply, meta, cfg)
        expected_path = pf.conditions_expected_path_for(reply_path)
        raw = expected_path.read_text()
        assert len(raw.splitlines()) == 1, f"{expected_path.name} must be compact JSON"
        on_disk = json.loads(raw)
        assert on_disk == fresh, f"drift in {expected_path.name}"


def test_every_condition_is_valid_class_or_null():
    valid = set(hr.CLASSES) | {None}
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        data = json.loads(pf.conditions_expected_path_for(reply_path).read_text())
        assert data["today"] in valid
        assert len(data["hourly"]) == hr.HOURS
        assert all(c in valid for c in data["hourly"])
        assert len(data["blocks"]) == (hr.BLOCKS_TO_H - hr.HOURS) // hr.BLOCK_H
        assert all(c in valid for c in data["blocks"])
        assert len(data["days"]) == 14
        for d in data["days"]:
            assert d["condition"] in valid
        for d in data["days_without_k"]:
            assert d["condition"] in valid


def test_without_k_no_day_has_sky_breaks():
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        assert "sky_breaks_k" in meta
        data = json.loads(pf.conditions_expected_path_for(reply_path).read_text())
        for d in data["days_without_k"]:
            assert "sky_breaks" not in d
        for d in data["days"]:
            if d["day"] > 3:
                assert "sky_breaks" not in d


def test_fixtures_have_non_null_snow_share():
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    snow_share_days = 0
    for reply_path in replies:
        data = json.loads(pf.conditions_expected_path_for(reply_path).read_text())
        for d in data["days"]:
            if d.get("snow_share") is not None:
                assert 0.0 <= d["snow_share"] <= 1.0
                snow_share_days += 1
    assert snow_share_days >= 1
