"""Sky scoring helpers (backend/wxc/sky.py)."""
import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import sky  # noqa: E402

# GOES-18 fixed grid constants as the ACMF files carry them
LON0, H, REQ, RPOL = -137.0, 35786023.0, 6378137.0, 6356752.31414


@pytest.mark.parametrize("term,cloud,sun", [
    ("Clear", 0.0, True),
    ("Mainly Clear", 25.0, True),
    ("Mostly Cloudy", 70.0, True),
    ("Cloudy", 100.0, False),
    ("Rain,Fog", 100.0, False),
    ("Snow", 100.0, False),
    ("Fog", 100.0, False),
    ("Rain Showers", 75.0, False),
    ("Rain Showers,Fog", 100.0, False),   # fog hides the sky
    ("Blowing Snow,Drifting Snow", None, None),
    ("Smoke", None, None),
    ("NA", None, None),
    (None, None, None),
])
def test_terms(term, cloud, sun):
    assert sky.term_cloud(term) == cloud
    assert sky.term_sun(term) is sun


def test_fixed_grid_round_trip():
    for lat, lon in [(54.0536, -128.6336), (54.4685, -128.578), (0.0, -137.0)]:
        x, y = sky.fixed_grid(lat, lon, LON0, H, REQ, RPOL)
        back = sky.grid_latlon(x, y, LON0, H, REQ, RPOL)
        assert back[0] == pytest.approx(lat, abs=1e-6)
        assert back[1] == pytest.approx(lon, abs=1e-6)


def test_fixed_grid_sub_satellite_point():
    assert sky.fixed_grid(0.0, -137.0, LON0, H, REQ, RPOL) == pytest.approx((0.0, 0.0), abs=1e-12)
    # off the disk
    assert sky.grid_latlon(0.2, 0.2, LON0, H, REQ, RPOL) is None


def test_fixed_grid_matches_goes_pug_example():
    # GOES-R PUG Vol 3 section 5.1.2.8.1 worked example (GOES-East, lon0 -75):
    # 33.846162 N, 84.690932 W -> x -0.024052 rad, y 0.095340 rad
    x, y = sky.fixed_grid(33.846162, -84.690932, -75.0, H, REQ, RPOL)
    assert x == pytest.approx(-0.024052, abs=1e-6)
    assert y == pytest.approx(0.095340, abs=1e-6)


def test_km_between():
    assert sky.km_between(54.0, -128.0, 54.0, -128.0) == 0
    assert sky.km_between(54.0, -128.0, 55.0, -128.0) == pytest.approx(111.2, abs=0.1)


def test_mask_fraction():
    assert sky.mask_fraction([0, 1, 2, 3]) == (50.0, 4)
    assert sky.mask_fraction([3, 3, 255]) == (100.0, 2)
    assert sky.mask_fraction([255, 255]) == (None, 0)


def test_daytime_mean_needs_every_hour():
    day = dt.date(2026, 12, 11)
    vals = {"2026-12-11T18:00": 100, "2026-12-11T21:00": 40}
    assert sky.daytime_mean(vals, day) == 70
    assert sky.daytime_mean({"2026-12-11T18:00": 100}, day) is None
    assert sky.daytime_mean({"2026-12-11T18:00": 100, "2026-12-11T21:00": None}, day) is None


def test_shows_breaks_uses_app_classes():
    assert sky.shows_breaks(70) is True     # partly (30 to 70 inclusive)
    assert sky.shows_breaks(70.5) is False  # cloudy
    assert sky.shows_breaks(10) is True
    assert sky.shows_breaks(None) is None


def test_score_pairs():
    s = sky.score_pairs([(100, 100, False), (50, 100, True), (20, 0, True), (None, 10, True)])
    assert s["n"] == 3
    assert s["hit3"] == pytest.approx(2 / 3)
    assert s["mae"] == pytest.approx((0 + 50 + 20) / 3)
    assert s["bias"] == pytest.approx((0 - 50 + 20) / 3)
    assert s["sun_n"] == 3 and s["sun_hit"] == 1.0
    assert sky.score_pairs([]) == {"n": 0}


def test_minority_breaks():
    seven_cloudy = {f"m{i}": 95 for i in range(7)}
    rows = [
        # median cloudy, two of nine show breaks, sun seen
        {"models": {**seven_cloudy, "gfs": 40, "jma": 55}, "sun": True},
        # median cloudy, one shows breaks, no sun
        {"models": {**seven_cloudy, "gfs": 40, "jma": 90}, "sun": False},
        # median cloudy, none show breaks
        {"models": {**seven_cloudy, "gfs": 90, "jma": 90}, "sun": False},
        # majority shows breaks
        {"models": {f"m{i}": 20 for i in range(9)}, "sun": True},
        # too few models, skipped
        {"models": {"gfs": 40, "jma": 90}, "sun": True},
        # no truth, skipped
        {"models": {**seven_cloudy, "gfs": 40, "jma": 90}, "sun": None},
    ]
    mb = sky.minority_breaks(rows)
    assert (mb["minority_days"], mb["minority_sun"]) == (2, 1)
    assert (mb["none_days"], mb["none_sun"]) == (1, 0)
    assert (mb["majority_days"], mb["majority_sun"]) == (1, 1)
    assert mb["by_model"]["gfs"] == {"days": 2, "sun": 1}
    assert mb["by_model"]["jma"] == {"days": 1, "sun": 1}
    # every scored day, by how many models show breaks
    assert mb["by_count"] == {"2": {"days": 1, "sun": 1}, "1": {"days": 1, "sun": 0},
                              "0": {"days": 1, "sun": 0}, "9": {"days": 1, "sun": 1}}
