"""noaa_obs.py: the "now" block for a US place from api.weather.gov."""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import noaa_obs, obs  # noqa: E402
from wxc import publish as pb  # noqa: E402

SCHEMA = json.loads((ROOT / "docs" / "place-v1.schema.json").read_text())
# Real answer for Yuma MCAS (KNYL), fetched 23 Dec 2026 05:28 UTC, trimmed to the fields we read.
FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "nws-knyl-2026-12-23T0528Z.json").read_text())
NOW = int(dt.datetime(2026, 12, 23, 5, 28, tzinfo=dt.timezone.utc).timestamp())
PLACE = next(p for p in json.loads((ROOT / "config" / "places.json").read_text())["places"] if p["id"] == "yuma")


def run(tmp_path, payload=FIXTURE, now=NOW):
    seen = []

    def get(url, log=print):
        seen.append(url)
        if isinstance(payload, Exception):
            raise payload
        return copy.deepcopy(payload)
    return noaa_obs.fetch_now(PLACE, tmp_path, now=now, get=get, echo=lambda *a: None), seen


def test_real_answer_becomes_a_valid_now_block(tmp_path):
    b, urls = run(tmp_path)
    assert urls == ["https://api.weather.gov/stations/KNYL/observations?start=2026-12-22T06%3A00%3A00Z&limit=500"]
    jsonschema.validate(b, {**SCHEMA["properties"]["now"], "$defs": SCHEMA["$defs"]})
    assert b["observed_at"] == "2026-12-23T04:57:00Z"
    assert (b["temp"], b["dew_point"], b["humidity"]) == (12.8, -13.3, 15)
    assert (b["wind_kmh"], b["wind_dir_deg"], b["gust_kmh"]) == (13.0, 330, None)
    assert (b["pressure_kpa"], b["pressure_tendency"], b["pressure_change_3h_kpa"]) == (101.94, "rising", 0.28)
    assert (b["high_so_far"], b["low_so_far"]) == (17.8, 7.8)
    assert b["precip_1h_mm"] == 0.0
    assert b["precip_so_far_mm"] is None  # the feed misses hours: no total
    assert b["station"] == {"network": "NOAA", "id": "USW00003145", "name": "Yuma MCAS", "distance_km": 4.8}
    assert obs.load_now(tmp_path, PLACE) == b


def test_rain_is_measured_zero_only_when_the_gauge_reports():
    t = dt.datetime(2026, 12, 23, 4, 57, tzinfo=dt.timezone.utc)
    null = {"value": None, "qualityControl": "Z"}

    def rain(raw, value=null, at=t):
        return noaa_obs.rain_1h({"rawMessage": raw, "precipitationLastHour": value}, at)
    assert rain("KNYL 230457Z RMK AO2 SLP194") == 0.0
    assert rain("KNYL 230457Z RMK AO2 SLP194 P0012") is None
    assert rain("KNYL 230457Z RMK AO2 SLP194 PNO") is None
    assert rain("KNYL 230457Z RMK AO2 SLPNO") == 0.0
    assert rain("KNYL 230457Z RMK AO1") is None
    assert rain("") is None
    assert rain("KNYL 230457Z RMK AO2 P0012", {"value": 3.05, "qualityControl": "V"}) == 3.05
    assert rain("KNYL 230420Z RMK AO2", at=t.replace(minute=20)) is None


def test_failed_value_check_is_missing_not_shown(tmp_path):
    bad = copy.deepcopy(FIXTURE)
    bad["features"][0]["properties"]["windSpeed"]["qualityControl"] = "X"
    b, _ = run(tmp_path, bad)
    assert b["wind_kmh"] is None and b["wind_dir_deg"] is None


def test_a_refusal_or_an_older_answer_keeps_the_saved_block(tmp_path):
    first, _ = run(tmp_path)
    assert run(tmp_path, RuntimeError("down"))[0] is None
    assert run(tmp_path, {"features": None})[0] is None
    older = {"features": FIXTURE["features"][2:]}
    assert run(tmp_path, older)[0] is None
    assert obs.load_now(tmp_path, PLACE) == first


def test_a_far_station_is_not_shown(tmp_path):
    far = copy.deepcopy(FIXTURE)
    for f in far["features"]:
        f["geometry"]["coordinates"] = [-114.0, 32.65]
    assert run(tmp_path, far)[0] is None


def test_us_readings_are_credited_to_noaa_not_to_canada(tmp_path):
    import test_publish as tp
    store = tp.make_store(tmp_path)
    block, _ = run(tmp_path / "obs")
    place = {**tp.PLACE, "truth": {"network": "NOAA", "station_id": "USW00003145", "station": "Yuma MCAS"}}
    scores = json.loads((store / tp.PLACE["id"] / "scores.json").read_text())
    pulls = pb.load_pulls(store, place["id"], tp.CFG["deterministic_pool"], lambda *a: None)
    doc = pb.build(place, tp.CFG, scores, pulls, None, tp.NOW, block)
    texts = [c["text"] for c in doc["credits"]]
    assert noaa_obs.CREDIT["text"] in texts
    assert not any("Environment and Climate Change Canada" in t for t in texts)
