"""Tests for climate-day daily aggregation and parity fixtures."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402
from wxc import daily as dy  # noqa: E402


def test_daily_expected_files_match_fresh_run():
    cfg = pf.load_sources_config()
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        reply = json.loads(reply_path.read_text())
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        fresh = pf.build_daily_expected(reply, cfg, pf.zone_from(meta))
        expected_path = pf.daily_expected_path_for(reply_path)
        raw = expected_path.read_text()
        assert len(raw.splitlines()) == 1, f"{expected_path.name} must be compact JSON"
        on_disk = json.loads(raw)
        assert on_disk == fresh, f"drift in {expected_path.name}"


def test_gappy_fixture_day2_null_and_day3_present():
    data = json.loads((pf.PARITY_DIR / "smithers-gappy.daily.expected.json").read_text())
    ecmwf = data["ecmwf_ifs"]

    for mode in ("default", "hour_ending"):
        by_date = {row["date"]: row for row in ecmwf[mode]}
        day2 = by_date["2026-12-12"]
        assert day2["tmax"] is None
        assert day2["tmin"] is None
        assert day2["pcp"] is None

        day3 = by_date["2026-12-13"]
        assert day3["tmax"] is not None
        assert day3["tmin"] is not None
        assert day3["pcp"] is not None

    # Other models in the gappy fixture were not altered and remain present on day 2.
    gfs_day2 = {row["date"]: row for row in data["gfs_seamless"]["default"]}["2026-12-12"]
    assert gfs_day2["tmax"] is not None
    assert gfs_day2["tmin"] is not None
    assert gfs_day2["pcp"] is not None


def test_partial_first_and_last_climate_days_are_null():
    data = json.loads((pf.PARITY_DIR / "smithers-2026-12-11.daily.expected.json").read_text())
    for source_id, modes in data.items():
        default_rows = modes["default"]
        assert default_rows[-1]["date"] == "2026-12-26"
        assert default_rows[-1]["tmax"] is None, f"{source_id} default last day tmax"
        assert default_rows[-1]["tmin"] is None, f"{source_id} default last day tmin"
        assert default_rows[-1]["pcp"] is None, f"{source_id} default last day pcp"

        he_rows = modes["hour_ending"]
        assert he_rows[0]["date"] == "2026-12-10"
        assert he_rows[0]["tmax"] is None, f"{source_id} hour_ending first day tmax"
        assert he_rows[0]["tmin"] is None, f"{source_id} hour_ending first day tmin"
        assert he_rows[0]["pcp"] is None, f"{source_id} hour_ending first day pcp"

        assert he_rows[-1]["date"] == "2026-12-26"
        assert he_rows[-1]["tmax"] is None, f"{source_id} hour_ending last day tmax"
        assert he_rows[-1]["tmin"] is None, f"{source_id} hour_ending last day tmin"
        assert he_rows[-1]["pcp"] is None, f"{source_id} hour_ending last day pcp"

    # Synthetic window with < 22 hours on both the first and last climate days.
    start = dt.datetime(2026, 12, 11, 10, 0)
    times = [(start + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(49)]
    temps = [float(h % 10) for h in range(49)]
    precips = [0.5] * 49

    for hour_ending in (False, True):
        df = dy.hourly_to_daily(times, temps, precips, hour_ending_rain=hour_ending).sort_index()
        first_day = df.iloc[0]
        middle_day = df.loc[dt.date(2026, 12, 12)]
        last_day = df.iloc[-1]

        assert pd.isna(first_day["tmax"])
        assert pd.isna(first_day["tmin"])
        assert pd.isna(first_day["pcp"])

        assert not pd.isna(middle_day["tmax"])
        assert not pd.isna(middle_day["tmin"])
        assert not pd.isna(middle_day["pcp"])

        assert pd.isna(last_day["tmax"])
        assert pd.isna(last_day["tmin"])
        assert pd.isna(last_day["pcp"])
