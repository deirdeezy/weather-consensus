"""Tests for nightly sky truth (wxc.goes, wxc.sky_truth, backend/scripts/sky_nightly.py)."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

from wxc import nowcast as nc  # noqa: E402
from wxc import sky  # noqa: E402
from wxc import sky_truth as st  # noqa: E402
import sky_backtest as sb  # noqa: E402
import sky_experiments as se  # noqa: E402
import sky_models as sm  # noqa: E402
import sky_nightly as sn  # noqa: E402

KITIMAT = (54.0536, -128.6336)
TERRACE = (54.52167, -128.6075)
SUMMER_DAY = dt.date(2026, 6, 21)
WINTER_DAY = dt.date(2026, 12, 11)


def _truth_days_for(monkeypatch, kind, point, terms, acm, dsr, lat, lon, day):
    monkeypatch.setattr(se, "days_range", lambda: iter([day]))
    return se.truth_days(kind, point, terms, acm, dsr, lat, lon).get(day)


def test_research_scripts_import_and_goes_exports():
    from wxc import goes

    assert goes.RangeFile is sb.RangeFile
    assert goes.list_scan is sb.list_scan
    assert goes.point_pixels is sb.point_pixels
    assert goes.read_hour is sm.read_hour


@pytest.mark.parametrize("case", ["clear", "cloudy", "breaks", "too_few"])
def test_goes_day_matches_truth_days(monkeypatch, case):
    lat, lon = KITIMAT
    times = sky.local_day_times(lat, lon, SUMMER_DAY, 5.0)
    assert len(times) >= 10
    if case == "clear":
        hours = {nc.hour_key(t): 10.0 for t in times}
    elif case == "cloudy":
        hours = {nc.hour_key(t): 95.0 for t in times}
    elif case == "breaks":
        hours = {nc.hour_key(t): 95.0 for t in times}
        hours[nc.hour_key(times[3])] = 80.0
    else:
        hours = {nc.hour_key(t): 20.0 for t in times[:2]}

    dsr_times = sky.local_day_times(lat, lon, SUMMER_DAY, 15.0)
    dsr = {nc.hour_key(dsr_times[0]): 600.0} if case != "cloudy" else {nc.hour_key(dsr_times[0]): 100.0}

    got = st.goes_day(hours, lat, lon, SUMMER_DAY, dsr=dsr)
    exp = _truth_days_for(
        monkeypatch, "goes", "kitimat", {}, {"kitimat": hours}, {"kitimat": dsr}, lat, lon, SUMMER_DAY
    )
    if case == "too_few":
        assert got is None and exp is None
        return

    assert got is not None and exp is not None
    for k in ("cloud", "cls", "sun", "word", "sun_dsr"):
        assert got[k] == exp[k]
    assert got["hours"] == len(hours)


def test_goes_day_winter_no_dsr_above_15_deg():
    lat, lon = KITIMAT
    times = sky.local_day_times(lat, lon, WINTER_DAY, 5.0)
    assert len(times) >= 3
    assert sky.local_day_times(lat, lon, WINTER_DAY, 15.0) == []
    hours = {nc.hour_key(t): 50.0 for t in times}
    got = st.goes_day(hours, lat, lon, WINTER_DAY, dsr={nc.hour_key(times[0]): 500.0})
    assert got is not None
    assert got["cls"] == "partly"
    assert got["word"] == "partly"
    assert got["sun_dsr"] is None


@pytest.mark.parametrize("case", ["clear", "cloudy", "breaks", "too_few"])
def test_observer_day_matches_truth_days(monkeypatch, case):
    lat, lon = TERRACE
    times = sky.local_day_times(lat, lon, SUMMER_DAY, 5.0, st.SYNOPTIC)
    assert len(times) >= 4
    if case == "clear":
        terms = {nc.hour_key(t): "Clear" for t in times}
    elif case == "cloudy":
        terms = {nc.hour_key(t): "Cloudy" for t in times}
    elif case == "breaks":
        terms = {nc.hour_key(t): "Cloudy" for t in times}
        terms[nc.hour_key(times[1])] = "Mostly Cloudy"
    else:
        terms = {nc.hour_key(times[0]): "Clear"}

    got = st.observer_day(terms, lat, lon, SUMMER_DAY)
    exp = _truth_days_for(
        monkeypatch, "observer", "terrace", terms, {}, {}, lat, lon, SUMMER_DAY
    )
    if case == "too_few":
        assert got is None and exp is None
        return

    assert got is not None and exp is not None
    for k in ("cloud", "cls", "sun", "word", "sun_dsr"):
        assert got[k] == exp[k]
    assert got["hours"] == len(terms)


def _setup_workspace(tmp_path):
    cfg = tmp_path / "config"
    cfg.mkdir()
    places = [
        {"id": "kitimat", "name": "Kitimat", "lat": 54.0536, "lon": -128.6336,
         "elevation_m": 98, "status": "stage1"},
        {"id": "terrace", "name": "Terrace", "lat": 54.52167, "lon": -128.6075,
         "elevation_m": 81, "status": "catalogue",
         "truth": {"network": "ECCC", "climate_id": "1068134", "station": "Terrace A"}},
        {"id": "dormant", "name": "Dormant", "lat": 54.0, "lon": -128.0,
         "elevation_m": 10, "status": "later"},
    ]
    (cfg / "places.json").write_text(json.dumps({"places": places}))
    (cfg / "catalogue-archive.json").write_text(json.dumps({
        "terrace": {"start": "2024-01-01", "point": [54.52167, -128.6075, 81]}
    }))

    store = tmp_path / "data" / "store"
    pub = tmp_path / "public"
    pub.mkdir()
    for pid in ("kitimat", "terrace"):
        (pub / f"{pid}.json").write_text(json.dumps({
            "issue_date": "2026-06-21",
            "days": [
                {"day": 1, "date": "2026-06-22", "condition": "cloudy", "sky_breaks": True},
                {"day": 2, "date": "2026-06-23", "condition": "cloudy"},
                {"day": 3, "date": "2026-06-24", "condition": "partly"},
                {"day": 4, "date": "2026-06-25", "condition": "cloudy", "sky_breaks": False},
            ],
        }))
    return cfg, store, pub


def test_sky_nightly_writes_replaces_sorts_and_handles_missing(tmp_path, monkeypatch, capsys):
    cfg, store, pub = _setup_workspace(tmp_path)
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    day = SUMMER_DAY
    prev_day = day - dt.timedelta(days=1)

    # Pre-seed duplicate and later-dated entries to test replacement and sorting.
    k_sky = store / "kitimat" / "sky"
    k_sky.mkdir(parents=True)
    (k_sky / "truth.jsonl").write_text(
        json.dumps({"date": "2026-06-22", "source": "goes", "cloud": 50.0}) + "\n"
        + json.dumps({"date": day.isoformat(), "source": "goes", "cloud": 99.9}) + "\n"
    )
    (k_sky / "issued.jsonl").write_text(
        json.dumps({"issue_date": "2026-06-21", "date": "2026-06-22", "lead": 1,
                    "condition": "clear", "sky_breaks": False}) + "\n"
    )

    calls = []

    def fake_read_hour(d, hour, pts, need_acm=True):
        calls.append((d, hour, [p["id"] for p in pts]))
        if hour == 16 and d == day:
            raise RuntimeError("transient S3 error")
        if hour == 17 and d == day:
            return {"time": f"{d.isoformat()}T{hour:02d}:00", "ACM_missing": True, "DSR_missing": True}
        return {
            "time": f"{d.isoformat()}T{hour:02d}:00",
            "ACM": {p["id"]: {"pct": 95.0 if hour != 18 else 80.0, "n": 20, "of": 25} for p in pts},
            "DSR": {p["id"]: {"wm2": 600.0 if hour == 18 else 100.0, "n": 10} for p in pts},
        }

    def fake_fetch_eccc(d):
        assert d == day
        features = []
        for target in (prev_day, day):
            for t in sky.local_day_times(TERRACE[0], TERRACE[1], target, 5.0, st.SYNOPTIC):
                features.append({"properties": {
                    "UTC_DATE": t.strftime("%Y-%m-%dT%H:%M:%S"),
                    "WEATHER_ENG_DESC": "Clear" if target == prev_day else "Cloudy",
                }})
        return features

    rc = sn.run(
        day=day, config_dir=cfg, store_dir=store, public_dir=pub,
        read_hour_fn=fake_read_hour, fetch_eccc_fn=fake_fetch_eccc, max_minutes=6.0, models=False,
    )
    assert rc == 0
    # One scan read serves all live places (not dormant).
    assert calls and all(set(pids) == {"kitimat", "terrace"} for _, _, pids in calls)

    k_truth = [json.loads(line) for line in (k_sky / "truth.jsonl").read_text().splitlines()]
    assert [r["date"] for r in k_truth] == [day.isoformat(), "2026-06-22"]
    row_k = k_truth[0]
    assert row_k["source"] == "goes"
    assert row_k["word"] == "breaks"
    assert row_k["cls"] == "cloudy"
    assert row_k["sun"] is True
    assert row_k["sun_dsr"] is True
    assert row_k["scans_missing"] == 2
    assert row_k["cloud"] == round(row_k["cloud"], 1)

    t_truth = [json.loads(line) for line in (store / "terrace" / "sky" / "truth.jsonl").read_text().splitlines()]
    keys = [(r["date"], r["source"]) for r in t_truth]
    assert keys == [
        (prev_day.isoformat(), "observer"),
        (day.isoformat(), "goes"),
        (day.isoformat(), "observer"),
    ]
    assert t_truth[0]["word"] == "sunny"
    assert t_truth[2]["word"] == "cloudy"

    k_issued = [json.loads(line) for line in (k_sky / "issued.jsonl").read_text().splitlines()]
    assert len(k_issued) == 3
    assert k_issued[0] == {
        "issue_date": "2026-06-21", "date": "2026-06-22", "lead": 1,
        "condition": "cloudy", "sky_breaks": True,
    }
    assert k_issued[1]["sky_breaks"] is False
    assert k_issued[2]["condition"] == "partly"

    out = capsys.readouterr().out
    assert "kitimat" in out and "terrace" in out
    assert "dormant" not in out


def test_sky_nightly_time_limit_stops_cleanly(tmp_path, monkeypatch):
    cfg, store, pub = _setup_workspace(tmp_path)
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    read_count = 0

    def fake_read_hour(d, hour, pts, need_acm=True):
        nonlocal read_count
        read_count += 1
        return {
            "time": f"{d.isoformat()}T{hour:02d}:00",
            "ACM": {p["id"]: {"pct": 50.0, "n": 20, "of": 25} for p in pts},
            "DSR": {p["id"]: {"wm2": 500.0, "n": 10} for p in pts},
        }

    # Simulate monotonic clock jumping past max_minutes after 3 scans.
    t_vals = iter([0.0, 0.0, 10.0, 20.0, 400.0, 400.0])

    def fake_clock():
        return next(t_vals, 400.0)

    rc = sn.run(
        day=SUMMER_DAY, config_dir=cfg, store_dir=store, public_dir=pub,
        read_hour_fn=fake_read_hour, fetch_eccc_fn=lambda d: [],
        max_minutes=6.0, clock=fake_clock, models=False,
    )
    assert rc == 0
    assert read_count == 3
    k_truth = [json.loads(line) for line in (store / "kitimat" / "sky" / "truth.jsonl").read_text().splitlines()]
    assert len(k_truth) == 1
    assert k_truth[0]["hours"] == 3
    assert k_truth[0]["scans_missing"] > 0


def test_sky_nightly_eccc_failure_and_bad_config(tmp_path, monkeypatch):
    cfg, store, pub = _setup_workspace(tmp_path)
    monkeypatch.setenv("PLACE_CATALOGUE", "1")

    def boom_eccc(d):
        raise ConnectionError("ECCC down")

    rc = sn.run(
        day=SUMMER_DAY, config_dir=cfg, store_dir=store, public_dir=pub,
        read_hour_fn=lambda d, h, pts, need_acm=True: {
            "time": f"{d.isoformat()}T{h:02d}:00",
            "ACM": {p["id"]: {"pct": 10.0, "n": 20, "of": 25} for p in pts},
            "DSR": {},
        },
        fetch_eccc_fn=boom_eccc, models=False,
    )
    assert rc == 0
    assert (store / "terrace" / "sky" / "truth.jsonl").exists()

    # Bad config must exit non-zero.
    assert sn.run(day=SUMMER_DAY, config_dir=tmp_path / "missing_cfg", store_dir=store, public_dir=pub) != 0
