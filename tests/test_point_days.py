"""Tests for plain point daily consensus (days[], sources[], newest_run_at) and parity fixtures."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402


def test_days_expected_files_match_fresh_run():
    cfg = pf.load_sources_config()
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        fresh = pf.build_days_expected(reply, meta, cfg)
        expected_path = pf.days_expected_path_for(reply_path)
        raw = expected_path.read_text()
        assert len(raw.splitlines()) == 1, f"{expected_path.name} must be compact JSON"
        on_disk = json.loads(raw)
        assert on_disk == fresh, f"drift in {expected_path.name}"


def test_missing_model_fixture_drops_late_missing_and_null_sources():
    data = json.loads((pf.PARITY_DIR / "smithers-missing-model.days.expected.json").read_text())
    source_ids = [s["id"] for s in data["sources"]]

    assert data["newest_run_at"] == "2026-12-11T00:00:00Z"
    for dropped in ("ecmwf_aifs025_single", "ukmo_seamless", "jma_seamless"):
        assert dropped not in source_ids
        for day in data["days"]:
            assert dropped not in [w["id"] for w in day["weights"]]
            assert dropped not in [b["id"] for b in day["by_source"]]

    assert source_ids == [
        "ecmwf_ifs",
        "gfs_seamless",
        "gem_seamless",
        "icon_seamless",
        "cma_grapes_global",
        "meteofrance_seamless",
    ]


def test_days_weights_sum_and_certainty_null():
    replies = pf.reply_files(pf.PARITY_DIR)
    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        issue_date = dt.date.fromisoformat(meta["issue_date"])
        data = json.loads(pf.days_expected_path_for(reply_path).read_text())

        days = data["days"]
        assert len(days) == 14
        assert [d["day"] for d in days] == list(range(1, 15))

        for day in days:
            expected_date = (issue_date + dt.timedelta(days=day["day"])).isoformat()
            assert day["date"] == expected_date
            assert day["certainty"] is None
            assert day["tier"] is None
            assert "normal" not in day
            assert "scored" not in day

            weights = day["weights"]
            assert day["source_counts"]["high"] == len(weights)
            if weights:
                expected_each = round(1.0 / len(weights), 3)
                for entry in weights:
                    assert entry["weight"] == expected_each
                # Each weight is rounded independently to 3 decimals (max +/-0.0005 per source;
                # e.g. 6 * 0.167 = 1.002).
                max_rounding_drift = 0.0005 * len(weights) + 1e-9
                assert sum(w["weight"] for w in weights) == pytest.approx(1.0, abs=max_rounding_drift)


def test_gappy_fixture_day1_excludes_ecmwf_ifs():
    data = json.loads((pf.PARITY_DIR / "smithers-gappy.days.expected.json").read_text())
    day1 = data["days"][0]
    day2 = data["days"][1]

    assert day1["date"] == "2026-12-12"
    assert "ecmwf_ifs" not in [w["id"] for w in day1["weights"]]
    assert "ecmwf_ifs" not in [b["id"] for b in day1["by_source"]]
    assert day1["source_counts"] == {"high": 8, "low": 8, "precip": 8}

    assert day2["date"] == "2026-12-13"
    assert "ecmwf_ifs" in [w["id"] for w in day2["weights"]]
    assert day2["source_counts"] == {"high": 9, "low": 9, "precip": 9}
