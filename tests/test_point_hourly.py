"""Tests for plain point hourly, 3-hour blocks and today parity fixtures."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402
from wxc import hourly as hr  # noqa: E402


def test_hourly_expected_files_match_fresh_run():
    cfg = pf.load_sources_config()
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        fresh = pf.build_hourly_expected(reply, meta, cfg)
        expected_path = pf.hourly_expected_path_for(reply_path)
        raw = expected_path.read_text()
        assert len(raw.splitlines()) == 1, f"{expected_path.name} must be compact JSON"
        on_disk = json.loads(raw)
        assert on_disk == fresh, f"drift in {expected_path.name}"


def test_hourly_and_block_counts_and_metadata():
    expected_blocks = (hr.BLOCKS_TO_H - hr.HOURS) // hr.BLOCK_H
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        data = json.loads(pf.hourly_expected_path_for(reply_path).read_text())

        hourly = data["hourly"]
        blocks = data["blocks"]
        today = data["today"]

        assert len(hourly["time"]) == hr.HOURS
        assert hourly["from"] == hourly["time"][0]
        assert hourly["step_h"] == 1
        assert hourly["method"] == hr.PLAIN_METHOD
        assert hourly["verified"] is False
        assert "snow_cm" not in hourly  # searched places keep the simpler rule
        for field in (f for f in hr.FIELDS if not f.startswith("snow_")):
            assert len(hourly[field]) == hr.HOURS
        for cols in hourly["by_source"].values():
            assert len(cols["temp"]) == hr.HOURS
            assert len(cols["precip_mm"]) == hr.HOURS

        assert len(blocks["time"]) == expected_blocks
        assert blocks["from"] == blocks["time"][0]
        assert blocks["step_h"] == hr.BLOCK_H
        assert blocks["method"] == hr.PLAIN_METHOD
        assert blocks["verified"] is False
        assert "snow_cm" not in hourly  # searched places keep the simpler rule
        for field in (f for f in hr.FIELDS if not f.startswith("snow_")):
            assert len(blocks[field]) == expected_blocks
        for cols in blocks["by_source"].values():
            assert len(cols["temp"]) == expected_blocks
            assert len(cols["precip_mm"]) == expected_blocks

        assert today["date"] == meta["issue_date"]
        assert today["precip_so_far_mm"] is None
        assert today["high_from"] == "forecast"
        assert today["low_from"] == "forecast"
        assert today["verified"] is False


def test_missing_model_fixture_drops_sources_from_by_source():
    data = json.loads((pf.PARITY_DIR / "smithers-missing-model.hourly.expected.json").read_text())
    expected_present = [
        "cma_grapes_global",
        "ecmwf_ifs",
        "gem_seamless",
        "gfs_seamless",
        "icon_seamless",
        "meteofrance_seamless",
    ]
    for section in ("hourly", "blocks"):
        by_src = data[section]["by_source"]
        for dropped in ("ecmwf_aifs025_single", "ukmo_seamless", "jma_seamless"):
            assert dropped not in by_src
        assert sorted(by_src.keys()) == expected_present
