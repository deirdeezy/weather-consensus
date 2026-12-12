"""Offline checks for the registered current snow test."""
import sys
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import now_snow as ns  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("network"))


@pytest.mark.parametrize("term,truth", [
    ("Snow", "snow"), ("Rain", "precip"), ("Rain,Snow", "precip"),
    ("Snow Showers,Fog", "snow"), ("Rain Showers", "precip"),
    ("Flurries", "snow"), ("Snow Grains", "snow"), ("Ice Pellets", "snow"),
    ("Freezing Fog", "precip"), ("Hail", "precip"), ("Drizzle,Snow", "precip"),
    ("NA", None), (None, None), (" ", None), ("Fog", "dry"), ("Clear", "dry"),
])
def test_description(term, truth):
    assert ns.description(term) == truth


def test_detector():
    obs = pd.DataFrame({"TEMP": [-2, 1, 4, 0, 0, 0], "RELATIVE_HUMIDITY": [95, 100, 96, 94, 100, 99]})
    mm = pd.DataFrame({i: [.2, .3, .2, .2, .2 if i < 6 else .19, None] for i in range(9)})
    mm.loc[0, [6, 7, 8]] = [0, 0, None]
    rows = ns.detector(obs, mm)
    assert rows.chance.iloc[:5].tolist() == [75, 100, 100, 100, 67]
    assert rows.fires.tolist() == [True, True, True, False, False, False]
    assert rows.phase.dropna().tolist() == ["snow", "mixed", "rain"]


def test_pass_inclusive_and_separate_winters():
    winter = pd.DataFrame({"truth": ["dry"] * 10 + ["snow"] * 5,
                           "fires": [True] + [False] * 9 + [True] * 2 + [False] * 3})
    a, b = ns.sd.WINTERS
    rows = pd.concat([winter.assign(winter=w) for w in (a, b)], ignore_index=True)
    assert ns.verdict(rows) == (True, True, True)
    rows.loc[[0, 16], "fires"] = [False, True]
    assert ns.verdict(rows) == (True, True, False)
    rows.loc[[1, 10], "fires"] = [True, False]
    assert ns.verdict(rows) == (False, False, False)
    assert not ns.verdict(rows[rows.winter == b])[2]


def test_pages_and_swob_filter(monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    calls = []

    def get(url):
        q = parse_qs(urlsplit(url).query)
        assert q["clim_id-value"] == ["1068134"] and q["sortby"] == ["date_tm-value"]
        calls.append(int(q["offset"][0]))
        return {"numberMatched": 2, "features": [{"properties": {
            "clim_id-value": "1068134", "_is-minutely_obs-value": len(calls) == 1}}]}

    monkeypatch.setattr(ns.sd, "eccc_get", get)
    assert len(ns.recent_swob(*ns.sd.WINTERS["2024-25"])) == 1
    assert calls == [0, 1]


def test_offline_report(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(ns, "CACHE", tmp_path)
    monkeypatch.setattr(ns, "STORE", tmp_path)
    monkeypatch.setattr(ns, "OUT", tmp_path)
    cid = ns.sd.TERRACE_A
    (tmp_path / "stations.json").write_text(json.dumps({
        ns.PRIMARY: {"CLIMATE_IDENTIFIER": cid, "STATION_NAME": "TERRACE A"}}))
    for w, (a, b) in ns.sd.WINTERS.items():
        (tmp_path / f"{cid}_{w}.json").write_text(json.dumps([
            {"UTC_DATE": f"{a} 00:00:00", "WEATHER_ENG_DESC": "Snow", "TEMP": -2, "RELATIVE_HUMIDITY": 95},
            {"UTC_DATE": f"{a} 01:00:00", "WEATHER_ENG_DESC": "Fog", "TEMP": 1, "RELATIVE_HUMIDITY": 90}]))
    monkeypatch.setattr(ns, "precipitation", lambda name, w: pd.DataFrame(
        {"model": [.2, .2]}, index=pd.date_range(ns.sd.WINTERS[w][0], periods=2, freq="h", tz="UTC")))
    ns.run()
    report = (tmp_path / "results.md").read_text()
    assert "not available" in report and "FAIL" not in report
    assert "| Pooled | 2 | 2 | 2 | 7244 |" in report
    assert "| Pooled | 90% | 90% | 2/2 (100.00%) | 2/2 (100.00%) | 2/2 (100.00%)" in report
    assert len(pd.read_csv(tmp_path / "per_hour.csv")) == 7248
    (tmp_path / "recent.json").write_text((tmp_path / f"{cid}_{w}.json").read_text())
    (tmp_path / "swob.json").write_text(json.dumps([{ns.sa.TIME_KEY: f"{a}T00:00:00Z", ns.GAUGE: 0}]))
    ns.sa.save_records(tmp_path, "kitimat", [{"properties": {
        ns.sa.TIME_KEY: f"{a}T00:00:00Z", ns.GAUGE: .1, ns.GAUGE + "-data_flag-value": 1}}])
    gauges = ns.gauge_section()
    assert "1/1 (100.00%)" in gauges[-2]
    assert "0/1 (0.00%)" in gauges[-1]


def test_station_selection():
    def site(name, last="2026-12-09"):
        return dict(STATION_NAME=name, HAS_HOURLY_DATA="Y", HLY_LAST_DATE=last, STATION_TYPE="Aviation-Auto")

    ids = ns.stations({"old": site("PRINCE RUPERT A", "2005-01-21"), "airport": site("PRINCE RUPERT"),
                       "auto": site("SMITHERS"), "observer": site("SMITHERS A")})
    assert ids == {"Terrace A": "1068134", "Prince Rupert A": "airport", "Smithers A": "observer"}


def test_fetch_plan_and_resume(tmp_path, monkeypatch, capsys):
    from urllib.parse import parse_qs, urlsplit

    monkeypatch.setattr(ns, "CACHE", tmp_path)
    monkeypatch.setattr(ns, "STORE", tmp_path)
    catalog = {cid: dict(STATION_NAME=name.upper(), CLIMATE_IDENTIFIER=cid, HAS_HOURLY_DATA="Y",
                         HLY_LAST_DATE="2026-10-01", LATITUDE=540000000, LONGITUDE=-128000000)
               for cid, name in zip((ns.sd.TERRACE_A, "2", "3"), (ns.PRIMARY, *ns.OTHERS))}
    monkeypatch.setattr(ns.sd, "bc_stations", lambda: catalog)
    calls = []

    def forecast(url):
        q = parse_qs(urlsplit(url).query)
        assert q["hourly"] == [ns.PCP]
        times = pd.date_range(q["start_date"][0], periods=3624, freq="h")
        calls.append(url)
        return {"hourly": {"time": times.strftime("%Y-%m-%dT%H:%M").tolist(), ns.PCP: [None] * len(times)}}

    def station(url):
        calls.append(url)
        return {"features": []}

    monkeypatch.setattr(ns.om, "get_json", forecast)
    monkeypatch.setattr(ns.sd, "eccc_get", station)
    ns.fetch()
    assert capsys.readouterr().out.startswith("Open-Meteo estimate: 36 requests, 38.83 weighted.")
    assert len(calls) == 36 + 6 + 1 + 1
    calls.clear()
    ns.fetch()
    assert not calls
