"""Offline marine-v1 checks. Positions and source shapes, synthetic values."""
import copy
import json
from pathlib import Path
import sys

import pytest
from jsonschema import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/scripts"))
import publish_marine as pub
from wxc.marine import channel as c

NOW = 1_800_000_000


def feature():
    return {"id": c.AREA["site"], "properties": {
        "lastUpdated": "2027-01-15T08:00:00Z", "area": {"value": {"en": "Douglas Channel"}},
        "regularForecast": {"issuedDatetimeUTC": "2027-01-15T07:00:00Z", "locations": [
            {"weatherCondition": {"wind": {"en": "SAMPLE wind"}}}]}, "warnings": {"locations": []}}}


def grid():
    return {"latitude": 53.83, "longitude": -128.83, "hourly_units": {
        **dict(zip(c.FIELDS, c.UNITS)), "time": "unixtime"}, "hourly": {
        **{k: [v] for k, v in zip(c.FIELDS, (10, 359, 20, 0, None))}, "time": [NOW]}}


def test_warning_identity_and_completeness():
    f = feature()
    assert c.parse_official(f, c.AREA, NOW)["complete"]
    f["properties"]["warnings"]["locations"] = [{"events": [
        {"name": {"en": "SAMPLE Gale warning"}, "status": {"en": "IN EFFECT"}}]}]
    assert c.parse_official(f, c.AREA, NOW)["events"][0]["name"] == "SAMPLE Gale warning"
    del f["properties"]["warnings"]["locations"][0]["events"][0]["status"]
    assert not c.parse_official(f, c.AREA, NOW)["complete"]
    del f["properties"]["warnings"]
    assert not c.parse_official(f, c.AREA, NOW)["complete"]
    f["id"] = "another-area"
    with pytest.raises(ValueError):
        c.parse_official(f, c.AREA, NOW)


def test_wrong_units_or_distant_air_grid():
    d = grid()
    d["hourly_units"]["visibility"] = "undefined"
    assert c.model_grid(d, "a", NOW, c.AREA)["hours"][0]["visibility"] is None
    d["hourly"]["visibility"] = [3]
    with pytest.raises(ValueError):
        c.model_grid(d, "a", NOW, c.AREA)
    d = grid()
    d["longitude"] += 3
    with pytest.raises(ValueError):
        c.model_grid(d, "a", NOW, c.AREA)


def test_blend_wraparound_cancellation_missing_and_expired_runs():
    a = c.model_grid(grid(), "a", NOW, c.AREA)
    b = copy.deepcopy(a)
    b["id"] = "b"
    b["hours"][0].update(direction=1, rain=None)
    row = c.blend([a, b], NOW)["hours"][0]
    assert (row["models"], row["direction"], row["rain"], row["visibility"]) == (["a", "b"], 0, 0, None)
    b["hours"][0]["direction"] = 179
    assert c.blend([a, b], NOW)["hours"][0]["direction"] is None
    assert c.blend([a], NOW + 20 * 3600)["hours"] == []


BUOY = """#YY MM DD hh mm WTMP WVHT WSPD GST WDIR
#yr mo dy hr mn degC m m/s m/s degT
2027 01 15 08 00 MM 0.4 5.0 MM 180"""


def test_buoy_missing_and_bad_units():
    obs = c.parse_buoy(BUOY, "46181")
    assert (obs["water"], obs["waves"], obs["gustMS"]) == (None, 0.4, None)
    with pytest.raises(ValueError):
        c.parse_buoy(BUOY.replace("degC", "degF"), "46181")


def test_publish_reuses_runs_and_keeps_last_success_with_original_clock(tmp_path):
    state, output = tmp_path / "state", tmp_path / "public/marine"
    calls = []

    def get(url, tries):
        if "static/meta" in url:
            return {"last_run_initialisation_time": NOW, "last_run_availability_time": NOW}
        calls.append(url)
        return grid()

    def read(url):
        return BUOY if "ndbc" in url else json.dumps(feature())

    first = pub.publish(state, output, now=NOW, get=get, read_url=read)
    validate(first, json.loads((ROOT / "docs/marine/marine-v1.schema.json").read_bytes()))
    assert len(calls) == 2
    assert first["official"]["complete"] and first["model"]["hours"]
    def offline(_):
        raise OSError()
    second = pub.publish(state, output, now=NOW+60, get=get, read_url=offline)
    assert len(calls) == 2
    assert second["official"]["checked"] == NOW and not second["official"]["complete"]
    assert second["buoy"] == first["buoy"]
    assert list(output.iterdir()) == [output / "douglas-channel.json"]
    assert second["tides"]["mode"] == "linkOnly"

    restored = tmp_path / "later-deployment"
    pub.restore(state, restored)
    assert (restored / "douglas-channel.json").read_bytes() == (output / "douglas-channel.json").read_bytes()


def test_official_wave_forecast_keeps_issued_text_and_source_clock():
    f = feature()
    f["properties"]["waveForecast"] = {"issuedDatetimeUTC": "2027-01-15T07:00:00Z",
        "locations": [{"weatherCondition": {"textSummary": {"en": "SAMPLE wave forecast."}}}]}
    wave = c.parse_official(f, c.AREA, NOW)["products"][-1]
    assert (wave["kind"], wave["lines"], wave["issued"]) == (
        "waveForecast", ["SAMPLE wave forecast."], c.epoch("2027-01-15T07:00:00Z"))


def test_older_eccc_response_cannot_resurrect_a_warning(tmp_path):
    old = feature()
    old["properties"]["lastUpdated"] = "2027-01-15T06:00:00Z"
    old["properties"]["warnings"] = {"locations": [{"events": [
        {"name": {"en": "SAMPLE ended warning"}, "status": {"en": "IN EFFECT"}}]}]}
    def refuse(*args, **kwargs):
        raise OSError()
    def run(data, when):
        return pub.publish(tmp_path / "state", tmp_path / "public", now=when, get=refuse,
                           read_url=lambda url: BUOY if "ndbc" in url else json.dumps(data))
    now = c.epoch("2027-01-15T10:00:00Z")
    run(feature(), now)
    doc = run(old, now + 3600)
    assert not doc["official"]["complete"]
    assert doc["official"]["checked"] == now
    assert doc["official"]["events"] == []


def test_credits_are_public_sources_only():
    from urllib.parse import urlparse
    from wxc.marine.channel import CREDITS
    hosts = {urlparse(url).hostname for _, url, _ in CREDITS}
    assert not any("kitimatlodge" in h for h in hosts)
    assert all(h.endswith((".gc.ca", ".gov", ".org", ".com", ".io", ".ca")) for h in hosts)
    assert "open-meteo.com" in hosts
