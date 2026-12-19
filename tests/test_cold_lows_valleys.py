import datetime as dt
import importlib.util
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "cold_lows_valleys", Path(__file__).parents[1] / "backend/scripts/cold_lows_valleys.py"
)
clv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clv)


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _fake_bc_stations_payload():
    coords = {
        "1060844": ("BELLA COOLA A", 522315000, -1263545000, 35.7),
        "1086082": ("PEMBERTON CS", 501811000, -1224420000, 204.0),
        "1113543": ("HOPE A", 492206000, -1212957000, 39.0),
        "1100119": ("AGASSIZ RCS", 491435000, -1214537000, 15.0),
    }
    features = []
    for cid, (name, lat, lon, elev) in coords.items():
        features.append({
            "properties": {
                "CLIMATE_IDENTIFIER": cid,
                "STATION_NAME": name,
                "LATITUDE": lat,
                "LONGITUDE": lon,
                "ELEVATION": elev,
            }
        })
    return {"features": features}


def test_sample_points_count_and_distances():
    lat0, lon0 = 52.3875, -126.5958
    pts = clv.sample_points(lat0, lon0)
    assert len(pts) == 1 + 24 * 4
    assert pts[0] == (round(lat0, 6), round(lon0, 6))
    for i, dist_km in enumerate(clv.RING_DISTANCES_KM):
        ring = pts[1 + i * 24 : 1 + (i + 1) * 24]
        assert len(ring) == 24
        for lat, lon in ring:
            assert _haversine_km(lat0, lon0, lat, lon) == pytest.approx(dist_km, abs=0.02)


def test_fetch_elevations_batches_up_to_100():
    calls = []

    def fake_fetcher(url):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        lats = q["latitude"][0].split(",")
        lons = q["longitude"][0].split(",")
        assert len(lats) == len(lons) <= 100
        calls.append(len(lats))
        return {"elevation": [100.0 + i for i in range(len(lats))]}

    pts_97 = clv.sample_points(50.3, -122.7)
    res_97 = clv.fetch_elevations(pts_97, fetcher=fake_fetcher)
    assert calls == [97]
    assert len(res_97) == 97

    calls.clear()
    pts_150 = [(50.0 + i * 0.001, -122.0) for i in range(150)]
    res_150 = clv.fetch_elevations(pts_150, fetcher=fake_fetcher)
    assert calls == [100, 50]
    assert len(res_150) == 150


def test_check_station_map_rules_and_boundaries():
    # Exact boundary passes: 250 m valley floor and 900 m high ground
    ok = clv.check_station_map("1060844", "Bella Coola Airport", 52.39, -126.60, 35.7, [250.0, 1150.0])
    assert ok["valley_floor_ok"] is True
    assert ok["high_ground_ok"] is True
    assert ok["passes"] is True
    assert ok["high_ground_m"] == pytest.approx(900.0)

    # Valley floor > 250 m fails
    too_high = clv.check_station_map("1086082", "Pemberton CS", 50.30, -122.74, 204.0, [250.1, 1500.0])
    assert too_high["valley_floor_ok"] is False
    assert too_high["high_ground_ok"] is True
    assert too_high["passes"] is False

    # High ground < 900 m fails
    too_flat = clv.check_station_map("1100119", "Agassiz RCS", 49.24, -121.76, 15.0, [20.0, 919.9])
    assert too_flat["valley_floor_ok"] is True
    assert too_flat["high_ground_ok"] is False
    assert too_flat["passes"] is False


def test_run_map_writes_map_json(tmp_path, monkeypatch):
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(clv, "CACHE", cache_dir)
    monkeypatch.setattr(clv, "MAP_FILE", cache_dir / "map.json")

    elev_calls = []

    def fake_fetcher(url):
        if "climate-stations" in url:
            return _fake_bc_stations_payload()
        assert url.startswith("http://127.0.0.1:8080/v1/elevation?")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        lats = [float(x) for x in q["latitude"][0].split(",")]
        assert len(lats) == 97
        elev_calls.append(lats[0])
        # Make Agassiz (lat ~49.2431) fail high ground (< 900 m)
        if abs(lats[0] - 49.2431) < 0.01:
            return {"elevation": [20.0] + [600.0] * 96}
        return {"elevation": [40.0] + [1200.0] * 96}

    payload = clv.run_map(fetcher=fake_fetcher, clock=lambda: 100.0, pause=lambda _: None)
    assert (cache_dir / "map.json").exists()
    assert len(elev_calls) == 4
    saved = json.loads((cache_dir / "map.json").read_text())
    assert saved["stations"]["1060844"]["passes"] is True
    assert saved["stations"]["1086082"]["passes"] is True
    assert saved["stations"]["1113543"]["passes"] is True
    assert saved["stations"]["1100119"]["passes"] is False
    assert payload["stations"]["1100119"]["high_ground_m"] == pytest.approx(580.0)


def test_openmeteo_weight_formula():
    a = dt.date(2024, 8, 28)
    b = dt.date(2025, 4, 1)  # 217 days
    # 5 variables, 1 model, 217 days: max(1, 5/10) * max(1, 217/14) = 1.0 * 15.5
    assert clv.openmeteo_weight(5, a, b, n_models=1) == pytest.approx(15.5)
    # 15 variables, 1 model, 217 days: 1.5 * 15.5 = 23.25
    assert clv.openmeteo_weight(15, a, b, n_models=1) == pytest.approx(23.25)
    # Variables counted once per model: 6 vars x 2 models = 12 vars -> 1.2 * 1.0
    assert clv.openmeteo_weight(6, dt.date(2025, 1, 1), dt.date(2025, 1, 10), n_models=2) == pytest.approx(1.2)
    # Short span, few variables: min 1.0 * 1.0 = 1.0
    assert clv.openmeteo_weight(5, dt.date(2025, 1, 1), dt.date(2025, 1, 5), n_models=1) == pytest.approx(1.0)


def test_plan_makes_no_network_calls(tmp_path, monkeypatch, capsys):
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(clv, "CACHE", cache_dir)
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network call not allowed in --plan")),
    )
    summary = clv.run_plan()
    out = capsys.readouterr().out
    assert summary["variables_per_model"] == 5
    assert summary["total_calls"] == len(clv.fetch_plan())
    assert summary["remaining_calls"] == summary["total_calls"]
    assert summary["total_weight"] > 0
    assert "Total:" in out


def test_http_get_json_sends_user_agent_and_stops_on_429(monkeypatch):
    seen_headers = []

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"ok": true}'

    def fake_urlopen(req, timeout=60.0):
        seen_headers.append(req.get_header("User-agent"))
        return FakeResp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert clv.http_get_json("https://example.test/x") == {"ok": True}
    assert seen_headers == ["weather-research"]

    def fake_429(req, timeout=60.0):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", fake_429)
    with pytest.raises(clv.RateLimitedError):
        clv.http_get_json("https://example.test/x")


def test_fetch_respects_max_weight_skips_saved_and_stops_on_429(tmp_path, monkeypatch):
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(clv, "CACHE", cache_dir)

    om_urls = []

    def fake_fetcher(url):
        if "climate-stations" in url:
            return _fake_bc_stations_payload()
        if "climate-daily" in url:
            return {"features": []}
        assert "previous-runs-api.open-meteo.com" in url
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        hourly_vars = q["hourly"][0].split(",")
        assert hourly_vars == [f"temperature_2m_previous_day{L}" for L in range(1, 6)]
        om_urls.append(url)
        return {"hourly": {"time": []}}

    # Budget allows exactly 2 full-winter calls (each weight 15.5 -> 31.0 <= 32.0, 3rd would be 46.5)
    st1 = clv.run_fetch(max_weight=32.0, fetcher=fake_fetcher, clock=lambda: 100.0, pause=lambda _: None)
    assert st1["eccc_fetched"] == 4
    assert st1["om_fetched"] == 2
    assert st1["spent_weight"] <= 32.0
    assert st1["stopped_reason"] == "max_weight"

    # Second run skips the 4 ECCC files and 2 saved Open-Meteo files, then fetches 1 more
    st2 = clv.run_fetch(max_weight=16.0, fetcher=fake_fetcher, clock=lambda: 100.0, pause=lambda _: None)
    assert st2["eccc_fetched"] == 0
    assert st2["eccc_skipped"] == 4
    assert st2["om_skipped"] == 2
    assert st2["om_fetched"] == 1
    assert st2["stopped_reason"] == "max_weight"

    # Third run hits HTTP 429 on the next Open-Meteo call and stops immediately
    attempts = []

    def fake_429_fetcher(url):
        attempts.append(url)
        raise clv.RateLimitedError("HTTP 429")

    st3 = clv.run_fetch(max_weight=500.0, fetcher=fake_429_fetcher, clock=lambda: 100.0, pause=lambda _: None)
    assert st3["om_skipped"] == 3
    assert st3["om_fetched"] == 0
    assert st3["stopped_reason"] == "http_429"
    assert len(attempts) == 1


def _base_valley_frame(days_per_winter=28, stations=("Bella Coola Airport", "Pemberton CS", "Hope Airport", "Agassiz RCS"), leads=(1, 2)):
    records = []
    for place in stations:
        for w, (start, _) in clv.sd.WINTERS.items():
            for d in pd.date_range(start, periods=days_per_winter):
                for lead in leads:
                    records.append((place, w, d, lead, -4.0, -4.0, -6.0, -4.4))
    return pd.DataFrame(records, columns=clv.cl.ROW_COLS)


def _mark_map(result):
    return {m["number"]: m["pass"] for m in result["marks"]}


def test_marks_pass_with_3_or_4_stations_and_mark0_threshold():
    res4 = clv.marks(_base_valley_frame())
    assert res4["verdict"] == "PASS"
    assert all(m["pass"] for m in res4["marks"])

    # 3 stations passes mark 0 (valley registration needs 3+, not 6+)
    res3 = clv.marks(_base_valley_frame(stations=("Bella Coola Airport", "Pemberton CS", "Hope Airport")))
    assert res3["verdict"] == "PASS"
    assert all(m["pass"] for m in res3["marks"])

    # 2 stations fails mark 0 -> TOO LITTLE DATA
    res2 = clv.marks(_base_valley_frame(stations=("Bella Coola Airport", "Pemberton CS")))
    assert res2["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res2)[0]


def test_mark_6_valley_rules():
    # 4 stations: 3 better, 1 worse by 2.5% (<= 3%) -> PASS
    df_ok = _base_valley_frame()
    df_ok.loc[df_ok["place"] == "Agassiz RCS", "eased"] = -6.05  # MAE 2.05 vs 2.00 = +2.5%
    res_ok = clv.marks(df_ok)
    assert res_ok["verdict"] == "PASS"
    assert _mark_map(res_ok)[6] is True

    # 4 stations: 3 better, 1 worse by 3.5% (> 3%) -> FAIL mark 6 alone
    df_hurt = _base_valley_frame()
    df_hurt.loc[df_hurt["place"] == "Agassiz RCS", "eased"] = -6.07  # MAE 2.07 vs 2.00 = +3.5%
    res_hurt = clv.marks(df_hurt)
    assert res_hurt["verdict"] == "FAIL"
    assert _mark_map(res_hurt) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: True, 6: False, 7: True}

    # 4 stations: only 2 of 4 better (< 3/4), other 2 equal -> FAIL mark 6 alone
    df_half = _base_valley_frame()
    df_half.loc[df_half["place"].isin(["Hope Airport", "Agassiz RCS"]), "eased"] = -6.0  # 0% change, not better
    res_half = clv.marks(df_half)
    assert res_half["verdict"] == "FAIL"
    assert _mark_map(res_half) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: True, 6: False, 7: True}

    # 3 stations: 2 of 3 better (66.7% < 75%) -> FAIL mark 6 alone
    df_2of3 = _base_valley_frame(stations=("Bella Coola Airport", "Pemberton CS", "Hope Airport"))
    df_2of3.loc[df_2of3["place"] == "Hope Airport", "eased"] = -6.0
    res_2of3 = clv.marks(df_2of3)
    assert res_2of3["verdict"] == "FAIL"
    assert _mark_map(res_2of3) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: True, 6: False, 7: True}


def test_load_seen_valleys_filters_places_and_winter_months(tmp_path):
    seen_csv = tmp_path / "seen.csv"
    df = pd.DataFrame(
        [
            ("kitimat", "", "2025-11-15", 1, -3.0, -3.0, -5.0, -3.8),
            ("kitimat", "", "2026-04-10", 1, -1.0, -1.0, -2.0, -1.5),  # April: excluded
            ("squamish", "", "2026-01-20", 2, -4.0, -4.0, -6.0, -4.4),
            ("squamish", "", "2026-10-25", 2, -1.0, -1.0, -2.0, -1.5),  # October: excluded
            ("Terrace A", "2024-25", "2025-03-31", 1, -2.0, -2.0, -4.0, -3.2),
            ("vancouver", "", "2026-01-20", 1, -2.0, -2.0, -4.0, -3.2),  # Not a valley: excluded
        ],
        columns=clv.cl.ROW_COLS,
    )
    df.to_csv(seen_csv, index=False)
    got = clv.load_seen_valleys(seen_csv)
    assert list(got["place"]) == ["Kitimat", "Squamish", "Terrace A"]
    assert set(got["date"].dt.month) <= clv.WINTER_MONTHS


def test_fresh_refuses_without_map_drops_failed_and_writes_outputs(tmp_path, monkeypatch):
    out_dir = tmp_path / "docs"
    cache_dir = tmp_path / "cache"
    reg_file = out_dir / "PREREGISTRATION_VALLEYS.md"
    base_reg = out_dir / "PREREGISTRATION.md"
    out_dir.mkdir(parents=True)
    reg_file.write_text("valley rules")
    base_reg.write_text("base rules")

    seen_csv = tmp_path / "seen.csv"
    pd.DataFrame(
        [
            ("kitimat", "", "2025-12-01", 1, -4.0, -4.0, -6.0, -4.4),
            ("squamish", "", "2026-01-10", 1, -3.0, -3.0, -5.0, -3.8),
            ("Terrace A", "2024-25", "2025-02-05", 1, -5.0, -5.0, -7.0, -5.0),
            ("kitimat", "", "2026-06-15", 1, 10.0, 10.0, 9.0, 9.0),  # summer: excluded
        ],
        columns=clv.cl.ROW_COLS,
    ).to_csv(seen_csv, index=False)

    monkeypatch.setattr(clv, "OUT", out_dir)
    monkeypatch.setattr(clv, "REG", reg_file)
    monkeypatch.setattr(clv, "BASE_REG", base_reg)
    monkeypatch.setattr(clv, "RESULT", out_dir / "results_valleys.md")
    monkeypatch.setattr(clv, "STATE", out_dir / "verdict_valleys.json")
    monkeypatch.setattr(clv, "CACHE", cache_dir)
    monkeypatch.setattr(clv, "MAP_FILE", cache_dir / "map.json")
    monkeypatch.setattr(clv, "SEEN_CSV", seen_csv)

    # Refuses without map.json and does not create opened marker
    with pytest.raises(SystemExit):
        clv.run_fresh(again=False)
    assert not (cache_dir / "opened").exists()

    # Write map.json where Agassiz RCS fails the map check
    cache_dir.mkdir(parents=True, exist_ok=True)
    map_payload = {
        "stations": {
            "1060844": clv.check_station_map("1060844", "Bella Coola Airport", 52.39, -126.60, 35.7, [40.0, 1300.0]),
            "1086082": clv.check_station_map("1086082", "Pemberton CS", 50.30, -122.74, 204.0, [205.0, 1400.0]),
            "1113543": clv.check_station_map("1113543", "Hope Airport", 49.37, -121.50, 39.0, [42.0, 1200.0]),
            "1100119": clv.check_station_map("1100119", "Agassiz RCS", 49.24, -121.76, 15.0, [18.0, 700.0]),
        }
    }
    (cache_dir / "map.json").write_text(json.dumps(map_payload))

    seen_kept = []

    def fake_fresh_rows(kept_ids):
        seen_kept.append(list(kept_ids))
        assert "1100119" not in kept_ids
        return _base_valley_frame(stations=tuple(clv.FRESH_STATIONS[c] for c in kept_ids))

    monkeypatch.setattr(clv, "fresh_rows", fake_fresh_rows)

    clv.run_fresh(again=False)
    assert seen_kept == [["1060844", "1086082", "1113543"]]
    assert (cache_dir / "fresh.csv").exists()
    assert (cache_dir / "opened").exists()
    assert (out_dir / "verdict_valleys.json").exists()
    assert (out_dir / "results_valleys.md").exists()

    verdict_json = json.loads((out_dir / "verdict_valleys.json").read_text())
    assert verdict_json["verdict"] == "PASS"
    assert list(verdict_json["kept_stations"]) == ["1060844", "1086082", "1113543"]
    assert list(verdict_json["dropped_stations"]) == ["1100119"]
    assert len(verdict_json["marks"]) == 8

    md = (out_dir / "results_valleys.md").read_text()
    assert md.startswith("# Verdict: PASS")
    assert "Report only: map height check" in md
    assert "Report only: each station (fresh and seen)" in md
    assert "Kitimat | seen (Nov to Mar)" in md
    assert "Squamish | seen (Nov to Mar)" in md
    assert "Terrace A | seen (Nov to Mar)" in md
    assert "Report only: pooled all rows (fresh)" in md
    assert "Report only: each lead (fresh)" in md
    assert "Report only: nights of -10.0 C (14.0 F) or lower (fresh)" in md
    assert "Report only: rule activity (fresh)" in md
    assert "## Limits" in md
    assert "\u2014" not in md
    assert all("--" not in line for line in md.splitlines() if not line.startswith(":---"))
    assert "blend" not in md.lower()

    # Second run refused without --again
    with pytest.raises(SystemExit):
        clv.run_fresh(again=False)
    assert len(seen_kept) == 1

    # Allowed with --again
    clv.run_fresh(again=True)
    assert len(seen_kept) == 2
