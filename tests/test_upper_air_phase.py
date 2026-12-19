import gzip
import importlib.util
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
import pytest

_SPEC = importlib.util.spec_from_file_location(
    "upper_air_phase",
    Path(__file__).resolve().parents[1] / "backend/scripts/upper_air_phase.py",
)
uap = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(uap)


# --- Weather word parsing -----------------------------------------------------


@pytest.mark.parametrize("raw, expected_phase, expected_cat", [
    ("Rain", "rain", "rain"),
    ("Rain Showers", "rain", "rain"),
    ("Drizzle", "rain", "rain"),
    ("Rain,Fog", "rain", "rain"),
    ("Snow", "snow", "snow"),
    ("Snow Showers", "snow", "snow"),
    ("Snow Grains", "snow", "snow"),
    ("Snow Flurries", "snow", "snow"),
    ("Flurries", "snow", "snow"),
    ("Rain,Snow", None, "mixed"),
    ("Freezing Rain", None, "freezing"),
    ("Freezing Drizzle", None, "freezing"),
    ("Ice Pellets", None, "ice_pellets"),
    ("Fog", None, "other"),
    ("NA", None, "na"),
    ("", None, "missing"),
    (None, None, "missing"),
])
def test_parse_weather_word(raw, expected_phase, expected_cat):
    phase_val, cat = uap.parse_weather_word(raw)
    assert phase_val == expected_phase
    assert cat == expected_cat


# --- Day-ahead split at hours 29, 30, 53 and 54 -------------------------------


def test_day_ahead_split_boundaries():
    assert uap.day_ahead_of(5) is None
    assert uap.day_ahead_of(6) == 1
    assert uap.day_ahead_of(29) == 1
    assert uap.day_ahead_of(30) == 2
    assert uap.day_ahead_of(53) == 2
    assert uap.day_ahead_of(54) == 3
    assert uap.day_ahead_of(77) == 3
    assert uap.day_ahead_of(78) is None

    # Verify exact run date mapping across the 29/30 and 53/54 hour transitions
    t_05 = datetime(2026, 10, 2, 5, 0, tzinfo=timezone.utc)
    t_06 = datetime(2026, 10, 2, 6, 0, tzinfo=timezone.utc)
    assert uap.run_for_valid_hour(t_05, 1) == (date(2026, 10, 1), 29)
    assert uap.run_for_valid_hour(t_06, 1) == (date(2026, 10, 2), 6)
    assert uap.run_for_valid_hour(t_06, 2) == (date(2026, 10, 1), 30)
    assert uap.run_for_valid_hour(t_05, 2) == (date(2026, 9, 30), 53)
    assert uap.run_for_valid_hour(t_06, 3) == (date(2026, 9, 30), 54)
    assert uap.run_for_valid_hour(t_05, 3) == (date(2026, 9, 29), 77)


# --- Challenger U(a, b) in both directions ------------------------------------


def test_challenger_both_directions_and_never():
    # Warm aloft: snow or mixed -> rain when W >= a
    assert uap.challenger_word("snow", 1.0, 1.0, -3.0) == "rain"
    assert uap.challenger_word("mixed", 1.5, 1.0, -3.0) == "rain"
    assert uap.challenger_word("snow", 0.99, 1.0, -3.0) == "snow"
    assert uap.challenger_word("mixed", 0.99, 1.0, -3.0) == "mixed"

    # Cold aloft: rain or mixed -> snow when W <= b
    assert uap.challenger_word("rain", -3.0, 1.0, -3.0) == "snow"
    assert uap.challenger_word("mixed", -3.5, 1.0, -3.0) == "snow"
    assert uap.challenger_word("rain", -2.99, 1.0, -3.0) == "rain"
    assert uap.challenger_word("mixed", -2.99, 1.0, -3.0) == "mixed"

    # b = None ("never"): never flips rain or mixed to snow
    assert uap.challenger_word("rain", -15.0, 1.0, None) == "rain"
    assert uap.challenger_word("mixed", -15.0, 1.0, None) == "mixed"
    assert uap.challenger_word("snow", 1.0, 1.0, None) == "rain"


# --- Tie rule and candidate selection -----------------------------------------


def test_tie_rule_larger_a_then_lower_b():
    # Construct rows where ALL 16 candidates achieve the exact same score above P:
    # - 1 rain row where P="snow" and W=+3.0 (>= all a in {0.5,1.0,1.5,2.0}) -> flipped to rain by every candidate
    # - 1 snow row where P="snow" and W=-1.0 (not <= any b in {-4,-3,-2}) -> kept snow by every candidate
    df = pd.DataFrame([
        {"truth": "rain", "p_word": "snow", "w925": 3.0},
        {"truth": "snow", "p_word": "snow", "w925": -1.0},
    ])
    chosen, base, cands = uap.choose_candidate(df)
    assert len(cands) == 16
    assert base["score"] == pytest.approx(50.0)
    # Every candidate gets 100.0; tie-breaker: largest a (2.0), then lowest b (never = -inf)
    assert chosen == "U(2,never)"

    # Now make b=-4,-3,-2 all beat b=never (by adding a snow row where P="rain", W=-5.0)
    # while a=0.5..2.0 still all tie at W=+3.0.
    df2 = pd.DataFrame([
        {"truth": "rain", "p_word": "snow", "w925": 3.0},
        {"truth": "snow", "p_word": "rain", "w925": -5.0},
    ])
    chosen2, _, _ = uap.choose_candidate(df2)
    # U(a, -4), U(a, -3), U(a, -2) all score 100; largest a (2.0), lowest finite b (-4) wins
    assert chosen2 == "U(2,-4)"


def test_choose_candidate_none_beats_p_returns_none():
    # P is already 100% right everywhere; no candidate can beat P
    df = pd.DataFrame([
        {"truth": "rain", "p_word": "rain", "w925": 0.0},
        {"truth": "snow", "p_word": "snow", "w925": 0.0},
    ])
    chosen, _, cands = uap.choose_candidate(df)
    assert chosen is None
    assert all(not info["qualifies"] for info in cands.values())


# --- 5-model minimum ----------------------------------------------------------


def _write_gz(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(doc).encode(), mtime=0))


def test_five_model_minimum(tmp_path):
    truth_dir = tmp_path / "truth"
    models_dir = tmp_path / "models"
    truth_dir.mkdir()
    models_dir.mkdir()

    cid = "1068134"
    meta = {cid: {"id": cid, "name": "Terrace", "group": "development",
                  "lat": 54.47, "lon": -128.58, "elevation_m": 217.0, "over_500m": False}}
    (truth_dir / "stations.json").write_text(json.dumps(meta))
    # Two valid near-freezing rain hours on 2026-10-02: 06:00Z and 07:00Z
    truth_doc = {
        "features": [
            {"properties": {"UTC_DATE": "2026-10-02T06:00:00Z", "TEMP": 0.5, "WEATHER_ENG_DESC": "Rain"}},
            {"properties": {"UTC_DATE": "2026-10-02T07:00:00Z", "TEMP": 0.5, "WEATHER_ENG_DESC": "Rain"}},
        ]
    }
    (truth_dir / f"{cid}.json").write_text(json.dumps(truth_doc))

    models = [f"m{i}" for i in range(5)]
    axis = [f"2026-10-02T{h:02d}:00" for h in range(24)]
    for idx, m in enumerate(models):
        t925 = [2.0] * 24
        if idx == 4:
            # Drop 925 hPa on 07:00Z for the 5th model -> only 4 models have t925 at 07:00Z
            t925[7] = None
        doc = {
            "run": "2026-10-02T00:00",
            "model": m,
            "time": axis,
            "points": {
                cid: {
                    "temperature_2m": [0.0] * 24,
                    "relative_humidity_2m": [95.0] * 24,
                    "temperature_925hPa": t925,
                    "precipitation": [1.0] * 24,
                }
            },
        }
        _write_gz(models_dir / m / "2026-10-02.json.gz", doc)

    df, _ = uap.build_rows([cid], meta, truth_dir, models_dir, models)
    # Only 06:00Z (day 1, lead_h=6) has >= 5 models for all 4 variables; 07:00Z has only 4 for t925
    assert len(df) == 1
    assert df.iloc[0]["utc_time"] == "2026-10-02T06:00Z"
    assert df.iloc[0]["day"] == 1
    assert df.iloc[0]["lead_h"] == 6
    assert df.iloc[0]["n_models_t925"] == 5


# --- Fresh pass marks: TOO LITTLE DATA and each mark failing alone ------------


def _base_fresh_frame(n_stations=6, n_dates=18, days=(1, 2, 3)):
    """Build a synthetic fresh DataFrame where U(1.0, -3.0) passes ALL marks 0 to 5.

    Per station, date, day:
    - 1 rain row: P="snow", W=+2.0 -> U="rain" (P wrong 0, U right 1; changed to right)
    - 1 snow row: P="snow", W=-1.0 -> U="snow" (P right 1, U right 1; unchanged)
    Total: 6 * 18 * 3 = 324 rain rows and 324 snow rows (54 each per station >= 20).
    P score = 50.0, U score = 100.0 (+50.0 pts), rain +100, snow 0, precision 1.0.
    """
    rows = []
    start = date(2026, 10, 1)
    for s in range(n_stations):
        cid = f"st{s}"
        for d_off in range(n_dates):
            d = start + timedelta(days=d_off * 2)
            for day in days:
                # Rain row (hour 06)
                rows.append({
                    "station": cid,
                    "station_name": f"Station {s}",
                    "utc_time": f"{d.isoformat()}T06:00Z",
                    "date": d.isoformat(),
                    "day": day,
                    "lead_h": 6 + (day - 1) * 24,
                    "truth": "rain",
                    "obs_temp": 0.5,
                    "t2m": 0.0,
                    "rh2m": 95.0,
                    "tw": -0.2,
                    "w925": 2.0,
                    "precip": 1.0,
                    "p_word": "snow",
                })
                # Snow row (hour 12)
                rows.append({
                    "station": cid,
                    "station_name": f"Station {s}",
                    "utc_time": f"{d.isoformat()}T12:00Z",
                    "date": d.isoformat(),
                    "day": day,
                    "lead_h": 12 + (day - 1) * 24,
                    "truth": "snow",
                    "obs_temp": 0.0,
                    "t2m": -0.5,
                    "rh2m": 95.0,
                    "tw": -0.7,
                    "w925": -1.0,
                    "precip": 1.0,
                    "p_word": "snow",
                })
    return pd.DataFrame(rows)


def _mark_map(res: dict) -> dict[int, bool]:
    return {m["number"]: m["pass"] for m in res["marks"]}


def test_all_marks_pass_on_base_fresh_frame():
    df = _base_fresh_frame()
    res = uap.evaluate_marks(df, a=1.0, b=-3.0)
    assert res["verdict"] == "PASS"
    assert _mark_map(res) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: True}


def test_mark_0_too_little_data():
    # Fewer than 150 rain/snow rows (6 stns * 8 dates * 3 days = 144 < 150)
    res_rows = uap.evaluate_marks(_base_fresh_frame(n_stations=6, n_dates=8), 1.0, -3.0)
    assert res_rows["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res_rows)[0]

    # Fewer than 6 stations (5 stns * 18 dates * 3 days = 270 >= 150, but only 5 stations)
    res_stns = uap.evaluate_marks(_base_fresh_frame(n_stations=5, n_dates=18), 1.0, -3.0)
    assert res_stns["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res_stns)[0]

    # Fewer than 15 dates (10 stns * 14 dates * 3 days = 420 >= 150, but only 14 dates)
    res_dates = uap.evaluate_marks(_base_fresh_frame(n_stations=10, n_dates=14), 1.0, -3.0)
    assert res_dates["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res_dates)[0]


def test_each_mark_1_to_5_failing_alone():
    # Mark 1 fails alone: score gain is +1.5 pts (< +3.0 needed), while all other marks pass
    df1 = _base_fresh_frame()
    # Make almost all rain rows already P="rain" so only 10 of 324 rain rows flip (gain = 10/324*50 = +1.54 pts)
    rain_idx = df1.index[df1["truth"] == "rain"]
    df1.loc[rain_idx[10:], "p_word"] = "rain"
    res1 = uap.evaluate_marks(df1, 1.0, -3.0)
    assert res1["verdict"] == "FAIL"
    assert _mark_map(res1) == {0: True, 1: False, 2: True, 3: True, 4: True, 5: True}

    # Mark 2 fails alone: snow share drops by > 2 pts while overall score gain is huge (+40+ pts)
    # and every station stays positive and precision stays >= 0.65.
    df2 = _base_fresh_frame()
    # Flip 2 snow rows per station (12 / 324 = -3.70 pts on snow) to wrong rain via W=+2.0
    for s in range(6):
        s_idx = df2.index[(df2["station"] == f"st{s}") & (df2["truth"] == "snow")][:2]
        df2.loc[s_idx, "w925"] = 2.0
    res2 = uap.evaluate_marks(df2, 1.0, -3.0)
    assert res2["verdict"] == "FAIL"
    assert _mark_map(res2) == {0: True, 1: True, 2: False, 3: True, 4: True, 5: True}

    # Mark 3 fails alone: day 3 score is slightly lower than P, while days 1 and 2 gain strongly,
    # snow drops <= 2 pts, no station loses > 5 pts, precision >= 0.65.
    df3 = _base_fresh_frame()
    # On day 3, make all rain rows already P="rain" (0 gain on day 3) and flip 1 snow row wrong on day 3
    d3_rain = df3.index[(df3["day"] == 3) & (df3["truth"] == "rain")]
    df3.loc[d3_rain, "p_word"] = "rain"
    d3_snow_one = df3.index[(df3["day"] == 3) & (df3["truth"] == "snow")][0]
    df3.loc[d3_snow_one, "w925"] = 2.0
    res3 = uap.evaluate_marks(df3, 1.0, -3.0)
    assert res3["verdict"] == "FAIL"
    assert _mark_map(res3) == {0: True, 1: True, 2: True, 3: False, 4: True, 5: True}

    # Mark 4 fails alone: station st5 loses > 5 pts while pooled snow share drops <= 2 pts
    # (6 snow rows flipped wrong at st5 = 6/54 * 50 = -5.56 pts at st5; 6/324 = -1.85 pts pooled snow).
    df4 = _base_fresh_frame()
    st5_rain = df4.index[(df4["station"] == "st5") & (df4["truth"] == "rain")]
    df4.loc[st5_rain, "p_word"] = "rain"  # st5 has 0 rain gain
    st5_snow = df4.index[(df4["station"] == "st5") & (df4["truth"] == "snow")][:6]
    df4.loc[st5_snow, "w925"] = 2.0       # st5 loses 6/54 * 50 = -5.56 pts
    res4 = uap.evaluate_marks(df4, 1.0, -3.0)
    assert res4["verdict"] == "FAIL"
    assert _mark_map(res4) == {0: True, 1: True, 2: True, 3: True, 4: False, 5: True}

    # Mark 5 fails alone: precision < 0.65, while score gain >= +3.0 pts via mixed->right flips
    # (since mixed is left out of Mark 5's count!).
    df5 = _base_fresh_frame()
    # Make all rain rows P="mixed" (half right -> full right: +25 pts gain, excluded from Mark 5)
    df5.loc[df5["truth"] == "rain", "p_word"] = "mixed"
    # Add 3 non-mixed changes: 1 right (rain P=snow -> rain) and 2 wrong (snow P=snow -> rain)
    # -> precision = 1/3 = 33.3% < 65%, snow drop = 2/324 = -0.62 pts (passes Mark 2 & 4).
    one_rain = df5.index[df5["truth"] == "rain"][0]
    df5.loc[one_rain, "p_word"] = "snow"
    two_snow = df5.index[df5["truth"] == "snow"][:2]
    df5.loc[two_snow, "w925"] = 2.0
    res5 = uap.evaluate_marks(df5, 1.0, -3.0)
    assert res5["verdict"] == "FAIL"
    assert _mark_map(res5) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: False}


# --- Isolation: --develop never reads a fresh station -------------------------


def test_develop_never_reads_fresh_station(tmp_path, monkeypatch):
    truth_dir = tmp_path / "truth"
    models_dir = tmp_path / "models"
    out_dir = tmp_path / "out"
    cache_dir = tmp_path / "cache"
    truth_dir.mkdir()
    models_dir.mkdir()

    # Put valid metadata for ALL dev and fresh stations
    meta = {}
    for cid, name in uap.DEV_STATIONS.items():
        meta[cid] = {"id": cid, "name": name, "group": "development",
                     "lat": 54.4, "lon": -128.6, "elevation_m": 100.0, "over_500m": False}
    for cid, name in uap.FRESH_STATIONS.items():
        meta[cid] = {"id": cid, "name": name, "group": "fresh",
                     "lat": 49.2, "lon": -123.1, "elevation_m": 50.0, "over_500m": False}
    (truth_dir / "stations.json").write_text(json.dumps(meta))

    # Write valid truth for dev stations only; write invalid JSON for fresh stations as a trap
    for cid in uap.DEV_STATIONS:
        (truth_dir / f"{cid}.json").write_text(json.dumps({
            "features": [
                {"properties": {"UTC_DATE": "2026-10-02T06:00:00Z", "TEMP": 0.5, "WEATHER_ENG_DESC": "Rain"}},
                {"properties": {"UTC_DATE": "2026-10-02T12:00:00Z", "TEMP": -0.2, "WEATHER_ENG_DESC": "Snow"}},
            ]
        }))
    for cid in uap.FRESH_STATIONS:
        (truth_dir / f"{cid}.json").write_text("CORRUPT FRESH FILE MUST NEVER BE OPENED")

    # Track every station ID passed to load_truth_station
    opened_ids = []
    real_loader = uap.load_truth_station

    def spy_loader(cid, *args, **kwargs):
        opened_ids.append(cid)
        assert cid not in uap.FRESH_STATIONS, f"develop opened fresh station {cid}!"
        return real_loader(cid, *args, **kwargs)

    monkeypatch.setattr(uap, "load_truth_station", spy_loader)

    # Write 5 synthetic models for 2026-10-02 00 UTC
    models = [f"m{i}" for i in range(5)]
    axis = [f"2026-10-02T{h:02d}:00" for h in range(24)]
    for m in models:
        pts = {}
        for cid in uap.ALL_STATIONS:
            t925 = [0.0] * 24
            t925[6] = 2.0   # warm aloft on rain hour -> U flips snow to rain
            t925[12] = -1.0
            pts[cid] = {
                "temperature_2m": [0.0] * 24,
                "relative_humidity_2m": [95.0] * 24,
                "temperature_925hPa": t925,
                "precipitation": [1.0] * 24,
            }
        _write_gz(models_dir / m / "2026-10-02.json.gz", {
            "run": "2026-10-02T00:00", "model": m, "time": axis, "points": pts,
        })

    dev_state = uap.run_develop(
        truth_dir=truth_dir, models_dir=models_dir, out_dir=out_dir, cache_dir=cache_dir, models=models,
    )
    assert set(opened_ids) == set(uap.DEV_STATIONS)
    assert set(opened_ids).isdisjoint(uap.FRESH_STATIONS)
    assert (out_dir / "development.json").exists()
    assert len(dev_state["candidates"]) == 16
    assert dev_state["chosen"] == "U(2,never)"
    assert not (cache_dir / "opened").exists()
    md = (out_dir / "results.md").read_text()
    assert "## Development" in md
    assert "U(2,never) (chosen)" in md


# --- --fetch-truth and --fetch-models with fake fetchers ----------------------


def test_fetch_truth_paging_no_weather_words_and_over_500m(tmp_path, capsys):
    calls = []

    def fake_fetch(url):
        calls.append(url)
        parts = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        cid = q["CLIMATE_IDENTIFIER"]
        if "climate-stations" in parts.path:
            elev = 620.0 if cid == "1141456" else 120.0
            return {
                "features": [{
                    "geometry": {"coordinates": [-128.5, 54.4]},
                    "properties": {"CLIMATE_IDENTIFIER": cid, "STATION_NAME": f"STN {cid}", "ELEVATION": elev},
                }]
            }
        # climate-hourly: return 1000 rows on page 0 and 5 rows on page 1 for Terrace, 2 rows for others
        offset = int(q["offset"])
        if cid == "1068134" and offset == 0:
            feats = [
                {"properties": {"UTC_DATE": "2026-10-01T00:00:00Z", "TEMP": 0.5, "WEATHER_ENG_DESC": "Freezing Rain"}}
                for _ in range(1000)
            ]
            return {"features": feats, "numberMatched": 1005}
        if cid == "1068134" and offset == 1000:
            feats = [
                {"properties": {"UTC_DATE": "2026-10-02T00:00:00Z", "TEMP": 0.5, "WEATHER_ENG_DESC": "Snow Grains"}}
                for _ in range(5)
            ]
            return {"features": feats, "numberMatched": 1005}
        return {
            "features": [
                {"properties": {"UTC_DATE": "2026-10-01T00:00:00Z", "TEMP": 1.0, "WEATHER_ENG_DESC": "Rain Showers"}},
                {"properties": {"UTC_DATE": "2026-10-01T01:00:00Z", "TEMP": 0.0, "WEATHER_ENG_DESC": "Drizzle"}},
            ],
            "numberMatched": 2,
        }

    res = uap.fetch_truth(fetch=fake_fetch, truth_dir=tmp_path / "truth")
    out = capsys.readouterr().out
    assert res["counts"]["1068134"] == 1005
    assert res["stations"]["1141456"]["over_500m"] is True
    assert res["stations"]["1068134"]["over_500m"] is False
    assert "1141456 Castlegar (620.0 m)" in out
    # Must NEVER print weather words
    for forbidden in ("Freezing Rain", "Snow Grains", "Rain Showers", "Drizzle"):
        assert forbidden not in out


def test_fetch_models_ifs_merge_skip_and_unavailable(tmp_path):
    truth_dir = tmp_path / "truth"
    models_dir = tmp_path / "models"
    truth_dir.mkdir()
    meta = {
        "1068134": {"id": "1068134", "name": "Terrace", "group": "development",
                    "lat": 54.47, "lon": -128.58, "elevation_m": 217.0, "over_500m": False},
    }
    (truth_dir / "stations.json").write_text(json.dumps(meta))

    requests_seen = []

    def fake_fetch(url):
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        requests_seen.append((q["models"], q["run"], q["hourly"]))
        if q["run"] == "2026-09-29T00:00":
            raise uap.replay.Unavailable
        variables = q["hourly"].split(",")
        lats = [float(x) for x in q["latitude"].split(",")]
        lons = [float(x) for x in q["longitude"].split(",")]
        axis = [f"{q['run'][:10]}T{h:02d}:00" for h in range(4)]
        rows = []
        for i, (lat, lon) in enumerate(zip(lats, lons)):
            hourly = {"time": axis}
            for v in variables:
                hourly[v] = [1.5 if v == "temperature_925hPa" else 0.5 for _ in axis]
            rows.append({
                "location_id": i,
                "latitude": lat,
                "longitude": lon,
                "elevation": 100.0,
                "hourly_units": {v: "C" for v in variables},
                "hourly": hourly,
            })
        return rows if len(rows) > 1 else rows[0]

    counts1 = uap.fetch_models(
        base="http://127.0.0.1:8080",
        fetch=fake_fetch,
        models=["ecmwf_ifs", "gfs_seamless"],
        since=date(2026, 9, 28),
        until=date(2026, 9, 29),
        truth_dir=truth_dir,
        models_dir=models_dir,
    )
    assert counts1["saved"] == 2
    assert counts1["unavailable"] == 2
    assert ("ecmwf_ifs", "2026-09-28T00:00", "temperature_2m,relative_humidity_2m,precipitation") in requests_seen
    assert ("ecmwf_ifs025", "2026-09-28T00:00", "temperature_925hPa") in requests_seen

    ifs_doc = json.loads(gzip.decompress((models_dir / "ecmwf_ifs/2026-09-28.json.gz").read_bytes()))
    assert ifs_doc["model"] == "ecmwf_ifs"
    assert ifs_doc["points"]["1068134"]["temperature_925hPa"] == [1.5, 1.5, 1.5, 1.5]
    assert ifs_doc["points"]["1068134"]["temperature_2m"] == [0.5, 0.5, 0.5, 0.5]
    assert "kitimat" in ifs_doc["points"]

    # Second run skips both saved and unavailable with zero new requests
    n_before = len(requests_seen)
    counts2 = uap.fetch_models(
        base="http://127.0.0.1:8080",
        fetch=fake_fetch,
        models=["ecmwf_ifs", "gfs_seamless"],
        since=date(2026, 9, 28),
        until=date(2026, 9, 29),
        truth_dir=truth_dir,
        models_dir=models_dir,
    )
    assert len(requests_seen) == n_before
    assert counts2["already"] == 2
    assert counts2["skipped_unavailable"] == 2


# --- --fresh guards, opened marker, and results.md formatting -----------------


def test_fresh_refuses_without_dev_or_no_choice_and_respects_opened(tmp_path, monkeypatch):
    truth_dir = tmp_path / "truth"
    models_dir = tmp_path / "models"
    out_dir = tmp_path / "out"
    cache_dir = tmp_path / "cache"
    truth_dir.mkdir()
    models_dir.mkdir()
    out_dir.mkdir()
    cache_dir.mkdir()

    # Refuses when development.json does not exist
    with pytest.raises(SystemExit, match="development.json"):
        uap.run_fresh(truth_dir=truth_dir, models_dir=models_dir, out_dir=out_dir, cache_dir=cache_dir)

    # Refuses when development chose nothing
    (out_dir / "development.json").write_text(json.dumps({"chosen": None, "verdict": "FAIL"}))
    with pytest.raises(SystemExit, match="chose no candidate"):
        uap.run_fresh(truth_dir=truth_dir, models_dir=models_dir, out_dir=out_dir, cache_dir=cache_dir)

    # Set up valid development.json and monkeypatch build_rows/build_kitimat_rows
    dev_df = pd.DataFrame([
        {"truth": "rain", "p_word": "snow", "w925": 2.0},
        {"truth": "snow", "p_word": "snow", "w925": -1.0},
    ])
    chosen, base, cands = uap.choose_candidate(dev_df)
    (out_dir / "development.json").write_text(json.dumps({
        "chosen": chosen, "a": 2.0, "b": None, "verdict": "PENDING",
        "baseline": base, "candidates": cands,
    }))
    meta = {
        "1026271": {"id": "1026271", "name": "Port Hardy", "group": "fresh",
                    "lat": 50.68, "lon": -127.37, "elevation_m": 22.0, "over_500m": False},
        "1141456": {"id": "1141456", "name": "Castlegar", "group": "fresh",
                    "lat": 49.30, "lon": -117.63, "elevation_m": 510.0, "over_500m": True},
    }
    (truth_dir / "stations.json").write_text(json.dumps(meta))

    fresh_df = _base_fresh_frame()
    fresh_df["m925_gfs_seamless"] = fresh_df["w925"]
    kit_df = pd.DataFrame([{
        "utc_time": "2026-12-14T12:00Z", "date": "2026-12-14", "day": 1, "lead_h": 12,
        "t2m": 0.1, "rh2m": 95.0, "tw": -0.1, "w925": 2.5, "precip": 2.0, "p_word": "snow",
    }])
    calls = []

    def fake_build_rows(station_ids, *args, **kwargs):
        calls.append(list(station_ids))
        if station_ids == ["1141456"]:
            return fresh_df.iloc[:4].copy(), {"mixed": 0}
        return fresh_df.copy(), {"mixed": 3, "freezing": 1, "ice_pellets": 2, "na": 4, "missing": 0}

    monkeypatch.setattr(uap, "build_rows", fake_build_rows)
    monkeypatch.setattr(uap, "build_kitimat_rows", lambda *a, **k: kit_df)

    res = uap.run_fresh(
        again=False, truth_dir=truth_dir, models_dir=models_dir,
        out_dir=out_dir, cache_dir=cache_dir, models=["gfs_seamless"],
    )
    assert res["verdict"] == "PASS"
    assert (cache_dir / "opened").exists()
    assert (cache_dir / "fresh_rows.csv").exists()
    assert (out_dir / "verdict.json").exists()
    assert (out_dir / "results.md").exists()

    md = (out_dir / "results.md").read_text()
    assert md.startswith("# Verdict: PASS")
    assert "## Report only: each station and day ahead" in md
    assert "## Report only: each model's 925 hPa temperature alone" in md
    assert "## Report only: 12 and 14 Dec 2026 at Kitimat" in md
    assert "## Development" in md
    assert "## Report only: score with stations above 500 m" in md
    assert "## Limits" in md
    assert "35.6 F" in md  # 2.0 C in F
    assert "\u2014" not in md
    assert all("--" not in line for line in md.splitlines() if not line.startswith(":---"))
    assert "blend" not in md.lower()

    # Second run refused without --again
    with pytest.raises(SystemExit, match="already opened"):
        uap.run_fresh(
            again=False, truth_dir=truth_dir, models_dir=models_dir,
            out_dir=out_dir, cache_dir=cache_dir, models=["gfs_seamless"],
        )

    # Allowed with --again
    res2 = uap.run_fresh(
        again=True, truth_dir=truth_dir, models_dir=models_dir,
        out_dir=out_dir, cache_dir=cache_dir, models=["gfs_seamless"],
    )
    assert res2["verdict"] == "PASS"
