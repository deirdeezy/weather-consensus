"""Tests for the 'Cloudy with sunny breaks' rule (backend/wxc/sky.py, publish.py, sky_breaks_check.py)."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import hourly as hr  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import sky  # noqa: E402
import test_publish as tp  # noqa: E402

LAT, LON = 54.0536, -128.6336
DAY = dt.date(2026, 6, 21)
MODELS = [f"m{i}" for i in range(9)]
PUBLISH_MODELS = tp.POOL + [f"m{i}" for i in range(6)]


def _cloud_source(daylit_times, value, drop=0):
    times = daylit_times[: len(daylit_times) - drop]
    return {"cloud": {hr.hour_key(t): value for t in times}}


def test_breaks_count_mixed_models_and_half_hours_rule():
    daylit = sky.local_day_times(LAT, LON, DAY, 5.0)
    assert len(daylit) >= 10
    # 2 models at <= 70, 6 models > 70, 1 model with fewer than half the hours (skipped)
    too_few = (len(daylit) - 1) // 2  # len * 2 < len(daylit)
    sources = {
        "m0": _cloud_source(daylit, 50.0),
        "m1": _cloud_source(daylit, 65.0),
        "m2": _cloud_source(daylit, 85.0),
        "m3": _cloud_source(daylit, 90.0),
        "m4": _cloud_source(daylit, 95.0),
        "m5": _cloud_source(daylit, 100.0),
        "m6": _cloud_source(daylit, 80.0),
        "m7": _cloud_source(daylit, 75.0),
        "m8": {"cloud": {hr.hour_key(t): 10.0 for t in daylit[:too_few]}},
    }
    n, used = sky.breaks_count(sources, DAY, LAT, LON, MODELS)
    assert (n, used) == (2, 8)

    # Exactly half the hours is enough to be included
    half = (len(daylit) + 1) // 2
    sources["m8"] = {"cloud": {hr.hour_key(t): 10.0 for t in daylit[:half]}}
    n2, used2 = sky.breaks_count(sources, DAY, LAT, LON, MODELS)
    assert (n2, used2) == (3, 9)


def test_breaks_count_boundary_70_vs_70_1():
    daylit = sky.local_day_times(LAT, LON, DAY, 5.0)
    sources = {
        "m0": _cloud_source(daylit, 70.0),
        "m1": _cloud_source(daylit, 70.1),
        "m2": _cloud_source(daylit, 90.0),
        "m3": _cloud_source(daylit, 90.0),
        "m4": _cloud_source(daylit, 90.0),
    }
    n, used = sky.breaks_count(sources, DAY, LAT, LON, MODELS[:5])
    assert (n, used) == (1, 5)


def test_sunny_breaks_requires_five_models_and_cloudy_condition():
    assert sky.sunny_breaks("cloudy", 2, 5, 2) is True
    assert sky.sunny_breaks("cloudy", 2, 4, 2) is False  # under 5 models
    assert sky.sunny_breaks("cloudy", 1, 9, 2) is False  # n < k

    for cond in ("partly", "clear", "rain", "snow", "mixed", None):
        assert sky.sunny_breaks(cond, 9, 9, 1) is False


def test_places_config_has_expected_sky_breaks_k():
    cfg = json.loads((ROOT / "config" / "places.json").read_text())
    by_id = {p["id"]: p["sky_breaks_k"] for p in cfg["places"]}
    assert {k: by_id[k] for k in ("terrace", "kitimat", "mk-bay-marina", "lakelse-lake")} == {
        "terrace": {"1": 1, "2": 2, "3": 2},
        "kitimat": {"1": 2, "2": 2, "3": 2},
        "mk-bay-marina": {"1": 2, "2": 2, "3": 2},
        "lakelse-lake": {"1": 2, "2": 3, "3": 3},
    }
    for pid, k in by_id.items():
        if pid not in ("terrace", "kitimat", "mk-bay-marina", "lakelse-lake"):
            assert k == {"1": 2, "2": 2, "3": 2}


def _make_9_model_hourly_sources(issue_date: dt.date, lat: float, lon: float):
    """Build 9 synthetic hourly sources over 5 climate days:
    - day 1 (lead 1): cloudy (median 90), 2 models at 60 <= 70 -> breaks (k=2)
    - day 2 (lead 2): cloudy (median 90), 1 model at 60 <= 70 -> no breaks (k=2)
    - day 3 (lead 3): partly (median 50), 9 models <= 70 -> no breaks (not cloudy)
    - day 4 (lead 4): cloudy (median 90), 3 models at 60 <= 70 -> no breaks (lead 4+)
    """
    sources = {
        m: {"temp": {}, "precip": {}, "snowfall": {}, "cloud": {}, "wind": {}, "wind_dir": {}, "rh": {}}
        for m in PUBLISH_MODELS
    }
    for lead, (day_breaks, all_cloud) in {
        1: (2, 90.0),
        2: (1, 90.0),
        3: (9, 50.0),
        4: (3, 90.0),
    }.items():
        day = issue_date + dt.timedelta(days=lead)
        start = dt.datetime.combine(day, dt.time(0)) - dt.timedelta(hours=hr.CLIMATE_DAY_OFFSET_H)
        for h in range(28):  # covers 06 UTC..06 UTC climate day and PST daylit hours
            k = hr.hour_key(start + dt.timedelta(hours=h))
            for i, m in enumerate(PUBLISH_MODELS):
                sources[m]["temp"][k] = 5.0
                sources[m]["precip"][k] = 0.0
                sources[m]["snowfall"][k] = 0.0
                sources[m]["cloud"][k] = 60.0 if i < day_breaks else all_cloud
    return sources


def test_publish_sets_sky_breaks_only_when_cloudy_and_n_ge_k_for_leads_1_to_3(tmp_path):
    store = tp.make_store(tmp_path)
    scores_ = json.loads((store / tp.PLACE["id"] / "scores.json").read_text())
    pulls = pb.load_pulls(store, tp.PLACE["id"], tp.CFG["deterministic_pool"])
    place = {**tp.PLACE, "sky_breaks_k": {"1": 2, "2": 2, "3": 2}}
    cfg = {**tp.CFG, "deterministic_pool": PUBLISH_MODELS}
    issue = pb.issue_date_at(tp.NOW)
    srcs = _make_9_model_hourly_sources(issue, place["lat"], place["lon"])

    doc = pb.build(place, cfg, scores_, pulls, None, tp.NOW, hourly_inputs={"sources": srcs})
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert "days.sky_breaks" in doc["verification"]["unverified"]

    d1, d2, d3, d4 = doc["days"][0], doc["days"][1], doc["days"][2], doc["days"][3]
    assert d1["condition"] == "cloudy" and d1.get("sky_breaks") is True
    assert d2["condition"] == "cloudy" and "sky_breaks" not in d2
    assert d3["condition"] == "partly" and "sky_breaks" not in d3
    assert d4["condition"] == "cloudy" and "sky_breaks" not in d4


def test_sky_breaks_check_script_imports_cleanly():
    import sky_breaks_check  # noqa: F401
    assert hasattr(sky_breaks_check, "main")
