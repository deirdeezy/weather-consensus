"""Stage A nightly scorer and publisher tests (fixtures only, no network)."""
from __future__ import annotations

import copy
import datetime as dt
import gzip
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import jsonschema
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "backend"), str(ROOT / "backend" / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import stage_a as sa  # noqa: E402


def _no_bucket(url):
    raise AssertionError(f"test reached the network: {url}")
from wxc import consensus as cs  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import score as sc  # noqa: E402
from wxc.daily import hourly_to_daily  # noqa: E402
from wxc.refresh import load_state, pull_problem  # noqa: E402

SCHEMA = json.loads((ROOT / "docs" / "place-v1.schema.json").read_text())
POOL = ["steady", "middle", "wild"]
CFG = {
    "rain_trim": True,
    "valley_lows": True,
    "half_cooling_lows": True,
    "deterministic_pool": POOL,
    "labels": {"steady": "Steady", "middle": "Middle", "wild": "Wild"},
    "meta_paths": {"steady": ["steady_meta"], "middle": ["middle_meta"], "wild": ["wild_meta"]},
}
ISSUE = dt.date(2026, 12, 20)
NOW = int(dt.datetime(2026, 12, 20, 12, 0, tzinfo=dt.timezone.utc).timestamp())


def strict_schema(schema: dict) -> dict:
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(s)
    return s


def validate(doc: dict) -> None:
    jsonschema.validate(doc, SCHEMA, format_checker=jsonschema.FormatChecker())
    jsonschema.validate(doc, strict_schema(SCHEMA), format_checker=jsonschema.FormatChecker())


def _write_gz_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(payload, separators=(",", ":")).encode(), mtime=0))


def _build_fixture(
    tmp_path: Path,
    *,
    n_history_days: int = 80,
    truth_lag_days: int = 1,
    run_age_hours: int = 2,
    prefixed_replay_keys: bool = True,
    habit_tmin: dict[str, float] | None = None,
) -> dict:
    """Create a complete self-contained fixture archive, configs, and fake local server."""
    archive = tmp_path / "archive"
    store = tmp_path / "store-a"
    out = tmp_path / "public-a"

    stations = {
        "version": 1,
        "stations": [
            {"id": "1012475", "name": "Discovery Island", "lat": 48.4246, "lon": -123.2258, "elevation_m": 21.1},
            {"id": "10459NN", "name": "HOWE SOUND - PAM ROCKS", "lat": 49.4878, "lon": -123.2995, "elevation_m": 9.1},
            {"id": "1064324", "name": "Kitimat Forest Ave", "lat": 54.0564, "lon": -128.6041, "elevation_m": 106.4},
            {"id": "1108446", "name": "Vancouver Harbour CS", "lat": 49.2953, "lon": -123.1217, "elevation_m": 4.0},
        ],
    }
    split = {"DEV": ["1012475", "1064324"], "HOLDOUT": ["10459NN", "1108446"]}
    places = {
        "places": [
            {"id": "kitimat", "name": "Kitimat", "lat": 54.05, "lon": -128.63, "elevation_m": 98,
             "truth": {"network": "ECCC", "climate_id": "1064324", "station": "Kitimat Forest Ave"}},
            {"id": "vancouver", "name": "Vancouver", "lat": 49.28, "lon": -123.12, "elevation_m": 40,
             "truth": {"network": "ECCC", "climate_id": "1108446", "station": "Vancouver Harbour CS"}},
        ]
    }

    stations_path = tmp_path / "bc.json"
    split_path = tmp_path / "split.json"
    places_path = tmp_path / "places.json"
    sources_path = tmp_path / "sources.json"
    stations_path.write_text(json.dumps(stations))
    split_path.write_text(json.dumps(split))
    places_path.write_text(json.dumps(places))
    sources_path.write_text(json.dumps(CFG))

    # Build deterministic daily truth for n_history_days ending at ISSUE - truth_lag_days.
    first_day = ISSUE - dt.timedelta(days=n_history_days)
    last_truth_day = ISSUE - dt.timedelta(days=truth_lag_days)
    all_days = [first_day + dt.timedelta(days=i) for i in range((ISSUE - first_day).days + 18)]
    truth_hi = {d: 8.0 + 4.0 * np.sin(i / 10.0) for i, d in enumerate(all_days)}
    truth_lo = {d: truth_hi[d] - 6.0 for d in all_days}

    # Write bc_stations.py daily ECCC snapshots in 14-day rolling chunks.
    active_ids = ["1012475", "10459NN"]
    snap_dates = []
    cur = first_day + dt.timedelta(days=14)
    while cur <= last_truth_day + dt.timedelta(days=1):
        snap_dates.append(cur)
        cur += dt.timedelta(days=10)
    if not snap_dates or snap_dates[-1] <= last_truth_day:
        snap_dates.append(last_truth_day + dt.timedelta(days=1))

    for snap_day in snap_dates:
        feats = []
        for back in range(14, 0, -1):
            d = snap_day - dt.timedelta(days=back)
            if d < first_day or d > last_truth_day:
                continue
            for sid in active_ids:
                feats.append({
                    "type": "Feature",
                    "properties": {
                        "CLIMATE_IDENTIFIER": sid,
                        "LOCAL_DATE": f"{d.isoformat()} 00:00:00",
                        "MAX_TEMPERATURE": round(truth_hi[d], 2),
                        "MIN_TEMPERATURE": round(truth_lo[d], 2),
                        "TOTAL_PRECIPITATION": 1.5,
                    },
                })
        _write_gz_json(
            archive / "stations" / "daily" / snap_day.isoformat() / "eccc" / "climate-daily.json.gz",
            {"type": "FeatureCollection", "features": feats},
        )

    # Write replay-bc 00 UTC runs for each model over the history window.
    hi_habit = {"steady": 1.0, "middle": 0.0, "wild": -1.5}
    lo_habit = habit_tmin if habit_tmin is not None else {"steady": 2.0, "middle": 2.0, "wild": 2.0}
    noise_sd = {"steady": 0.2, "middle": 0.8, "wild": 1.5}

    for model_idx, model in enumerate(POOL):
        rng = np.random.default_rng(100 + model_idx)
        for offset in range(n_history_days):
            run_date = first_day + dt.timedelta(days=offset)
            if run_date >= ISSUE:
                continue
            # 16 days (384 hours) from run_date 00:00 UTC covers climate leads 1..14.
            n_hours = 16 * 24
            start_dt = dt.datetime.combine(run_date, dt.time(0))
            times = [(start_dt + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(n_hours)]
            points = {}
            for sid in active_ids:
                temps = []
                # Pre-draw per-climate-day noise so max/min match truth + habit + noise.
                day_noise = {}
                for h in range(n_hours):
                    t_utc = start_dt + dt.timedelta(hours=h)
                    c_dt = t_utc - dt.timedelta(hours=6)
                    c_day = c_dt.date()
                    if c_day not in day_noise:
                        day_noise[c_day] = (
                            float(rng.normal(0.0, noise_sd[model])),
                            float(rng.normal(0.0, noise_sd[model])),
                        )
                    hi_e, lo_e = day_noise[c_day]
                    target_hi = truth_hi.get(c_day, 8.0) + hi_habit[model] + hi_e
                    target_lo = truth_lo.get(c_day, 2.0) + lo_habit[model] + lo_e
                    # Linear ramp within each climate day: hour 0 = low, hour 23 = high.
                    frac = c_dt.hour / 23.0
                    temps.append(round(target_lo + frac * (target_hi - target_lo), 3))
                key = f"eccc-{sid}" if prefixed_replay_keys else sid
                points[key] = {"grid_lat": 49.0, "grid_lon": -123.0, "elevation": 20.0, "temperature_2m": temps}
            _write_gz_json(
                archive / "replay-bc" / model / f"{run_date.isoformat()}.json.gz",
                {"run": f"{run_date.isoformat()}T00:00", "model": model, "time": times, "points": points},
            )

    # Fake local Open-Meteo server responding to meta.json and /v1/forecast.
    run_unix = NOW - run_age_hours * 3600
    calls: list[str] = []

    def fake_fetch(url: str) -> dict:
        sa.check_local_url(url)
        calls.append(url)
        parts = urlsplit(url)
        if parts.path.endswith("/static/meta.json"):
            return {
                "last_run_initialisation_time": run_unix,
                "last_run_availability_time": run_unix + 1800,
            }
        assert parts.path == "/v1/forecast"
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        models = q["models"].split(",")
        days = int(q["forecast_days"])
        start_dt = dt.datetime.combine(ISSUE, dt.time(0))
        n_hours = days * 24
        times = [(start_dt + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(n_hours)]
        hourly: dict[str, list] = {"time": times}
        units: dict[str, str] = {"time": "iso8601"}
        for m in models:
            sfx = f"_{m}" if len(models) > 1 else ""
            temps, pcps, clouds, snows, rhs, winds, wdirs = [], [], [], [], [], [], []
            for h in range(n_hours):
                c_dt = start_dt + dt.timedelta(hours=h) - dt.timedelta(hours=6)
                frac = c_dt.hour / 23.0
                # Raw forecast: high around 10 + hi_habit, low around 0 + lo_habit.
                lo_val = 0.0 + lo_habit[m]
                hi_val = 10.0 + hi_habit[m]
                temps.append(round(lo_val + frac * (hi_val - lo_val), 2))
                pcps.append(0.1 if m != "wild" else 0.0)
                clouds.append(40.0)
                snows.append(0.0)
                rhs.append(70.0)
                winds.append(12.0)
                wdirs.append(180.0)
            for var, vals, unit in (
                ("temperature_2m", temps, "°C"),
                ("precipitation", pcps, "mm"),
                ("cloud_cover", clouds, "%"),
                ("snowfall", snows, "cm"),
                ("relative_humidity_2m", rhs, "%"),
                ("wind_speed_10m", winds, "km/h"),
                ("wind_direction_10m", wdirs, "°"),
            ):
                hourly[f"{var}{sfx}"] = vals
                units[f"{var}{sfx}"] = unit
        return {
            "latitude": float(q["latitude"]),
            "longitude": float(q["longitude"]),
            "elevation": 25.0,
            "hourly_units": units,
            "hourly": hourly,
        }

    return {
        "archive": archive,
        "store": store,
        "out": out,
        "stations_path": stations_path,
        "split_path": split_path,
        "places_path": places_path,
        "sources_path": sources_path,
        "fetch": fake_fetch,
        "calls": calls,
        "run_unix": run_unix,
    }


# --- 1. id and name rules, skip existing places -------------------------------

def test_place_id_and_name_rules():
    assert sa.place_id("1012475") == "bc-1012475"
    assert sa.place_id("10459NN") == "bc-10459nn"
    assert sa.place_id("119BLM0") == "bc-119blm0"
    with pytest.raises(ValueError):
        sa.place_id("bad/id")

    # Mixed case ECCC names stay intact; all-caps names title-case without suffix games.
    assert sa.format_station_name("Discovery Island") == "Discovery Island"
    assert sa.format_station_name("Victoria University CS") == "Victoria University CS"
    assert sa.format_station_name("Port Alberni Airport (AUT)") == "Port Alberni Airport (AUT)"
    assert sa.format_station_name("HOWE SOUND - PAM ROCKS") == "Howe Sound - Pam Rocks"
    assert sa.format_station_name("TERRACE A") == "Terrace A"
    assert sa.format_station_name("SPARWOOD CS") == "Sparwood CS"
    assert sa.format_station_name("LANGARA ISLAND RCS") == "Langara Island RCS"
    assert sa.format_station_name("DEASE LAKE (AUT)") == "Dease Lake (AUT)"


@pytest.mark.skipif(not (ROOT / "data/store/stations/bc.json").exists(),
                    reason="needs the BC station list saved on the always-on Mac")
def test_skip_existing_places_on_real_repo_configs():
    targets, skipped = sa.load_target_stations()
    assert len(targets) + len(skipped) == 87
    # Kitimat, Victoria, Powell River, Squamish, Vancouver/Burnaby are in config/places.json.
    assert set(skipped) == {"1018611", "1046392", "10476F0", "1064324", "1108446"}
    assert len(targets) == 82
    for st in targets:
        assert st["place_id"] == f"bc-{st['id'].lower()}"
        assert st["name"]


# --- 2. local-only URL guard --------------------------------------------------

@pytest.mark.parametrize("bad_url", [
    "https://api.open-meteo.com",
    "https://api.open-meteo.com/v1/forecast?latitude=49&longitude=-123",
    "http://example.org:8080",
    "http://localhost@example.org",
    "http://127.0.0.1.example.org:8080",
    "http://192.168.1.10:8080",
    "ftp://127.0.0.1:8080",
])
def test_local_only_url_guard_refuses_public_hosts(bad_url):
    with pytest.raises(Exception):
        sa.check_local_url(bad_url)
    with pytest.raises(Exception):
        sa.local_fetch(bad_url)


def test_cli_refuses_public_base_url(tmp_path):
    fx = _build_fixture(tmp_path)
    with pytest.raises(SystemExit):
        sa.main([
            "--archive", str(fx["archive"]),
            "--store", str(fx["store"]),
            "--out", str(fx["out"]),
            "--base-url", "https://api.open-meteo.com",
            "--dry-run",
        ], fetch=fx["fetch"], meta_fetch=_no_bucket)
    assert not fx["calls"]


# --- 3. dry-run makes no calls and writes nothing -----------------------------

def test_dry_run_makes_no_calls_and_writes_nothing(tmp_path):
    fx = _build_fixture(tmp_path)
    lines: list[str] = []
    res = sa.run(
        archive=fx["archive"],
        store=fx["store"],
        out=fx["out"],
        stations_path=fx["stations_path"],
        split_path=fx["split_path"],
        places_path=fx["places_path"],
        sources_path=fx["sources_path"],
        dry_run=True,
        issue=ISSUE,
        now=NOW,
        fetch=fx["fetch"],
        echo=lines.append,
    )
    assert res["dry_run"] is True
    assert res["targets"] == 2
    assert res["skipped_existing"] == 2
    assert res["forecast_requests"] == 2
    assert not fx["calls"]
    assert not fx["store"].exists()
    assert not fx["out"].exists()
    assert lines and "dry-run" in lines[0]


# --- 4. half_cooling unit tests and leads 1 to 5 only -------------------------

def test_half_cooling_function():
    # Cooling is halved: raw 4.0, habit-fixed 0.0 -> 2.0.
    assert cs.half_cooling(4.0, 0.0) == pytest.approx(2.0)
    assert cs.half_cooling(-2.0, -6.0) == pytest.approx(-4.0)
    # Warming is unchanged.
    assert cs.half_cooling(0.0, 3.0) == pytest.approx(3.0)
    assert cs.half_cooling(2.0, 2.0) == pytest.approx(2.0)
    # Missing values unchanged.
    assert np.isnan(cs.half_cooling(1.0, float("nan")))
    assert cs.half_cooling(float("nan"), -3.0) == pytest.approx(-3.0)


def test_half_cooling_applied_on_leads_1_to_5_only(tmp_path):
    # All three models have a +2.0 C warm bias on tmin, so habit fix cools by 2.0 C.
    fx = _build_fixture(tmp_path, habit_tmin={"steady": 2.0, "middle": 2.0, "wild": 2.0})
    res = sa.run(
        archive=fx["archive"],
        store=fx["store"],
        out=fx["out"],
        stations_path=fx["stations_path"],
        split_path=fx["split_path"],
        places_path=fx["places_path"],
        sources_path=fx["sources_path"],
        issue=ISSUE,
        now=NOW,
        fetch=fx["fetch"],
        echo=lambda *a: None,
    )
    assert res["published"] == 2
    assert not res["failed"]

    pid = "bc-1012475"
    doc = json.loads((fx["out"] / f"{pid}.json").read_text())
    scores_doc = json.loads((fx["store"] / pid / "scores.json").read_text())
    pulls = pb.load_pulls(fx["store"], pid, POOL)

    for day in doc["days"]:
        L = day["day"]
        target = dt.date.fromisoformat(day["date"])
        raw_series = pd.Series({m: pulls[m]["daily"]["tmin"].get(target, np.nan) for m in POOL}, dtype=float)
        st = scores_doc["leads"][str(L)]["tmin"]["sources"]
        shipped_lo, _, w_lo = pb._temperature(raw_series, st)
        raw_weighted = float((raw_series.reindex(w_lo.index) * w_lo).sum())
        assert raw_weighted > shipped_lo  # confirm cooling happened
        expected = cs.half_cooling(raw_weighted, shipped_lo) if L <= 5 else shipped_lo
        assert day["low"] == round(expected, 1)
        if L <= 5:
            assert day["low"] > round(shipped_lo, 1)
        else:
            assert day["low"] == round(shipped_lo, 1)


# --- 5. store formats, schema validation, index, no leaks ---------------------

def test_store_formats_schema_validation_and_station_index(tmp_path):
    fx = _build_fixture(tmp_path, prefixed_replay_keys=True)
    archive_before = sorted(str(p.relative_to(fx["archive"])) for p in fx["archive"].rglob("*") if p.is_file())

    res = sa.run(
        archive=fx["archive"],
        store=fx["store"],
        out=fx["out"],
        stations_path=fx["stations_path"],
        split_path=fx["split_path"],
        places_path=fx["places_path"],
        sources_path=fx["sources_path"],
        issue=ISSUE,
        now=NOW,
        fetch=fx["fetch"],
        echo=lambda *a: None,
    )
    assert res["published"] == 2 and res["stale"] == 0 and not res["failed"]

    # Archive was never modified.
    archive_after = sorted(str(p.relative_to(fx["archive"])) for p in fx["archive"].rglob("*") if p.is_file())
    assert archive_after == archive_before

    # Store files match score.py and refresh.py formats.
    for sid, expected_name in (("1012475", "Discovery Island"), ("10459NN", "Howe Sound - Pam Rocks")):
        pid = f"bc-{sid.lower()}"
        pdir = fx["store"] / pid
        assert (pdir / "scores.json").is_file()
        assert (pdir / "state.json").is_file()
        assert (pdir / "live_scores.csv").is_file()
        assert (pdir / "live_consensus.csv").is_file()
        assert (pdir / "live_issues.csv").is_file()
        assert (pdir / "consensus_log.jsonl").is_file()
        assert (pdir / "issue_ledger.jsonl").is_file()

        scores_doc = json.loads((pdir / "scores.json").read_text())
        assert scores_doc["format"] == sc.SCORES_FORMAT
        assert scores_doc["place"] == pid
        assert scores_doc["issue_date"] == ISSUE.isoformat()
        assert scores_doc["obs_through"] == (ISSUE - dt.timedelta(days=1)).isoformat()
        assert scores_doc["windows"]["miss"]["days"] == cs.WEIGHT_DAYS
        assert scores_doc["windows"]["bias"]["days"] == cs.BIAS_DAYS
        assert "1" in scores_doc["leads"] and "14" in scores_doc["leads"]
        assert "pcp" not in scores_doc["leads"]["1"]
        for m in POOL:
            st = scores_doc["leads"]["1"]["tmax"]["sources"][m]
            assert set(st) == {"habit_fix", "mse", "weight", "mae", "days", "bias_days"}

        state = load_state(fx["store"], pid)
        assert set(state) == set(POOL)
        for m, entry in state.items():
            assert set(entry) >= {"runs", "fetched_unix", "fetched_at", "file"}
            raw_path = fx["store"] / entry["file"]
            assert raw_path.is_file()
            raw_rec = json.loads(raw_path.read_text())
            assert raw_rec["source"] == m
            assert raw_rec["kind"] == "deterministic"
            assert raw_rec["place"] == pid
            assert pull_problem(raw_rec["response"]) is None

        # Published place file matches strict place-v1 schema and leaks nothing local.
        pub_path = fx["out"] / f"{pid}.json"
        text = pub_path.read_text()
        doc = json.loads(text)
        validate(doc)
        assert doc["place"]["id"] == pid
        assert doc["place"]["name"] == expected_name
        assert doc["place"]["consensus_only"] is False
        assert doc["place"]["truth_station"] == {"network": "ECCC", "id": sid, "name": expected_name}
        assert doc["stale"] is False
        assert "now" not in doc and "fog" not in doc and "alerts" not in doc and "normals" not in doc
        assert doc["hourly"]["method"] == "plain_average_beta_v1"
        assert doc["days"][0]["scored"] == {"high": True, "low": True, "precip": False}
        assert doc["days"][0]["certainty"] is not None
        assert doc["track_record"]["station_through"] == (ISSUE - dt.timedelta(days=1)).isoformat()
        assert "Temperatures are bias-corrected" in doc["credits"][-1]["text"]
        assert "rain amounts" not in doc["credits"][-1]["text"]
        for bad in (str(tmp_path), "127.0.0.1", "localhost", "state.json", "store-a"):
            assert bad not in text

    # Station index public-a/stations/bc.json.
    idx_path = fx["out"] / "stations" / "bc.json"
    assert idx_path.is_file()
    idx = json.loads(idx_path.read_text())
    assert idx["version"] == 1
    assert idx["issue_date"] == ISSUE.isoformat()
    assert [s["id"] for s in idx["stations"]] == ["bc-1012475", "bc-10459nn"]
    first = idx["stations"][0]
    assert first["file"] == "bc-1012475.json"
    assert first["name"] == "Discovery Island"
    assert first["lat"] == pytest.approx(48.4246)
    assert first["lon"] == pytest.approx(-123.2258)
    assert first["elevation_m"] == pytest.approx(21.1)
    assert first["scored_days"]["tmax"] > 0 and first["scored_days"]["tmin"] > 0
    assert first["last_truth_date"] == (ISSUE - dt.timedelta(days=1)).isoformat()
    assert first["last_model_run"] == pb.iso(fx["run_unix"])
    assert first["stale"] is False


# --- 6. stale flags (local model run > 6h, truth > 3d) ------------------------

def test_stale_flag_when_newest_local_model_run_over_12_hours(tmp_path):
    fx = _build_fixture(tmp_path, run_age_hours=13, truth_lag_days=1)
    res = sa.run(
        archive=fx["archive"],
        store=fx["store"],
        out=fx["out"],
        stations_path=fx["stations_path"],
        split_path=fx["split_path"],
        places_path=fx["places_path"],
        sources_path=fx["sources_path"],
        issue=ISSUE,
        now=NOW,
        fetch=fx["fetch"],
        echo=lambda *a: None,
    )
    assert res["published"] == 2
    assert res["stale"] == 2
    doc = json.loads((fx["out"] / "bc-1012475.json").read_text())
    validate(doc)
    assert doc["stale"] is True
    assert doc["newest_run_at"] == pb.iso(NOW - 13 * 3600)
    assert doc["fresh_data_at"] == pb.iso(NOW - 13 * 3600)
    idx = json.loads((fx["out"] / "stations" / "bc.json").read_text())
    assert all(s["stale"] is True for s in idx["stations"])


def test_stale_flag_when_truth_over_3_days_old_keeps_place(tmp_path):
    fx = _build_fixture(tmp_path, run_age_hours=2, truth_lag_days=4)
    res = sa.run(
        archive=fx["archive"],
        store=fx["store"],
        out=fx["out"],
        stations_path=fx["stations_path"],
        split_path=fx["split_path"],
        places_path=fx["places_path"],
        sources_path=fx["sources_path"],
        issue=ISSUE,
        now=NOW,
        fetch=fx["fetch"],
        echo=lambda *a: None,
    )
    assert res["published"] == 2
    assert res["stale"] == 2
    doc = json.loads((fx["out"] / "bc-1012475.json").read_text())
    validate(doc)
    assert doc["stale"] is True
    assert doc["track_record"]["station_through"] == (ISSUE - dt.timedelta(days=4)).isoformat()
    idx = json.loads((fx["out"] / "stations" / "bc.json").read_text())
    assert idx["stations"][0]["last_truth_date"] == (ISSUE - dt.timedelta(days=4)).isoformat()
    assert idx["stations"][0]["stale"] is True


# --- 7. --only, --max-minutes, unprefixed replay keys, late truth overlay -----

def test_only_filter_and_max_minutes_and_late_truth_overlay(tmp_path):
    fx = _build_fixture(tmp_path, prefixed_replay_keys=False)

    # Add a newer daily snapshot that fills in a previously missing day.
    later_day = ISSUE - dt.timedelta(days=1)
    snap_path = fx["archive"] / "stations" / "daily" / "2026-12-21" / "eccc" / "climate-daily.json.gz"
    _write_gz_json(snap_path, {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {
                "CLIMATE_IDENTIFIER": "1012475",
                "LOCAL_DATE": f"{later_day.isoformat()} 00:00:00",
                "MAX_TEMPERATURE": 11.5,
                "MIN_TEMPERATURE": 3.5,
                "TOTAL_PRECIPITATION": 0.0,
            },
        }],
    })
    truth, _ = sa.load_station_truth(fx["archive"], ["1012475"])
    assert truth["1012475"].at[later_day, "tmax"] == pytest.approx(11.5)

    # Verify vectorized load_replay_archive matches hourly_to_daily exactly.
    daily, _ = sa.load_replay_archive(fx["archive"] / "replay-bc", ["1012475"], POOL, ISSUE)
    sample_day = ISSUE - dt.timedelta(days=5)
    sample_payload = json.loads(
        gzip.decompress((fx["archive"] / "replay-bc" / "steady" / f"{sample_day.isoformat()}.json.gz").read_bytes())
    )
    ref = hourly_to_daily(pd.to_datetime(sample_payload["time"]), sample_payload["points"]["1012475"]["temperature_2m"])
    target_d = sample_day + dt.timedelta(days=1)
    assert daily["1012475"]["tmax"][1][target_d]["steady"] == pytest.approx(float(ref.at[target_d, "tmax"]))
    assert daily["1012475"]["tmin"][1][target_d]["steady"] == pytest.approx(float(ref.at[target_d, "tmin"]))

    # --only selects a single station (by climate id or place id).
    rc = sa.main([
        "--archive", str(fx["archive"]),
        "--store", str(fx["store"]),
        "--out", str(fx["out"]),
        "--stations", str(fx["stations_path"]),
        "--split", str(fx["split_path"]),
        "--places", str(fx["places_path"]),
        "--sources", str(fx["sources_path"]),
        "--only", "bc-1012475",
        "--issue", ISSUE.isoformat(),
    ], fetch=fx["fetch"], meta_fetch=_no_bucket)
    assert rc == 0
    assert (fx["out"] / "bc-1012475.json").is_file()
    assert not (fx["out"] / "bc-10459nn.json").exists()

    # --max-minutes stops cleanly after the first station.
    t = [0.0]

    def ticking_clock() -> float:
        val = t[0]
        t[0] += 35.0
        return val

    res = sa.run(
        archive=fx["archive"],
        store=tmp_path / "store-budget",
        out=tmp_path / "out-budget",
        stations_path=fx["stations_path"],
        split_path=fx["split_path"],
        places_path=fx["places_path"],
        sources_path=fx["sources_path"],
        max_minutes=1.0,
        issue=ISSUE,
        now=NOW,
        fetch=fx["fetch"],
        clock=ticking_clock,
        echo=lambda *a: None,
    )
    assert res["stopped_early"] is True
    assert res["published"] == 1


# --- 8. Flagship places stay byte-identical -----------------------------------

def test_flagship_publish_unchanged():
    import test_publish as tp

    pulls = {m: {"daily": pb._daily_from_pull(tp.pull(m)), "run_unix": tp.RUN, "fetched_unix": tp.NOW - 3600}
             for m in tp.POOL}
    doc = pb.build(tp.PLACE, tp.CFG, tp.scores(), pulls, tp.normal_table(), tp.NOW)
    validate(doc)
    assert "scored" not in doc["days"][0]
    assert doc["stale"] is False
    # Verify half_cooling is NOT applied to flagship places without the flag.
    T1 = dt.date(2026, 11, 26)
    raw_lo = pd.Series({m: pulls[m]["daily"].at[T1, "tmin"] for m in tp.POOL})
    st = tp.scores()["leads"]["1"]["tmin"]["sources"]
    shipped_lo, _, _ = pb._temperature(raw_lo, st)
    assert doc["days"][0]["low"] == round(shipped_lo, 1)


def test_bucket_meta_fetch_refuses_other_hosts():
    for url in ("https://api.open-meteo.com/data/ecmwf_ifs/static/meta.json",
                "http://openmeteo.s3.amazonaws.com/data/ecmwf_ifs/static/meta.json",
                "https://openmeteo.s3.amazonaws.com/data/ecmwf_ifs/chunk_1.om",
                "https://openmeteo.s3.amazonaws.com/data/x/static/meta.json?a=1"):
        with pytest.raises(ValueError):
            sa.bucket_meta_fetch(url)


def test_meta_falls_back_to_bucket_when_local_has_none():
    cfg = {"deterministic_pool": ["m"], "meta_paths": {"m": ["p"]}}
    seen = []

    def local(url):
        raise ValueError("HTTP 404")

    def bucket(url):
        seen.append(url)
        return {"last_run_initialisation_time": 100, "last_run_availability_time": 200}

    out = sa.fetch_local_meta("http://127.0.0.1:8080", cfg, fetch=local, meta_fetch=bucket)
    assert seen == ["https://openmeteo.s3.amazonaws.com/data/p/static/meta.json"]
    assert out["m"] == {"runs": {"p": 100}, "avail": {"p": 200}}
    assert sa.fetch_local_meta("http://127.0.0.1:8080", cfg, fetch=local)["m"]["runs"] == {}
