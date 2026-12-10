"""Offline marine-v1 checks. Positions and source shapes, synthetic values."""
import copy
from datetime import datetime, timezone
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


def test_blend_gust_takes_max():
    a = c.model_grid(grid(), "a", NOW, c.AREA)
    b = copy.deepcopy(a)
    b["id"] = "b"
    b["hours"][0].update(wind=20, gust=35.126)
    row = c.blend([a, b], NOW)["hours"][0]
    assert (row["wind"], row["gust"]) == (15, 35.13)
    b["hours"][0]["gust"] = None
    assert c.blend([a, b], NOW)["hours"][0]["gust"] == 20
    a["hours"][0]["gust"] = None
    assert c.blend([a, b], NOW)["hours"][0]["gust"] is None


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
            return {"last_run_initialisation_time": NOW - 600, "last_run_availability_time": NOW - 600}  # R2.3: 10 min wait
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
    second = pub.publish(state, output, now=NOW+60, get=get, read_url=offline, sleep=lambda s: None)
    assert len(calls) == 2
    assert second["official"] == first["official"]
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
        return pub.publish(tmp_path / "state", tmp_path / "public", now=when, get=refuse, sleep=lambda s: None,
                           read_url=lambda url: BUOY if "ndbc" in url else json.dumps(data))
    now = c.epoch("2027-01-15T10:00:00Z")
    run(feature(), now)
    doc = run(old, now + 3600)
    assert doc["official"]["checked"] == now
    assert doc["official"]["events"] == []


def test_credits_are_public_sources_only():
    from urllib.parse import urlparse
    from wxc.marine.channel import CREDITS
    hosts = {urlparse(url).hostname for _, url, _ in CREDITS}
    assert not any("kitimatlodge" in h for h in hosts)
    assert all(h.endswith((".gc.ca", ".gov", ".org", ".com", ".io", ".ca")) for h in hosts)
    assert "open-meteo.com" in hosts


# To-do #84: the real ECCC response (api.weather.gc.ca/collections/marineweather-realtime/items/m0000152?f=json,
# saved 5 Dec 2026). ECCC answers from more than one server: the same bulletin came back with lastUpdated a few
# seconds apart (data-branch history: 23:01:45 then 23:01:48, 17:39:16 then 17:39:17, 09:34:00 then 09:34:02 UTC).
REAL = ROOT / "tests/fixtures/eccc_marine/m0000152-2026-12-05T1129Z.json"


def real(seconds_earlier=0):
    f = json.loads(REAL.read_bytes())
    stamp = c.epoch(f["properties"]["lastUpdated"]) - seconds_earlier
    f["properties"]["lastUpdated"] = datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f


def run_real(tmp_path, copies, when, sleeps=None):
    answers = iter(copies)

    def read(url):
        if "ndbc" in url:
            return BUOY
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer)

    def refuse(*args, **kwargs):
        raise OSError()
    return pub.publish(tmp_path / "state", tmp_path / "public", now=when, get=refuse, read_url=read,
                       sleep=(sleeps.append if sleeps is not None else lambda s: None))


def test_real_eccc_bulletin_with_no_warnings_is_complete():
    b = c.parse_official(real(), c.AREA, NOW)
    assert b["complete"] and b["events"] == [] and b["products"]


def test_same_bulletin_from_a_server_a_second_behind_is_a_complete_check(tmp_path):
    first = c.epoch(real()["properties"]["lastUpdated"]) + 3600
    run_real(tmp_path, [real()], first)
    doc = run_real(tmp_path, [real(seconds_earlier=1)], first + 3600)
    assert doc["official"]["complete"]
    assert doc["official"]["checked"] == first + 3600
    assert doc["official"]["updated"] == c.epoch(real()["properties"]["lastUpdated"])


def test_failed_fetch_is_retried(tmp_path):
    when = c.epoch(real()["properties"]["lastUpdated"]) + 3600
    sleeps = []
    doc = run_real(tmp_path, [OSError("refused"), ValueError("truncated"), real()], when, sleeps)
    assert doc["official"]["complete"] and doc["official"]["checked"] == when
    assert len(sleeps) == 2


def test_failed_check_keeps_last_verified_result_and_its_check_time(tmp_path):
    first = c.epoch(real()["properties"]["lastUpdated"]) + 600
    good = run_real(tmp_path, [real()], first)["official"]
    doc = run_real(tmp_path, [OSError()] * pub.OFFICIAL_TRIES, first + 3600)
    # Not called incomplete: the app works out from `checked` how long it stays usable (90 minutes, as on land).
    assert doc["official"] == good


def test_different_bulletin_with_an_older_clock_is_still_refused(tmp_path):
    changed = real(seconds_earlier=1)
    changed["properties"]["warnings"] = {"locations": [{"events": [
        {"name": {"en": "SAMPLE gale warning"}, "status": {"en": "IN EFFECT"}}]}]}
    far = real(seconds_earlier=3600)
    first = c.epoch(real()["properties"]["lastUpdated"]) + 600
    good = run_real(tmp_path, [real()], first)["official"]
    doc = run_real(tmp_path, [changed, far, changed], first + 3600)
    assert doc["official"] == good
