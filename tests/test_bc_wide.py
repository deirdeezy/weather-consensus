import datetime as dt
import gzip
import importlib.util
import json
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "bc_wide", Path(__file__).parents[1] / "backend/scripts/bc_wide.py"
)
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)


def test_station_group_boundaries():
    # North: latitude >= 54.0 (even if west of -122 and low elevation)
    assert bw.station_group(54.0, -130.0, 10.0) == "north"
    assert bw.station_group(56.2, -120.5, 650.0) == "north"
    # Coast: lat < 54.0, lon < -122.0, elevation <= 250.0
    assert bw.station_group(49.2, -123.1, 250.0) == "coast"
    assert bw.station_group(53.99, -122.01, 0.0) == "coast"
    # Inland: lat < 54.0, and either lon >= -122.0 or elevation > 250.0 or None
    assert bw.station_group(49.2, -122.0, 100.0) == "inland"
    assert bw.station_group(49.2, -123.1, 250.1) == "inland"
    assert bw.station_group(50.0, -119.5, 350.0) == "inland"
    assert bw.station_group(49.2, -123.1, None) == "inland"


def test_haversine_and_nearest_other():
    stations = [
        {"id": "A", "name": "Alpha", "lat": 49.0, "lon": -123.0, "elevation_m": 10.0},
        {"id": "B", "name": "Beta", "lat": 49.05, "lon": -123.0, "elevation_m": 110.0},
        {"id": "C", "name": "Gamma", "lat": 51.0, "lon": -120.0, "elevation_m": 500.0},
    ]
    d_ab = bw.haversine_km(49.0, -123.0, 49.05, -123.0)
    assert 5.0 < d_ab < 6.0
    near = bw.nearest_other_stations(stations)
    assert near["A"]["donor_id"] == "B"
    assert near["B"]["donor_id"] == "A"
    assert near["A"]["height_diff_m"] == pytest.approx(100.0)
    assert near["C"]["donor_id"] == "B"
    assert bw.distance_bin(5.5) == "under 10 km"
    assert bw.distance_bin(10.0) == "10 to 25 km"
    assert bw.distance_bin(25.0) == "25 to 50 km"
    assert bw.distance_bin(50.0) == "over 50 km"


def test_fetch_truth_skips_saved_limits_concurrency_and_paginates(tmp_path):
    truth_dir = tmp_path / "truth"
    truth_dir.mkdir()
    # Pre-save station S0 so it is skipped
    (truth_dir / "S0.json").write_text(json.dumps({"type": "FeatureCollection", "features": []}))

    stations = [
        {"id": f"S{i}", "name": f"St {i}", "lat": 49.0, "lon": -123.0, "elevation_m": 50.0}
        for i in range(9)
    ]

    active = 0
    max_seen = 0
    lock = threading.Lock()
    urls_called = []

    def fake_fetch(url):
        nonlocal active, max_seen
        with lock:
            active += 1
            max_seen = max(max_seen, active)
            urls_called.append(url)
        time.sleep(0.02)
        try:
            if "page=2" in url:
                return {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "properties": {
                                "LOCAL_DATE": "2026-09-16 00:00:00",
                                "MAX_TEMPERATURE": 16.0,
                                "MIN_TEMPERATURE": 6.0,
                                "TOTAL_PRECIPITATION": 0.0,
                            }
                        }
                    ],
                }
            links = [{"rel": "next", "href": url + "&page=2"}] if "CLIMATE_IDENTIFIER=S1" in url else []
            return {
                "type": "FeatureCollection",
                "features": [
                    {
                        "properties": {
                            "LOCAL_DATE": "2026-09-15 00:00:00",
                            "MAX_TEMPERATURE": 15.0,
                            "MIN_TEMPERATURE": 5.0,
                            "TOTAL_PRECIPITATION": 1.2,
                        }
                    }
                ],
                "links": links,
            }
        finally:
            with lock:
                active -= 1

    res = bw.fetch_truth(stations, truth_dir=truth_dir, fetch=fake_fetch, max_workers=8)
    assert res == {"saved": 8, "skipped": 1, "errors": 0}
    assert max_seen <= bw.MAX_WORKERS
    assert not any("CLIMATE_IDENTIFIER=S0" in u for u in urls_called)
    assert all("datetime=2026-09-15%2F2026-12-18" in u and "limit=1000" in u for u in urls_called)

    # S1 paginated across 2 pages and parses with wxc.eccc.parse_daily
    obs_s1 = bw.load_truth_station(truth_dir / "S1.json")
    assert len(obs_s1) == 2
    assert obs_s1.loc[dt.date(2026, 9, 15), "tmax"] == pytest.approx(15.0)
    assert obs_s1.loc[dt.date(2026, 9, 16), "tmin"] == pytest.approx(6.0)

    # Empty FeatureCollection parses cleanly to empty DataFrame
    obs_s0 = bw.load_truth_station(truth_dir / "S0.json")
    assert obs_s0.empty


def test_fetch_truth_stops_on_repeated_errors(tmp_path):
    stations = [
        {"id": f"E{i}", "name": f"Err {i}", "lat": 49.0, "lon": -123.0, "elevation_m": 10.0}
        for i in range(12)
    ]
    calls = []

    def failing_fetch(url):
        calls.append(url)
        raise OSError("boom")

    with pytest.raises(SystemExit, match="Stopped after"):
        bw.fetch_truth(stations, truth_dir=tmp_path, fetch=failing_fetch, max_workers=2, max_errors=3)
    assert len(calls) < len(stations)


def test_http_get_sets_user_agent(monkeypatch):
    seen_headers = {}

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"ok": true}'

    def fake_urlopen(req, timeout=None):
        seen_headers.update(dict(req.header_items()))
        return FakeResp()

    monkeypatch.setattr(bw.urllib.request, "urlopen", fake_urlopen)
    out = bw.http_get("https://api.weather.gc.ca/collections/climate-daily/items", tries=1)
    assert out == {"ok": True}
    assert seen_headers.get("User-agent") == "weather-research"


def _write_gz(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(payload, fh)


def _hourly_run_payload(run_date: dt.date, model: str, n_hours: int, station_temps: dict[str, list]):
    start = pd.Timestamp(run_date)
    times = [(start + pd.Timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(n_hours)]
    points = {sid: {"temperature_2m": vals} for sid, vals in station_temps.items()}
    return {"run": f"{run_date.isoformat()}T00:00", "model": model, "time": times, "points": points}


def test_load_archive_climate_day_22_of_24_and_missing_files(tmp_path):
    run_date = dt.date(2026, 9, 18)
    # 54 hours: 00..05 (6h -> Sep 17), 06..29 (24h -> Sep 18 lead 0), 30..53 (24h -> Sep 19 lead 1)
    # Drop 3 hours in Sep 19 (21 valid hours < 22 -> should be NaN for S1, kept for S2)
    t_s1 = [10.0] * 54
    t_s1[30] = None
    t_s1[31] = None
    t_s1[32] = None
    t_s2 = [10.0] * 54
    t_s2[35] = 22.5  # high on Sep 19 (lead 1)
    t_s2[40] = 4.5   # low on Sep 19 (lead 1)

    _write_gz(
        tmp_path / "m_a" / "2026-09-18.json.gz",
        _hourly_run_payload(run_date, "m_a", 54, {"S1": t_s1, "S2": t_s2}),
    )
    # m_b file is intentionally missing
    daily, stats = bw.load_archive(
        tmp_path,
        ["S1", "S2"],
        models=["m_a", "m_b"],
        run_start=run_date,
        run_end=run_date,
    )
    assert stats["expected_files"] == 2
    assert stats["read_files"] == 1
    assert stats["missing_files"] == 1
    assert stats["missing_by_model"] == {"m_b": 1}

    target = dt.date(2026, 9, 19)
    assert target not in daily["S1"]["tmax"][1]
    assert daily["S2"]["tmax"][1][target]["m_a"] == pytest.approx(22.5)
    assert daily["S2"]["tmin"][1][target]["m_a"] == pytest.approx(4.5)


def test_gapless_calendar_index_and_scoring_no_leakage():
    models = ["m_a", "m_b", "m_c"]
    dates = pd.date_range("2026-09-18", periods=75, freq="D").date
    rng = np.random.default_rng(42)
    true_high = 15.0 + 3.0 * np.sin(np.arange(len(dates)) / 7.0)
    true_low = 5.0 + 2.0 * np.cos(np.arange(len(dates)) / 7.0)
    obs = pd.DataFrame({"tmax": true_high, "tmin": true_low, "pcp": 0.0}, index=dates)

    # Create daily forecast dict with a calendar gap (skip one date in lead_map)
    daily = {"S1": {"tmax": {L: {} for L in bw.ALL_LEADS}, "tmin": {L: {} for L in bw.ALL_LEADS}}}
    biases = {"m_a": 2.5, "m_b": -1.5, "m_c": 4.0}
    noises = {"m_a": 0.2, "m_b": 0.5, "m_c": 1.2}
    for i, d in enumerate(dates):
        if i == 15:
            continue  # gap in forecast dates
        for lead in (1, 2):
            daily["S1"]["tmax"][lead][d] = {
                m: float(true_high[i] + biases[m] + rng.normal(0, noises[m])) for m in models
            }
            daily["S1"]["tmin"][lead][d] = {
                m: float(true_low[i] + biases[m] + rng.normal(0, noises[m])) for m in models
            }

    # Verify build_lead_frame has no gaps in calendar index
    idx = bw._date_index_for_lead(daily["S1"]["tmax"][1], obs)
    assert len(idx) == len(dates)
    assert (pd.Series(idx).diff().dropna() == dt.timedelta(days=1)).all()
    F = bw.build_lead_frame(daily["S1"]["tmax"][1], models, idx)
    assert F.loc[dates[15]].isna().all()

    stations = [{"id": "S1", "name": "One", "lat": 49.0, "lon": -123.0, "elevation_m": 20.0}]
    rows1, _, meta1 = bw.score_stations(
        stations, daily, {"S1": obs}, models=models, leads=(1, 2), min_station_days=60
    )
    assert meta1["included_stations"] == 1
    assert not rows1.empty

    # Verify weighted matches temperature_consensus exactly and plain is raw mean
    tc = bw.cs.temperature_consensus(F, obs["tmax"].reindex(idx), 1)
    h1 = rows1[(rows1["var"] == "high") & (rows1["lead"] == 1)].set_index(
        pd.to_datetime(rows1.loc[(rows1["var"] == "high") & (rows1["lead"] == 1), "date"]).dt.date
    )
    for d, r in h1.iterrows():
        assert r["weighted"] == pytest.approx(tc.loc[d, "consensus"])
        assert r["plain"] == pytest.approx(F.loc[d].mean())

    # No future data leakage: mutating obs on and after cutoff leaves earlier scored rows unchanged
    cutoff = pd.Timestamp(dates[55])
    obs_mut = obs.copy()
    obs_mut.loc[obs_mut.index >= cutoff.date(), ["tmax", "tmin"]] = 99.0
    rows2, _, _ = bw.score_stations(
        stations, daily, {"S1": obs_mut}, models=models, leads=(1, 2), min_station_days=60
    )
    pd.testing.assert_frame_equal(
        rows1[rows1["date"] < cutoff].reset_index(drop=True),
        rows2[rows2["date"] < cutoff].reset_index(drop=True),
    )

    # Station with < 60 overlap days is excluded and counted
    short_obs = obs.iloc[:40].copy()
    rows_short, _, meta_short = bw.score_stations(
        stations, daily, {"S1": short_obs}, models=models, leads=(1, 2), min_station_days=60
    )
    assert rows_short.empty
    assert meta_short["included_stations"] == 0
    assert meta_short["excluded_stations"] == 1


def test_borrowing_applies_donor_bias_and_weights():
    models = ["m_a", "m_b", "m_c"]
    dates = pd.date_range("2026-09-18", periods=70, freq="D").date
    rng = np.random.default_rng(11)
    obs_a = pd.DataFrame({"tmax": 10.0 + np.zeros(len(dates)), "tmin": 2.0 + np.zeros(len(dates)), "pcp": 0.0}, index=dates)
    obs_b = pd.DataFrame({"tmax": 10.0 + np.zeros(len(dates)), "tmin": 2.0 + np.zeros(len(dates)), "pcp": 0.0}, index=dates)

    # Station A has +2 bias across models; Station B has -2 bias across models.
    daily = {
        sid: {"tmax": {L: {} for L in bw.ALL_LEADS}, "tmin": {L: {} for L in bw.ALL_LEADS}}
        for sid in ("A", "B")
    }
    for i, d in enumerate(dates):
        for lead in (1,):
            daily["A"]["tmax"][lead][d] = {m: float(12.0 + rng.normal(0, 0.1)) for m in models}
            daily["A"]["tmin"][lead][d] = {m: float(4.0 + rng.normal(0, 0.1)) for m in models}
            daily["B"]["tmax"][lead][d] = {m: float(8.0 + rng.normal(0, 0.1)) for m in models}
            daily["B"]["tmin"][lead][d] = {m: float(0.0 + rng.normal(0, 0.1)) for m in models}

    stations = [
        {"id": "A", "name": "Alpha", "lat": 49.0, "lon": -123.0, "elevation_m": 10.0},
        {"id": "B", "name": "Beta", "lat": 49.05, "lon": -123.0, "elevation_m": 60.0},
    ]
    _, borrow_df, _ = bw.score_stations(
        stations, daily, {"A": obs_a, "B": obs_b}, models=models, leads=(1,), min_station_days=60
    )
    ba = borrow_df[(borrow_df["station_id"] == "A") & (borrow_df["var"] == "high")]
    assert not ba.empty
    assert (ba["donor_id"] == "B").all()
    # Recipient A raw is ~12, donor B bias is ~-2, so borrowed = 12 - (-2) = ~14 (whereas own weighted ~10)
    assert ba["weighted"].mean() == pytest.approx(10.0, abs=0.2)
    assert ba["borrowed"].mean() == pytest.approx(14.0, abs=0.2)


def _synthetic_scored_frame(n_stations=20, n_days=28, leads=(1, 2, 3, 4, 5)):
    records = []
    dates = pd.date_range("2026-11-01", periods=n_days, freq="D")
    for s in range(n_stations):
        grp = ("coast", "inland", "north")[s % 3]
        for var_name in ("high", "low"):
            for d in dates:
                for lead in leads:
                    obs = 10.0 if var_name == "high" else 2.0
                    records.append((
                        f"S{s:02d}", f"Station {s:02d}", grp, 50.0 + 20.0 * s,
                        var_name, d, lead, obs, obs + 2.0, obs + 1.2, obs + 1.0,
                    ))
    return pd.DataFrame(records, columns=bw.ROW_COLS)


def test_marks_pass_and_each_mark_failing_alone():
    base = _synthetic_scored_frame()
    res = bw.evaluate_marks(base)
    assert res["verdict"] == "PASS"
    assert res["highs"]["verdict"] == "PASS"
    assert res["lows"]["verdict"] == "PASS"

    # Mark 1 fails alone on highs: only 5% lower (needs >= 10%)
    df1 = base.copy()
    df1.loc[df1["var"] == "high", "weighted"] = df1.loc[df1["var"] == "high", "obs"] + 1.90
    r1 = bw.evaluate_marks(df1)
    assert r1["verdict"] == "FAIL"
    assert r1["lows"]["verdict"] == "PASS"
    assert [m["pass"] for m in r1["highs"]["marks"]] == [False, True, True, True]

    # Mark 2 fails alone on highs: only 14/20 stations better (< 75%), while pooled stays > 10% lower
    df2 = base.copy()
    bad_stations = [f"S{s:02d}" for s in range(6)]
    mask_h = df2["var"] == "high"
    df2.loc[mask_h & df2["station_id"].isin(bad_stations), "weighted"] = (
        df2.loc[mask_h & df2["station_id"].isin(bad_stations), "obs"] + 2.15  # +7.5% worse (< 10%)
    )
    df2.loc[mask_h & ~df2["station_id"].isin(bad_stations), "weighted"] = (
        df2.loc[mask_h & ~df2["station_id"].isin(bad_stations), "obs"] + 0.50
    )
    r2 = bw.evaluate_marks(df2)
    assert r2["verdict"] == "FAIL"
    assert [m["pass"] for m in r2["highs"]["marks"]] == [True, False, True, True]

    # Mark 3 fails alone on lows: 2 of 20 stations (10% > 5%) are > 10% worse
    df3 = base.copy()
    mask_l = (df3["var"] == "low") & df3["station_id"].isin(["S00", "S01"])
    df3.loc[mask_l, "weighted"] = df3.loc[mask_l, "obs"] + 2.30  # +15% worse
    r3 = bw.evaluate_marks(df3)
    assert r3["verdict"] == "FAIL"
    assert r3["highs"]["verdict"] == "PASS"
    assert [m["pass"] for m in r3["lows"]["marks"]] == [True, True, False, True]

    # Mark 4 fails alone on lows: lead 5 slightly worse than Plain
    df4 = base.copy()
    mask_l5 = (df4["var"] == "low") & (df4["lead"] == 5)
    df4.loc[mask_l5, "weighted"] = df4.loc[mask_l5, "obs"] + 2.05
    r4 = bw.evaluate_marks(df4)
    assert r4["verdict"] == "FAIL"
    assert [m["pass"] for m in r4["lows"]["marks"]] == [True, True, True, False]


def test_block_bootstrap_repeatable():
    df = _synthetic_scored_frame(n_stations=5, n_days=28, leads=(1, 2))
    highs = df[df["var"] == "high"].copy()
    rng = np.random.default_rng(9)
    highs["weighted"] = highs["obs"] + rng.uniform(0.5, 1.5, size=len(highs))
    ci1 = bw.interval(highs)
    ci2 = bw.interval(highs)
    np.testing.assert_array_equal(ci1, ci2)
    assert ci1[0] < ci1[1] < 0
    b = bw.blocks(highs)
    assert b.nunique() == 4
    assert b.groupby(highs["date"]).nunique().max() == 1


def test_run_fresh_end_to_end_and_opened_guard(tmp_path, monkeypatch):
    out_dir = tmp_path / "docs"
    cache_dir = tmp_path / "cache"
    truth_dir = cache_dir / "truth"
    archive_dir = tmp_path / "archive"
    out_dir.mkdir(parents=True)
    truth_dir.mkdir(parents=True)

    reg_file = out_dir / "PREREGISTRATION.md"
    reg_file.write_text("fixed registration")

    monkeypatch.setattr(bw, "OUT", out_dir)
    monkeypatch.setattr(bw, "REG", reg_file)
    monkeypatch.setattr(bw, "RESULT", out_dir / "results.md")
    monkeypatch.setattr(bw, "STATE", out_dir / "verdict.json")
    monkeypatch.setattr(bw, "CACHE", cache_dir)
    monkeypatch.setattr(bw, "TRUTH_DIR", truth_dir)

    stations_list = [
        {"id": "101", "name": "Coast Stn", "lat": 49.2, "lon": -123.1, "elevation_m": 20.0},
        {"id": "102", "name": "Inland Stn", "lat": 50.0, "lon": -119.5, "elevation_m": 350.0},
        {"id": "103", "name": "North Stn", "lat": 55.0, "lon": -127.0, "elevation_m": 150.0},
    ]
    stations_path = tmp_path / "stations.json"
    stations_path.write_text(json.dumps({"stations": stations_list}))

    # Build a small 45-day synthetic archive (3 models, 2 leads worth of hours = 78h)
    models = ["m_a", "m_b", "m_c"]
    run_start = dt.date(2026, 9, 18)
    n_runs = 45
    run_end = run_start + dt.timedelta(days=n_runs - 1)
    rng = np.random.default_rng(7)

    # Write truth for 101 and 102 (48 days) and short truth for 103 (5 days -> excluded)
    truth_dates = [run_start + dt.timedelta(days=i) for i in range(n_runs + 5)]
    for st in stations_list:
        td = truth_dates if st["id"] != "103" else truth_dates[:5]
        feats = [
            {
                "properties": {
                    "LOCAL_DATE": f"{d.isoformat()} 00:00:00",
                    "MAX_TEMPERATURE": 14.0 + (i % 5),
                    "MIN_TEMPERATURE": 4.0 + (i % 4),
                    "TOTAL_PRECIPITATION": 0.0,
                }
            }
            for i, d in enumerate(td)
        ]
        (truth_dir / f"{st['id']}.json").write_text(
            json.dumps({"type": "FeatureCollection", "features": feats})
        )

    biases = {"m_a": 2.5, "m_b": -1.5, "m_c": 3.5}
    for offset in range(n_runs):
        rdate = run_start + dt.timedelta(days=offset)
        for model in models:
            if model == "m_c" and offset == 3:
                continue  # missing archive file
            # 78 hours covers lead 0, lead 1, lead 2 (each 24h in 06..06 UTC)
            st_temps = {}
            for st in stations_list:
                vals = []
                for h in range(78):
                    ts = pd.Timestamp(rdate) + pd.Timedelta(hours=h)
                    cday = (ts - pd.Timedelta(hours=6)).date()
                    day_idx = max(0, (cday - run_start).days)
                    high = 14.0 + (day_idx % 5)
                    low = 4.0 + (day_idx % 4)
                    # Put high at 18 UTC and low at 10 UTC
                    base_t = high if ts.hour == 18 else (low if ts.hour == 10 else (high + low) / 2.0)
                    vals.append(float(base_t + biases[model] + rng.normal(0, 0.15)))
                st_temps[st["id"]] = vals
            _write_gz(
                archive_dir / model / f"{rdate.isoformat()}.json.gz",
                _hourly_run_payload(rdate, model, 78, st_temps),
            )

    res = bw.run_fresh(
        archive_dir,
        stations_path,
        again=False,
        truth_dir=truth_dir,
        models=models,
        run_start=run_start,
        run_end=run_end,
        min_station_days=30,
    )
    assert res["verdict"] in ("PASS", "FAIL")
    assert (cache_dir / "fresh.csv").exists()
    assert (cache_dir / "borrowing.csv").exists()
    assert (cache_dir / "opened").exists()
    assert (out_dir / "verdict.json").exists()
    assert (out_dir / "results.md").exists()

    verdict_json = json.loads((out_dir / "verdict.json").read_text())
    assert verdict_json["archive"]["missing_files"] == 1
    assert verdict_json["stations"]["included_stations"] == 2
    assert verdict_json["stations"]["excluded_stations"] == 1

    md = (out_dir / "results.md").read_text()
    assert md.startswith("# Verdict: ")
    assert "## Pass marks: highs" in md
    assert "## Pass marks: lows" in md
    assert "## Report only: methods pooled (leads 1 to 5)" in md
    assert "## Report only: coast, inland and north groups (leads 1 to 5)" in md
    assert "## Report only: highs within 2.0 C (3.6 F)" in md
    assert "## Report only: scored days before Weighted beats Plain (leads 1 to 5)" in md
    assert "## Report only: borrowing from nearest other station (leads 1 to 5)" in md
    assert "## Report only: each station, highs (leads 1 to 5)" in md
    assert "## Report only: each station, lows (leads 1 to 5)" in md
    assert "## Limits" in md
    assert "\u2014" not in md
    assert all("--" not in line for line in md.splitlines() if not line.startswith(":---"))
    assert "blend" not in md.lower()

    # Refuses second run without --again
    with pytest.raises(SystemExit, match="Fresh already opened"):
        bw.run_fresh(
            archive_dir,
            stations_path,
            again=False,
            truth_dir=truth_dir,
            models=models,
            run_start=run_start,
            run_end=run_end,
            min_station_days=30,
        )

    # Allows rerun with --again
    bw.run_fresh(
        archive_dir,
        stations_path,
        again=True,
        truth_dir=truth_dir,
        models=models,
        run_start=run_start,
        run_end=run_end,
        min_station_days=30,
    )
