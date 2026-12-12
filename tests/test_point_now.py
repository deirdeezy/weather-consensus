"""Tests for SWOB now and nearest-station parity fixtures."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402
from wxc import obs  # noqa: E402


def test_now_expected_files_match_fresh_run():
    for spec in pf.NOW_FIXTURES:
        fresh = pf.build_now_expected(spec)
        expected_path = pf.STATIONS_DIR / f"{spec['tag']}.now.expected.json"
        raw = expected_path.read_text()
        assert len(raw.splitlines()) == 1, f"{expected_path.name} must be compact JSON"
        on_disk = json.loads(raw)
        assert on_disk == fresh, f"drift in {expected_path.name}"
        assert on_disk["station"]["id"] == spec["climate_id"]
        assert on_disk["values_from"]["temp"] == "minute"
        assert on_disk["values_from"]["wind"] == "hourly"
        assert "basis" in on_disk
        assert "condition" in on_disk


def test_nearest_expected_file_matches_fresh_run_and_has_20_points():
    fresh = pf.build_nearest_expected()
    expected_path = pf.STATIONS_DIR / "stations.nearest.expected.json"
    raw = expected_path.read_text()
    assert len(raw.splitlines()) == 1
    on_disk = json.loads(raw)
    assert on_disk == fresh
    assert on_disk["max_km"] == obs.MAX_KM
    assert len(on_disk["points"]) == 20
    # Must include both within-10-km and over-10-km points.
    assert any(p["within_max_km"] for p in on_disk["points"])
    assert any(not p["within_max_km"] for p in on_disk["points"])
