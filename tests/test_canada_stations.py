import datetime as dt
import gzip
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "backend/scripts"
sys.path.insert(0, str(SCRIPTS))
import canada_stations as cs  # noqa: E402

_REPLAY_SPEC = importlib.util.spec_from_file_location("replay_archive", SCRIPTS / "replay_archive.py")
replay = importlib.util.module_from_spec(_REPLAY_SPEC)
_REPLAY_SPEC.loader.exec_module(replay)

DAY = dt.date(2026, 12, 20)


def swob_feature(msc_id, name, province, lat, lon, elev=100.0, provider="MSC"):
    coords = [lon, lat] if elev is None else [lon, lat, elev]
    return {
        "type": "Feature",
        "id": str(msc_id),
        "geometry": {"type": "Point", "coordinates": coords},
        "properties": {
            "msc_id": str(msc_id),
            "name": name,
            "data_provider": provider,
            "province_territory": province,
        },
    }


def daily_feature(cid, prov, day):
    return {
        "type": "Feature",
        "id": f"{cid}.{day}",
        "geometry": {"type": "Point", "coordinates": [-114.0, 51.1]},
        "properties": {
            "CLIMATE_IDENTIFIER": cid,
            "PROVINCE_CODE": prov,
            "LOCAL_DATE": f"{day} 00:00:00",
            "MAX_TEMPERATURE": -2.5,
            "MIN_TEMPERATURE": -11.0,
            "TOTAL_PRECIPITATION": 1.2,
        },
    }


def make_answers(swob_pages=None, daily_overrides=None, days=14):
    if swob_pages is None:
        swob_pages = {
            cs.ECCC_STATIONS: json.dumps({
                "type": "FeatureCollection",
                "numberMatched": 5,
                "numberReturned": 5,
                "features": [
                    swob_feature("1064324", "KITIMAT FOREST AVE", "British Columbia", 54.05, -128.63, 98.0, "MSC"),
                    swob_feature("3031094", "CALGARY INTL CS", "Alberta", 51.1093, -114.0003, 1082.9, "MSC"),
                    swob_feature("3031093", "CALGARY NAV", "Alberta", 51.11, -114.01, 1084.0, "NAV CANADA"),
                    swob_feature("3039999", "PARTNER SITE", "Alberta", 52.0, -114.0, 900.0, "Alberta Agriculture"),
                    swob_feature("7025250", "MONTREAL INTL", "Québec", 45.47, -73.74, 36.0, "MSC"),
                ],
                "links": [],
            }).encode()
        }
    answers = dict(swob_pages)
    for prov in cs.PROVINCES:
        for back in range(1, days + 1):
            d = DAY - dt.timedelta(days=back)
            url = cs.eccc_url(prov, d)
            answers[url] = json.dumps({
                "type": "FeatureCollection",
                "numberMatched": 1,
                "numberReturned": 1,
                "features": [daily_feature(f"{prov}001", prov, d)],
                "links": [],
            }).encode()
    if daily_overrides:
        answers.update(daily_overrides)
    return answers


def test_provinces_exclude_bc():
    assert "BC" not in cs.PROVINCES
    assert len(cs.PROVINCES) == 12
    assert set(cs.PROVINCES) == {"AB", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}


def test_msc_filter_and_bc_excluded(tmp_path):
    answers = make_answers()
    requested = []

    def get(url):
        requested.append(url)
        return answers[url]

    assert cs.run(tmp_path, DAY, get=get, sleep=lambda _: None) == 0

    # Never request BC from climate-daily
    for url in requested:
        qs = parse_qs(urlsplit(url).query)
        assert qs.get("PROVINCE_CODE") != ["BC"]

    stations_doc = json.loads((tmp_path / "stations.json").read_text())
    assert stations_doc["version"] == 1
    stations = stations_doc["stations"]
    assert [s["id"] for s in stations] == ["eccc-3031094", "eccc-7025250"]
    assert [s["province"] for s in stations] == ["AB", "QC"]
    assert stations[0]["name"] == "CALGARY INTL CS"
    assert stations[0]["elevation_m"] == 1082.9

    # One gzipped file per province per day for the last 14 days, saved as sent
    for prov in cs.PROVINCES:
        for back in range(1, 15):
            d = DAY - dt.timedelta(days=back)
            p = tmp_path / "daily" / str(DAY) / "eccc" / prov / f"{d}.json.gz"
            assert p.is_file()
            raw = p.read_bytes()
            assert raw[4:8] == bytes(4)  # mtime=0
            assert gzip.decompress(raw) == answers[cs.eccc_url(prov, d)]
    assert not list(tmp_path.rglob("*.part"))


def test_paging_follows_next_links_and_offset(tmp_path):
    d_next = DAY - dt.timedelta(days=1)
    d_offset = DAY - dt.timedelta(days=2)
    url_next_1 = cs.eccc_url("ON", d_next)
    url_next_2 = url_next_1 + "&offset=1"
    url_next_3 = url_next_1 + "&offset=2"

    url_off_1 = cs.eccc_url("QC", d_offset)
    url_off_2 = cs.eccc_url("QC", d_offset, offset=2)

    swob_p2 = cs.ECCC_STATIONS + "&offset=1"
    swob_pages = {
        cs.ECCC_STATIONS: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 2,
            "numberReturned": 1,
            "features": [swob_feature("3031094", "CALGARY", "Alberta", 51.1, -114.0, 1080.0, "MSC")],
            "links": [{"rel": "next", "href": swob_p2}],
        }).encode(),
        swob_p2: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 2,
            "numberReturned": 1,
            "features": [swob_feature("6105978", "OTTAWA CDA RCS", "Ontario", 45.38, -75.72, 79.0, "MSC")],
            "links": [],
        }).encode(),
    }

    overrides = {
        # 3 pages via rel="next" (even with bogus numberMatched on later page)
        url_next_1: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 3,
            "numberReturned": 1,
            "features": [daily_feature("ON1", "ON", d_next)],
            "links": [{"rel": "next", "href": url_next_2}],
        }).encode(),
        url_next_2: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 1,
            "numberReturned": 1,
            "features": [daily_feature("ON2", "ON", d_next)],
            "links": [{"rel": "next", "href": url_next_3}],
        }).encode(),
        url_next_3: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 1,
            "numberReturned": 1,
            "features": [daily_feature("ON3", "ON", d_next)],
            "links": [],
        }).encode(),
        # 2 pages via offset fallback (no rel="next" link)
        url_off_1: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 3,
            "numberReturned": 2,
            "features": [daily_feature("QC1", "QC", d_offset), daily_feature("QC2", "QC", d_offset)],
            "links": [],
        }).encode(),
        url_off_2: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 3,
            "numberReturned": 1,
            "features": [daily_feature("QC3", "QC", d_offset)],
            "links": [],
        }).encode(),
    }

    answers = make_answers(swob_pages=swob_pages, daily_overrides=overrides)
    assert cs.run(tmp_path, DAY, get=answers.__getitem__, sleep=lambda _: None) == 0

    # Both swob pages captured
    stations = json.loads((tmp_path / "stations.json").read_text())["stations"]
    assert [s["id"] for s in stations] == ["eccc-3031094", "eccc-6105978"]

    # All 3 pages via next link merged into one file
    on_doc = json.loads(gzip.decompress((tmp_path / "daily" / str(DAY) / "eccc/ON" / f"{d_next}.json.gz").read_bytes()))
    assert [f["properties"]["CLIMATE_IDENTIFIER"] for f in on_doc["features"]] == ["ON1", "ON2", "ON3"]

    # All 2 pages via offset merged into one file
    qc_doc = json.loads(gzip.decompress((tmp_path / "daily" / str(DAY) / "eccc/QC" / f"{d_offset}.json.gz").read_bytes()))
    assert [f["properties"]["CLIMATE_IDENTIFIER"] for f in qc_doc["features"]] == ["QC1", "QC2", "QC3"]


def test_merge_within_1km_and_replay_points_format(tmp_path):
    # Station A and B are ~0.45 km apart; Station C is ~1.5 km north of A; Station D is far away
    stations = [
        {"id": "eccc-200", "network": "eccc", "name": "B", "province": "ON", "lat": 45.404, "lon": -75.700, "elevation_m": 80.0},
        {"id": "eccc-100", "network": "eccc", "name": "A", "province": "ON", "lat": 45.400, "lon": -75.700, "elevation_m": 79.0},
        {"id": "eccc-300", "network": "eccc", "name": "C", "province": "ON", "lat": 45.414, "lon": -75.700, "elevation_m": 85.0},
        {"id": "eccc-400", "network": "eccc", "name": "D", "province": "AB", "lat": 51.100, "lon": -114.000, "elevation_m": 1080.0},
    ]
    assert cs.haversine_km(45.400, -75.700, 45.404, -75.700) < 1.0
    assert cs.haversine_km(45.400, -75.700, 45.414, -75.700) > 1.0

    merged = cs.merge_points(stations, km=1.0)
    assert [p["id"] for p in merged] == ["eccc-100", "eccc-300", "eccc-400"]
    assert merged[0]["station_ids"] == ["eccc-100", "eccc-200"]
    assert merged[1]["station_ids"] == ["eccc-300"]
    assert merged[2]["station_ids"] == ["eccc-400"]

    # End-to-end check that points-ca-v1.json is accepted directly by replay_archive.load_points
    swob_pages = {
        cs.ECCC_STATIONS: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 4,
            "numberReturned": 4,
            "features": [
                swob_feature("100", "A", "Ontario", 45.400, -75.700, 79.0, "MSC"),
                swob_feature("200", "B", "Ontario", 45.404, -75.700, 80.0, "MSC"),
                swob_feature("300", "C", "Ontario", 45.414, -75.700, 85.0, "MSC"),
                swob_feature("400", "D", "Alberta", 51.100, -114.000, 1080.0, "MSC"),
            ],
            "links": [],
        }).encode()
    }
    answers = make_answers(swob_pages=swob_pages)
    assert cs.run(tmp_path, DAY, get=answers.__getitem__, sleep=lambda _: None) == 0

    points_file = tmp_path / "points-ca-v1.json"
    places_file = tmp_path / "places.json"
    places_file.write_text(json.dumps({"places": [{"id": "ottawa", "lat": 45.4215, "lon": -75.6972}]}))
    loaded = replay.load_points(SimpleNamespace(places=places_file, stations=points_file))
    assert [p["id"] for p in loaded] == ["eccc-100", "eccc-300", "eccc-400", "ottawa"]


def test_stations_never_removed_and_points_v1_stays_fixed(tmp_path):
    answers1 = make_answers()
    assert cs.run(tmp_path, DAY, get=answers1.__getitem__, sleep=lambda _: None) == 0
    v1_before = (tmp_path / "points-ca-v1.json").read_bytes()

    # Day 2: one previous station disappears from swob-stations, one new station appears
    swob_day2 = {
        cs.ECCC_STATIONS: json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 1,
            "numberReturned": 1,
            "features": [swob_feature("8202250", "HALIFAX", "Nova Scotia", 44.65, -63.57, 30.0, "MSC")],
            "links": [],
        }).encode()
    }
    answers2 = make_answers(swob_pages=swob_day2)
    assert cs.run(tmp_path, DAY, get=answers2.__getitem__, sleep=lambda _: None) == 0

    stations = json.loads((tmp_path / "stations.json").read_text())["stations"]
    assert [s["id"] for s in stations] == ["eccc-3031094", "eccc-7025250", "eccc-8202250"]
    assert (tmp_path / "points-ca-v1.json").read_bytes() == v1_before


def test_history_resumable_and_polite_pacing(tmp_path):
    answers = make_answers(days=16)
    sleeps = []
    calls = []
    now = [100.0]

    def clock():
        return now[0]

    def fake_sleep(sec):
        sleeps.append(sec)
        now[0] += sec

    def get(url):
        calls.append(url)
        return answers[url]

    assert cs.run(tmp_path, DAY, get=get, history=True, history_days=16, sleep=fake_sleep, clock=clock) == 0
    # 1 swob + 12 provinces * 16 days = 193 unique requests (no double-fetch for overlapping 14 days)
    assert len(calls) == 1 + 12 * 16
    assert len(sleeps) == len(calls) - 1
    assert all(s == pytest.approx(cs.REQUEST_DELAY) for s in sleeps)

    # History files exist for all 16 days; daily files exist for last 14 days
    assert (tmp_path / "history/eccc/AB" / f"{DAY - dt.timedelta(days=16)}.json.gz").is_file()
    assert (tmp_path / "daily" / str(DAY) / "eccc/AB" / f"{DAY - dt.timedelta(days=14)}.json.gz").is_file()

    # Second history run skips already-saved history files outside the daily 14-day window
    calls.clear()
    assert cs.run(tmp_path, DAY, get=get, history=True, history_days=16, sleep=fake_sleep, clock=clock) == 0
    assert len(calls) == 1 + 12 * 14


def test_fetch_user_agent_and_retries(monkeypatch):
    seen_cmds = []
    waits = []

    def fake_run(cmd, capture_output=True):
        seen_cmds.append(cmd)
        if len(seen_cmds) < 3:
            return SimpleNamespace(returncode=28, stdout=b"", stderr=b"timeout")
        return SimpleNamespace(returncode=0, stdout=b"{}", stderr=b"")

    monkeypatch.setattr(cs.subprocess, "run", fake_run)
    assert cs.fetch("https://api.weather.gc.ca/test", sleep=waits.append) == b"{}"
    assert len(seen_cmds) == 3
    assert waits == [20, 40]
    ua_index = seen_cmds[0].index("--user-agent")
    assert seen_cmds[0][ua_index + 1] == cs.USER_AGENT


def test_bad_province_day_isolated_and_empty_day_allowed(tmp_path):
    d_bad = DAY - dt.timedelta(days=1)
    d_empty = DAY - dt.timedelta(days=2)
    overrides = {
        cs.eccc_url("AB", d_bad): b"<html>503 busy</html>",
        cs.eccc_url("NU", d_empty): json.dumps({
            "type": "FeatureCollection",
            "numberMatched": 0,
            "numberReturned": 0,
            "features": [],
            "links": [],
        }).encode(),
    }
    answers = make_answers(daily_overrides=overrides)
    logs = []
    assert cs.run(tmp_path, DAY, get=answers.__getitem__, sleep=lambda _: None, log=logs.append) == 1
    assert not (tmp_path / "daily" / str(DAY) / "eccc/AB" / f"{d_bad}.json.gz").exists()
    assert (tmp_path / "daily" / str(DAY) / "eccc/ON" / f"{d_bad}.json.gz").is_file()
    empty_doc = json.loads(gzip.decompress((tmp_path / "daily" / str(DAY) / "eccc/NU" / f"{d_empty}.json.gz").read_bytes()))
    assert empty_doc["features"] == []
    assert f"daily/AB/{d_bad}" in logs[-1]
