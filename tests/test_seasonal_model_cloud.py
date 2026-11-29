"""Offline checks for the archived model/GOES comparison."""
import datetime as dt
import pytest
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/research/goes_cloud"))
import seasonal_model_cloud as m


def test_archived_cycles_and_dates_are_supported_and_pinned():
    entries = list(m.plan())
    assert len(entries) == 108
    assert {m.season(day) for day in m.dates()} == {"DJF", "MAM", "JJA", "SON"}
    for day, site, model, url in entries:
        query = parse_qs(urlsplit(url).query)
        issue = dt.datetime.fromisoformat(query["run"][0])
        assert dt.datetime.combine(day, dt.time()) - issue == dt.timedelta(hours=24)
        assert query["forecast_days"] == ["2"]
        assert "start_date" not in query
        if day < dt.date(2026, 4, 2):
            assert model == "ecmwf_ifs"


def test_station_phase_requires_unambiguous_wet_bulb_band():
    def obs(mm, air=None, dew=None, **flags):
        return {"PRECIP_AMOUNT": mm, "TEMP": air, "DEW_POINT_TEMP": dew, **flags}
    assert m.observed(obs(0), 70) == "partly"
    assert m.observed(obs(0.1), None) is None
    assert m.observed(obs(0.2, 4, 2), None) == "rain"
    assert m.observed(obs(0.2, 0.5, -1), None) == "snow"
    assert m.observed(obs(0.2, 1.8, 0.6), None) == "mixed"
    assert m.observed(obs(0.2, 3, 0), None) is None
    assert m.observed(obs(0.2, 4, 2, TEMP_FLAG="M"), None) is None
    assert m.observed(obs(0.2, 4, 5), None) is None


def test_condition_uses_project_wet_vote_snow_share_and_cloud_thresholds():
    dry = {"precipitation": 0, "snowfall": 0, "cloud_cover": 10}
    rain = {"precipitation": 1, "snowfall": 0.0, "cloud_cover": 40}
    snow = {"precipitation": 1, "snowfall": 0.7, "cloud_cover": 90}
    assert m.model_condition([dry, dry, rain]) == "clear"
    assert m.model_condition([rain]) == "rain"
    assert m.model_condition([snow, rain, dry]) == "mixed"
    assert m.model_condition([snow]) == "snow"
    assert m.model_condition([dict(snow, snowfall=None)]) is None


def test_station_utc_join_and_common_model_coverage(tmp_path, monkeypatch, capsys):
    day = dt.date(2026, 7, 18)
    monkeypatch.setattr(m, "dates", lambda: [day])
    valid = dt.datetime.combine(day, dt.time(12), dt.UTC)
    monkeypatch.setattr(m, "read_points", lambda *a, **k: ({valid: {"kitimat": 87, "terrace": 40}}, {}))
    issue = dt.datetime.combine(day - dt.timedelta(days=1), dt.time())
    values = {"time": [(issue + dt.timedelta(hours=i)).isoformat(timespec="minutes") for i in range(48)],
              "cloud_cover": [90] * 48, "precipitation": [1] * 48,
              "snowfall": [0.7] * 48, "weather_code": [71] * 48}
    units = {"time": "iso8601", "cloud_cover": "%", "precipitation": "mm",
             "snowfall": "cm", "weather_code": "wmo code"}
    urls = {(site, model): url for _, site, model, url in m.plan()}
    for site in ("kitimat", "terrace"):
        for model in m.MODELS:
            if site == "terrace" and model == "gem_seamless":
                continue
            m.save(m.file_for(tmp_path, day, site, model),
                   {"hourly": values, "hourly_units": units, "url": urls[site, model]})
    props = {"UTC_DATE": f"{day}T12:00:00", "TEMP": 0, "DEW_POINT_TEMP": -1, "PRECIP_AMOUNT": 1}
    m.save(m.file_for(tmp_path, day, "kitimat", "station"),
           {"requested_utc_day": str(day), "features": [{"properties": props}]})
    rows = m.score(tmp_path, tmp_path)
    [blend] = [r for r in rows if (r["site"], r["model"], r["metric"]) == ("kitimat", "median", "condition")]
    assert blend["correct"] == blend["n"] == 1 and blend["obs"] == {"snow": 1}
    assert all(r["cohort"] == "ifs" and r["metric"] == "sky" for r in rows if r["site"] == "terrace")
    with pytest.raises(ValueError, match="different point"):
        m.read_forecast(m.file_for(tmp_path, day, "kitimat", "ecmwf_ifs"), day, urls["terrace", "ecmwf_ifs"])
    with pytest.raises(ValueError, match="archive endpoint"):
        m.read_forecast(m.file_for(tmp_path, day, "kitimat", "ecmwf_ifs"), day,
                        urls["kitimat", "ecmwf_ifs"].replace("single-runs-api.", "archive-api."))
    audit = m.inventory(tmp_path)
    assert audit["missing"] == [[str(day), "terrace", "gem_seamless"]]
    assert audit["station_hours"] == 1 and audit["model_files"] == 5
    assert not audit["missing_values_at_sampled_times"]
    m.report_tables(tmp_path, tmp_path)
    tables = capsys.readouterr().out
    assert "| Kitimat | JJA | Three-model median | 1 | 1/1 | 1/1 | 3.0 | 1/1 | 1/1 |" in tables
    assert "| JJA | Three-model median | 1/1 | 0 | 1/1 | 1/1 | snow 1 |" in tables
    record = {"hourly": values, "hourly_units": units}
    m.validate_hours(record, day)
    with pytest.raises(ValueError, match="units"):
        m.validate_hours(dict(record, hourly_units={}), day)
    with pytest.raises(ValueError, match="series"):
        m.validate_hours(dict(record, hourly=dict(values, time=values["time"][1:])), day)
    with pytest.raises(ValueError, match="series"):
        m.validate_hours(dict(record, hourly=dict(values, snowfall=[])), day)


def test_station_fetch_selects_utc_day_across_local_standard_day(monkeypatch, tmp_path):
    day = dt.date(2026, 7, 18)
    monkeypatch.setattr(m, "dates", lambda: [day])
    times = ("2026-07-17T22:00:00", "2026-07-18T00:00:00", "2026-07-18T23:00:00", "2026-07-19T00:00:00")
    features = [{"properties": {"UTC_DATE": t, "CLIMATE_IDENTIFIER": "1064324"}} for t in times]
    urls = []
    def receive(url):
        urls.append(url)
        return {"numberMatched": len(features), "features": features}, None
    monkeypatch.setattr(m, "get", receive)
    m.stations(tmp_path)
    m.stations(tmp_path)
    assert len(urls) == 1
    assert parse_qs(urlsplit(urls[0]).query)["datetime"][0].startswith("2026-07-17")
    payload = m.json.loads(m.file_for(tmp_path, day, "kitimat", "station").read_bytes())
    assert [f["properties"]["UTC_DATE"] for f in payload["features"]] == list(times[1:3])
