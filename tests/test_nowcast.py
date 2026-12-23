"""Current condition from measurements first, the "now" log and its nightly
scores (owner decision, 28 Nov 2026). backend/wxc/obs.py precip_now and
backend/wxc/nowcast.py."""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import nowcast as nc  # noqa: E402
from wxc import obs  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc import swob_archive as sa  # noqa: E402

T0 = dt.datetime(2026, 11, 28, 4, 40, tzinfo=dt.timezone.utc)
NOW = int(T0.timestamp())


def minute(t: dt.datetime, gauge=0.0, gauge_flag=1, tip=0.0, wb=5.0, air=6.0):
    return {"date_tm-value": t.strftime("%Y-%m-%dT%H:%M:00.000Z"), "_is-minutely_obs-value": True,
            "pcpn_amt_pst10mts": gauge, "pcpn_amt_pst10mts-data_flag-value": gauge_flag,
            "rnfl_amt_pst1mt": tip, "rnfl_amt_pst1mt-qa": 100,
            "wetblb_temp": wb, "wetblb_temp-data_flag-value": 1, "air_temp": air, "air_temp-qa": 100}


def minutes(n=15, end=T0, **kw):
    return [minute(end - dt.timedelta(minutes=k), **kw) for k in range(n)]


# --- precipitating now, measured -------------------------------------------------

def test_dry_gauge_and_bucket_mean_not_falling():
    p = obs.precip_now(minutes(), None, NOW)
    assert p["falling"] is False and p["phase"] is None
    assert p["gauge_10min_mm"] == 0.0 and p["rain_gauge_10min_mm"] == 0.0


def test_gauge_0_1_mm_in_10_minutes_means_falling():
    recs = minutes()
    recs[0]["pcpn_amt_pst10mts"] = 0.1
    p = obs.precip_now(recs, None, NOW)
    assert p["falling"] is True and p["phase"] == "rain"  # wet-bulb 5 deg C


def test_one_bucket_tip_in_the_last_10_minutes_means_falling():
    recs = minutes()
    recs[4]["rnfl_amt_pst1mt"] = 0.2
    p = obs.precip_now(recs, None, NOW)
    assert p["falling"] is True and p["rain_gauge_10min_mm"] == 0.2


def test_lone_bucket_tip_in_the_cold_with_a_dry_weighing_gauge_is_not_falling():
    # Live Kitimat 21 Dec 2026 22:11 UTC: 0.2 mm tip, weighing gauge 0.0, wet bulb -3.7, clear sky.
    recs = minutes(wb=-3.7, air=-3.0)
    recs[4]["rnfl_amt_pst1mt"] = 0.2
    p = obs.precip_now(recs, None, NOW)
    assert p["falling"] is False and p["phase"] is None and p["rain_gauge_10min_mm"] == 0.2


def test_cold_tip_still_counts_when_the_weighing_gauge_is_unreadable():
    recs = minutes(wb=-3.7, air=-3.0)
    for r in recs:
        r["pcpn_amt_pst10mts-data_flag-value"] = 4
    recs[4]["rnfl_amt_pst1mt"] = 0.2
    assert obs.precip_now(recs, None, NOW)["falling"] is True


def test_cold_weighing_gauge_still_means_snow():
    recs = minutes(wb=-3.7, air=-3.0)
    recs[0]["pcpn_amt_pst10mts"] = 0.1
    p = obs.precip_now(recs, None, NOW)
    assert p["falling"] is True and p["phase"] == "snow"


def test_a_tip_older_than_10_minutes_does_not_count():
    recs = minutes()
    recs[12]["rnfl_amt_pst1mt"] = 0.2
    assert obs.precip_now(recs, None, NOW)["falling"] is False


def test_incomplete_gauge_value_is_not_used():
    recs = minutes()
    recs[0].update({"pcpn_amt_pst10mts": 0.5, "pcpn_amt_pst10mts-data_flag-value": 4})
    p = obs.precip_now(recs, None, NOW)
    assert p["gauge_10min_mm"] is None and p["falling"] is False  # the bucket still says dry


def test_neither_gauge_readable_is_unknown_not_dry():
    recs = minutes(n=3)
    recs[0]["pcpn_amt_pst10mts-data_flag-value"] = 4
    p = obs.precip_now(recs, None, NOW)
    assert p["falling"] is None and p["rain_gauge_10min_mm"] is None


def test_no_minute_record_in_the_last_20_minutes_gives_no_precip_now():
    old = minutes(end=T0 - dt.timedelta(minutes=25))
    assert obs.precip_now(old, None, NOW) is None
    assert obs.precip_now([], None, NOW) is None


@pytest.mark.parametrize("wb, air, tip, want", [
    (2.0, 3.0, 0.0, "rain"), (0.5, 1.0, 0.0, "snow"), (0.4, 0.5, 0.2, "mixed"),
    (1.0, 2.0, 0.0, "mixed"), (1.0, 2.0, 0.2, "rain"),
    (None, 5.0, 0.0, "rain"), (None, -1.0, 0.0, "snow"), (None, 2.0, 0.0, None)])
def test_phase_from_wet_bulb_then_air_temperature(wb, air, tip, want):
    assert obs.phase_of(wb, air, tip >= 0.2) == want


def test_wet_bulb_falls_back_to_the_hourly_record():
    recs = minutes(gauge=0.3)
    for r in recs:
        r.pop("wetblb_temp")
    p = obs.precip_now(recs, {"wetblb_temp": 0.2, "wetblb_temp-data_flag-value": 1}, NOW)
    assert p["wet_bulb"] == 0.2 and p["wet_bulb_from"] == "hourly" and p["phase"] == "snow"


def test_now_block_values_are_unchanged_and_gain_precip_now(tmp_path):
    fixture = json.loads((ROOT / "tests" / "fixtures" / "swob-kitimat-2026-11-25T2140Z.json").read_text())
    place = {"id": "kitimat", "lat": 54.0536, "lon": -128.6336,
             "obs_station": {"network": "ECCC", "climate_id": "1064324", "name": "Kitimat Forest Ave"}}
    now = int(dt.datetime(2026, 11, 25, 21, 40, tzinfo=dt.timezone.utc).timestamp())
    feats = [f["properties"] for f in fixture["features"]]
    before = obs.build_now(feats, fixture["features"][-1]["geometry"], place, place["obs_station"], now)
    m = minute(dt.datetime(2026, 11, 25, 21, 39, tzinfo=dt.timezone.utc), gauge=0.2)
    m.update({"clim_id-value": "1064324", "data_pvdr-value": "MSC"})
    after = obs.build_now(feats, fixture["features"][-1]["geometry"], place, place["obs_station"], now,
                          None, [m])
    assert {k: v for k, v in after.items() if k != "precip_now"} == \
           {k: v for k, v in before.items() if k != "precip_now"}
    assert after["precip_now"]["falling"] is True


# --- forecast fill and the condition ---------------------------------------------------

def src(temp, precip, cloud, snow=0.0, run=NOW - 6 * 3600, hours=range(0, 12)):
    base = T0.replace(minute=0)
    keys = [(base + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in hours]
    return {"run_unix": run, "temp": {k: temp for k in keys}, "precip": {k: precip for k in keys},
            "cloud": {k: cloud for k in keys}, "snowfall": {k: snow for k in keys}}


SOURCES = {"a": src(5.0, 0.0, 20), "b": src(6.0, 0.0, 90), "c": src(9.0, 0.5, 95)}


def test_forecast_hour_takes_the_median_of_the_sources():
    fc = nc.forecast_hour(SOURCES, (T0.replace(minute=0) + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:00"))
    assert fc["temp"] == 6.0 and fc["cloud"] == 90 and fc["chance"] == 33 and fc["wet"] is False


def test_snow_share_sets_the_forecast_phase():
    s = {k: src(-1.0, 1.0, 100, snow=0.7) for k in "abc"}  # 0.7 cm = 1 mm water
    fc = nc.forecast_hour(s, T0.replace(minute=0).strftime("%Y-%m-%dT%H:00"))
    assert fc["wet"] is True and fc["phase"] == "snow"


def block(falling=False, phase=None, gauge=0.0, bucket=0.0, wb=None, air=None):
    pn = {"observed_at": "2026-11-28T04:40:00Z", "falling": falling, "phase": phase,
          "gauge_10min_mm": gauge, "rain_gauge_10min_mm": bucket}
    if wb is not None:
        pn["wet_bulb"] = wb
    if air is not None:
        pn["air_temp"] = air
    return {"temp": 5.7, "humidity": 91, "precip_1h_mm": 0.0, "dew_point": None,
            "precip_now": pn}


def test_dry_now_takes_its_sky_from_the_forecast_and_says_so():
    out = nc.with_condition(block(), SOURCES, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "cloudy" and c["falling"] is False and c["cloud_pct"] == 90
    assert "override" not in c
    assert b["falling"] == "measured" and b["cloud_pct"] == "forecast" and b["condition"] == "forecast"
    assert b["temp"] == "measured" and "dew_point" not in b  # null values have no basis


def test_kitimat_21_dec_cold_tip_with_dry_models_shows_clear():
    # Live Kitimat 21 Dec 2026: 0.2 mm tip, weighing gauge 0.0, wet bulb -3.7 C, air -3.0 C,
    # models 19% cloud, 0 mm, 0% chance.
    recs = minutes(wb=-3.7, air=-3.0)
    recs[4]["rnfl_amt_pst1mt"] = 0.2
    pn = obs.precip_now(recs, None, NOW)
    dry_clear = {k: src(-3.0, 0.0, 19) for k in "abc"}
    out = nc.with_condition({"temp": -3.0, "humidity": 75, "precip_now": pn}, dry_clear, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "clear" and c["falling"] is False and c["phase"] is None
    assert b["falling"] == "measured" and "override" not in c

    # Even if the weighing gauge were unreadable so obs.py left falling=True on the lone cold tip,
    # the two-signal rule overrides it and records the override.
    for r in recs:
        r["pcpn_amt_pst10mts-data_flag-value"] = 4
    pn_no_gauge = obs.precip_now(recs, None, NOW)
    assert pn_no_gauge["falling"] is True
    out2 = nc.with_condition({"temp": -3.0, "humidity": 75, "precip_now": pn_no_gauge}, dry_clear, NOW)
    c2, b2 = out2["condition"], out2["basis"]
    assert c2["class"] == "clear" and c2["falling"] is False and c2["phase"] is None
    assert b2["falling"] == "unconfirmed" and b2["condition"] == "forecast"
    assert c2["override"] == {"said": "mixed", "by": "bucket", "missing": "gauge, models"}

    # With P1 station values (as at Kitimat live), minute wet-bulb -3.7 C would have said snow.
    c3, b3 = nc.condition(
        {"temp": -3.0, "humidity": 75, "precip_now": pn_no_gauge},
        {"wet": False, "chance": 0, "precip_mm": 0.0, "cloud": 19},
        station_values={"temp": -3.0, "humidity": 75},
    )
    assert c3["class"] == "clear" and c3["falling"] is False and b3["falling"] == "unconfirmed"
    assert c3["override"] == {"said": "snow", "by": "bucket", "missing": "gauge, models"}


def test_single_light_gauge_with_dry_models_is_overridden_to_sky():
    dry_clear = {k: src(-3.0, 0.0, 19) for k in "abc"}
    out = nc.with_condition(block(True, "snow", gauge=0.2, bucket=0.0, wb=-3.0), dry_clear, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "clear" and c["falling"] is False and c["phase"] is None
    assert b["falling"] == "unconfirmed" and b["condition"] == "forecast"
    assert c["override"] == {"said": "snow", "by": "gauge", "missing": "bucket, models"}


def test_gauge_and_wet_models_confirm_snow():
    wet_snow = {k: src(-2.0, 0.5, 100, snow=0.4) for k in "abc"}
    out = nc.with_condition(block(True, "snow", gauge=0.1, bucket=0.0, wb=-2.5), wet_snow, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "snow" and c["falling"] is True and c["phase"] == "snow"
    assert b["falling"] == "measured" and b["phase"] == "measured" and "override" not in c


def test_gauge_and_forecast_chance_or_amount_confirm_falling():
    # Forecast chance >= 50% or precip_mm >= 0.2 counts as the models signal even if wet is False.
    b = block(True, "snow", gauge=0.1, bucket=0.0, wb=-2.5)
    c_chance, basis_c = nc.condition(b, {"wet": False, "chance": 50, "precip_mm": 0.1, "cloud": 90})
    assert c_chance["class"] == "snow" and c_chance["falling"] is True and basis_c["falling"] == "measured"
    c_amt, basis_a = nc.condition(b, {"wet": False, "chance": 33, "precip_mm": 0.2, "cloud": 90})
    assert c_amt["class"] == "snow" and c_amt["falling"] is True and basis_a["falling"] == "measured"


def test_wet_models_and_bucket_with_unreadable_gauge_confirm_rain():
    wet_rain = {k: src(5.0, 0.5, 100) for k in "abc"}
    out = nc.with_condition(block(True, "rain", gauge=None, bucket=0.2, wb=4.0), wet_rain, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "rain" and c["falling"] is True and c["phase"] == "rain"
    assert b["falling"] == "measured" and b["phase"] == "measured" and "override" not in c


def test_both_gauges_readable_and_wet_confirm_without_models():
    out = nc.with_condition(block(True, "rain", gauge=0.2, bucket=0.2, wb=4.0), SOURCES, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "rain" and c["falling"] is True and c["phase"] == "rain"
    assert b["falling"] == "measured" and b["phase"] == "measured" and "override" not in c


def test_heavy_weighing_gauge_alone_confirms_falling():
    dry_clear = {k: src(-2.0, 0.0, 19) for k in "abc"}
    out = nc.with_condition(block(True, "snow", gauge=0.6, bucket=0.0, wb=-2.0), dry_clear, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "snow" and c["falling"] is True and c["phase"] == "snow"
    assert b["falling"] == "measured" and b["phase"] == "measured" and "override" not in c

    # Boundary: 0.5 mm confirms, 0.4 mm does not.
    c_half, b_half = nc.condition(block(True, "snow", gauge=0.5, bucket=0.0), {"wet": False, "cloud": 19})
    assert c_half["falling"] is True and c_half["class"] == "snow" and b_half["falling"] == "measured"
    c_below, b_below = nc.condition(block(True, "snow", gauge=0.4, bucket=0.0), {"wet": False, "cloud": 19})
    assert c_below["falling"] is False and c_below["class"] == "clear" and b_below["falling"] == "unconfirmed"
    assert c_below["override"] == {"said": "snow", "by": "gauge", "missing": "bucket, models"}


def test_wet_models_with_both_gauges_readable_and_dry_shows_sky():
    # Both wet=True and chance=100, precip_mm=2.0 still count as one model signal.
    wet = {k: src(5.0, 2.0, 90) for k in "abc"}
    out = nc.with_condition(block(False, None, gauge=0.0, bucket=0.0), wet, NOW)
    c, b = out["condition"], out["basis"]
    assert c["class"] == "cloudy" and c["falling"] is False and c["phase"] is None
    assert b["falling"] == "unconfirmed" and b["condition"] == "forecast"
    assert c["override"] == {"said": "rain", "by": "models", "missing": "gauge, bucket"}


def test_missing_station_minutes_fall_back_to_the_forecast_and_say_so():
    wet = {k: src(5.0, 1.0, 100) for k in "abc"}
    b = block()
    b["precip_now"] = None
    out = nc.with_condition(b, wet, NOW)
    assert out["condition"]["class"] == "rain" and "override" not in out["condition"]
    assert out["basis"]["falling"] == "forecast" and out["basis"]["phase"] == "forecast"

    dry = {k: src(5.0, 0.0, 15) for k in "abc"}
    out_dry = nc.with_condition({"temp": 5.0}, dry, NOW)
    assert out_dry["condition"]["class"] == "clear" and out_dry["condition"]["falling"] is False
    assert out_dry["basis"]["falling"] == "forecast" and "override" not in out_dry["condition"]


def test_condition_adds_fields_and_changes_none():
    b = block()
    out = nc.with_condition(b, SOURCES, NOW)
    assert {k: v for k, v in out.items() if k not in ("condition", "basis")} == b


def test_no_forecast_and_dry_leaves_the_class_unknown():
    out = nc.with_condition(block(), {}, NOW)
    assert out["condition"]["class"] is None and out["basis"]["falling"] == "measured"


def test_a_late_source_is_left_out(tmp_path):
    store = tmp_path
    state = {}
    for m, run in (("a", NOW - 6 * 3600), ("b", NOW - 40 * 3600)):
        rel = f"kitimat/2026-11-28/{m}.json"
        rf._write_json(store / rel, {"response": {"hourly": {"time": ["2026-11-28T05:00"],
                                                             "temperature_2m": [1.0], "precipitation": [0.0]}}})
        state[m] = {"runs": {m: run}, "fetched_unix": NOW - 3600, "file": rel}
    rf._write_json(store / "kitimat" / "state.json", state)
    assert list(nc.load_sources(store, "kitimat", ["a", "b"], NOW)) == ["a"]


def test_newest_extra_pull_fetched_by_now_is_used(tmp_path):
    for hhmm, cloud in (("0110", 10), ("0410", 50), ("0510", 99)):
        rf._write_json(tmp_path / "kitimat" / "hourly" / "2026-11-28" / f"{hhmm}00Z_a.json",
                       {"fetched_at": f"2026-11-28T{hhmm[:2]}:{hhmm[2:]}:00Z",
                        "response": {"hourly": {"time": ["2026-11-28T05:00"], "cloud_cover": [cloud]}}})
    rec = nc.newest_extra(tmp_path, "kitimat", "a", NOW)
    assert rec["response"]["hourly"]["cloud_cover"] == [50]


# --- the log ---------------------------------------------------------------------------

def test_strip_covers_the_next_6_whole_hours_with_each_source():
    s = nc.strip(SOURCES, NOW)
    assert [x["valid"] for x in s] == [f"2026-11-28T{h:02d}:00:00Z" for h in range(5, 11)]
    assert s[0]["by_source"]["c"] == [9.0, 0.5, 0.0, 95]


def test_publish_logs_now_and_the_strip_every_run(tmp_path):
    line = nc.log_line(nc.with_condition(block(), SOURCES, NOW), SOURCES, NOW)
    nc.log_now(tmp_path, "kitimat", line)
    nc.log_now(tmp_path, "kitimat", nc.log_line(None, SOURCES, NOW + 3600))
    lines = [json.loads(x) for x in (tmp_path / "kitimat" / nc.NOW_LOG).read_text().splitlines()]
    assert [x["issued_at"] for x in lines] == ["2026-11-28T04:40:00Z", "2026-11-28T05:40:00Z"]
    assert lines[0]["now"]["condition"]["class"] == "cloudy" and len(lines[0]["strip"]) == 6
    assert lines[1]["now"] is None


# --- nightly scores ----------------------------------------------------------------------

FULL = json.loads((ROOT / "tests" / "fixtures" / "swob-kitimat-hourly-all-fields-2026-11-27T12-17Z.json").read_text())


def station_archive(store, wet_hour=None):
    feats = copy.deepcopy(FULL["features"])
    for f in feats:
        p = f["properties"]
        p.update({"air_temp": 5.0, "air_temp-qa": 100, "pcpn_amt_pst1hr": 0.0, "wetblb_temp": 4.0})
        if wet_hour is not None and p["date_tm-value"][11:13] == f"{wet_hour:02d}":
            p["pcpn_amt_pst1hr"] = 1.0
    sa.save_records(store, "kitimat", feats)


def log_at(store, issued: dt.datetime, temp=6.0, wet_hours=(), now_temp=5.5, falling=False):
    base = issued.replace(minute=0)
    strip = [{"h": h, "valid": (base + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:00:00Z"),
              "temp": temp, "wet": (base + dt.timedelta(hours=h)).hour in wet_hours, "phase": None}
             for h in range(1, 7)]
    nc.log_now(store, "kitimat", {"issued_at": issued.strftime("%Y-%m-%dT%H:%M:%SZ"), "strip": strip,
                                  "now": {"temp": now_temp, "condition": {"falling": falling, "phase": None}}})


def test_scores_temperature_miss_by_hours_ahead(tmp_path):
    station_archive(tmp_path)
    log_at(tmp_path, dt.datetime(2026, 11, 27, 11, 20, tzinfo=dt.timezone.utc))  # strip 12:00 to 17:00
    r = nc.score(tmp_path, "kitimat", NOW)
    by = {x["lead"]: x for x in r["leads"]}
    assert by[1]["temp"] == {"miss": 1.0, "bias": 1.0, "n": 1}
    assert all(by[h]["temp"]["n"] == 1 for h in range(1, 7))
    assert by[0]["temp"]["n"] == 0  # 11:00 is not in the saved records
    assert r["shown_in_app"] is False
    assert (tmp_path / "kitimat" / nc.LIVE_CSV).exists()


def test_scores_rain_or_snow_hits_and_false_alarms(tmp_path):
    station_archive(tmp_path, wet_hour=14)
    log_at(tmp_path, dt.datetime(2026, 11, 27, 11, 20, tzinfo=dt.timezone.utc), wet_hours=(14, 15))
    by = {x["lead"]: x for x in nc.score(tmp_path, "kitimat", NOW)["leads"]}
    assert by[3]["rain_or_snow"]["hit_rate"] == 1.0 and by[3]["rain_or_snow"]["wet_hours"] == 1
    assert by[4]["rain_or_snow"]["false_alarm_ratio"] == 1.0 and by[4]["rain_or_snow"]["right"] == 0.0


def test_now_is_scored_against_the_hour_nearest_the_issue(tmp_path):
    station_archive(tmp_path, wet_hour=13)
    log_at(tmp_path, dt.datetime(2026, 11, 27, 12, 50, tzinfo=dt.timezone.utc), now_temp=4.0, falling=True)
    lead0 = nc.score(tmp_path, "kitimat", NOW)["leads"][0]
    assert lead0["temp"]["miss"] == 1.0  # against 13:00
    assert lead0["rain_or_snow"]["hit_rate"] == 1.0  # the hour 12:00 to 13:00 was wet


def test_no_log_yet_scores_nothing(tmp_path):
    assert nc.score(tmp_path, "kitimat", NOW) is None


@pytest.mark.parametrize("falling,values,word,basis", [
    (True, {"temp": .3, "humidity": 98}, "snow", "measured"),
    (None, {"temp": 1., "dew_point": 1.}, "mixed", "measured"),
    (True, {"temp": 3., "humidity": 100}, "rain", "measured"),
    (True, {"temp": .3}, "snow", "forecast"),
    (None, {}, "snow", "forecast"),
])
def test_p1_now_falling_and_phase_have_independent_bases(falling, values, word, basis):
    s = src(3., 1. if falling is None else 0., 100)
    s["rh"] = dict.fromkeys(s["temp"], 98)
    pn = {"falling": falling, "phase": "rain"}
    if falling is True:
        pn.update({"gauge_10min_mm": 0.2, "rain_gauge_10min_mm": 0.2})
    station = {**values, "precip_now": pn}
    out = nc.with_condition(station, {"a": s}, NOW, fixes={"a": (3., None)})
    assert out["condition"]["class"] == out["condition"]["phase"] == word
    assert out["basis"]["condition"] == out["basis"]["phase"] == basis
    assert out["basis"]["falling"] == ("forecast" if falling is None else "measured")
    assert out["precip_now"] == station["precip_now"]
    assert nc.with_condition(station, {"a": s}, NOW)["condition"]["class"] == "rain"


def test_publish_p1_uses_final_station_values(tmp_path, monkeypatch):
    import test_nowblend as tb
    store = tb.kitimat_store(tmp_path)
    original = tb.nb.run

    def cold_stations(*args, **kwargs):
        result = original(*args, **kwargs)
        result["values"] = {"temp": .3, "humidity": 98, "dew_point": 0.}
        return result

    monkeypatch.setattr(tb.nb, "run", cold_stations)
    path = store / "kitimat" / "now.json"
    station = json.loads(path.read_text())
    station["precip_now"] = block(True, "rain", gauge=0.2, bucket=0.2)["precip_now"]
    path.write_text(json.dumps(station))
    doc = tb.publish(tmp_path, store, now_only=True)
    tb.tp.validate(doc, tb.tp.strict(tb.tp.SCHEMA))
    now = doc["now"]
    assert now["station_values"]["temp"] > 5
    assert now["condition"]["class"] == "snow" and now["basis"]["phase"] == "measured"
    assert now["basis"]["temp"] == "blended"


def test_publish_unconfirmed_override_matches_strict_schema(tmp_path):
    import test_nowblend as tb
    store = tb.kitimat_store(tmp_path)
    path = store / "kitimat" / "now.json"
    station = json.loads(path.read_text())
    station["precip_now"] = {
        **block(True, "snow", gauge=0.1, bucket=0.0, wb=-3.0)["precip_now"],
        "wet_bulb_from": "minute",
    }
    path.write_text(json.dumps(station))
    doc = tb.publish(tmp_path, store, now_only=True)
    tb.tp.validate(doc, tb.tp.strict(tb.tp.SCHEMA))
    now = doc["now"]
    assert now["condition"]["falling"] is False
    assert now["basis"]["falling"] == "unconfirmed"
    assert now["condition"]["override"] == {"said": "snow", "by": "gauge", "missing": "bucket, models"}


def test_p1_now_phase_prefers_the_gauge_stations_own_minute_wet_bulb():
    # 12 Dec 2026, Kitimat: heavy snow; Forest Ave 0.3 deg C at 100% while the station
    # blend said 1.4 deg C and 97%.
    block = {"precip_now": {"falling": True, "phase": "mixed", "wet_bulb": 0.3,
                            "wet_bulb_from": "minute"}}
    cond, basis = nc.condition(block, {"wet": True, "p1": 0.5, "cloud": 100},
                               station_values={"temp": 1.4, "humidity": 97})
    assert cond["class"] == "snow" and basis["phase"] == "measured"
    block["precip_now"]["wet_bulb_from"] = "hourly"  # an hour-old record: use the blend
    cond, _ = nc.condition(block, {"wet": True, "p1": 0.5, "cloud": 100},
                           station_values={"temp": 1.4, "humidity": 97})
    assert cond["class"] == "mixed"


def test_precip_now_computes_wet_bulb_from_minute_air_and_humidity():
    from wxc import obs
    now = 1_765_584_600
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    m = {"date_tm-value": t, "pcpn_amt_pst10mts": 0.4, "pcpn_amt_pst10mts-data_flag": 1,
         "air_temp": 0.3, "air_temp-qa": 100, "rel_hum": 100, "rel_hum-qa": 100}
    pn = obs.precip_now([m], None, now)
    assert pn["wet_bulb_from"] == "minute" and abs(pn["wet_bulb"] - 0.3) < 0.3


# --- FOG3: station fog_hint (rule D2, docs/ALGORITHM.md) -------------------------

def fog_now_block(**overrides):
    base = {
        "observed_at": "2026-12-13T16:00:00Z",
        "temp": 2.0,
        "dew_point": 1.0,
        "humidity": 97,
        "wind_kmh": 10.0,
        "precip_now": {"observed_at": "2026-12-13T16:00:00Z", "falling": False, "phase": None},
        "condition": {"class": "cloudy", "falling": False, "phase": None, "cloud_pct": 90,
                      "forecast_hour": "2026-12-13T16:00:00Z", "method": nc.METHOD},
        "basis": {"temp": "measured", "dew_point": "measured", "humidity": "measured",
                  "wind_kmh": "measured", "falling": "measured", "condition": "forecast",
                  "cloud_pct": "forecast"},
    }
    base.update(overrides)
    return base


def test_fog_hint_fires_at_d2_boundaries():
    hint = nc.fog_hint(fog_now_block())
    assert hint == {
        "basis": "station",
        "humidity": 97,
        "spread_c": 1.0,
        "wind_kmh": 10.0,
        "observed_at": "2026-12-13T16:00:00Z",
        "rule": "D2, docs/ALGORITHM.md",
    }
    # Float subtraction edge: 10.1 - 9.1 = 1.0000000000000009 -> still fires with spread_c 1.0.
    edge = nc.fog_hint(fog_now_block(temp=10.1, dew_point=9.1, humidity=98, wind_kmh=2.04))
    assert edge["spread_c"] == 1.0 and edge["humidity"] == 98 and edge["wind_kmh"] == 2.0
    # Slight negative spread (minute temp vs hourly dew point) clamps spread_c to 0.0.
    neg = nc.fog_hint(fog_now_block(temp=0.5, dew_point=0.7, humidity=99, wind_kmh=0.0))
    assert neg["spread_c"] == 0.0 and neg["wind_kmh"] == 0.0


@pytest.mark.parametrize("overrides", [
    {"humidity": 96},
    {"temp": 2.1, "dew_point": 1.0},   # spread 1.1
    {"wind_kmh": 10.1},
])
def test_fog_hint_absent_outside_d2_thresholds(overrides):
    assert nc.fog_hint(fog_now_block(**overrides)) is None


@pytest.mark.parametrize("overrides", [
    {"precip_now": {"observed_at": "2026-12-13T16:00:00Z", "falling": True, "phase": "rain"}},
    {"condition": {"class": "rain", "falling": True, "phase": "rain", "cloud_pct": 100, "method": nc.METHOD}},
    {"condition": {"class": "snow", "falling": False, "phase": "snow", "cloud_pct": 100, "method": nc.METHOD}},
    {"condition": {"class": "mixed", "falling": False, "phase": "mixed", "cloud_pct": 100, "method": nc.METHOD}},
    {"condition": {"class": None, "falling": True, "phase": None, "cloud_pct": 100, "method": nc.METHOD}},
])
def test_fog_hint_fires_with_while_falling_when_precipitating(overrides):
    hint = nc.fog_hint(fog_now_block(**overrides))
    assert hint == {
        "basis": "station",
        "humidity": 97,
        "spread_c": 1.0,
        "wind_kmh": 10.0,
        "observed_at": "2026-12-13T16:00:00Z",
        "rule": "D2, docs/ALGORITHM.md",
        "while_falling": True,
    }


def test_fog_hint_uses_station_values_not_blended_or_unmeasured():
    # Blended-only without station_values: no fog_hint.
    blended_only = fog_now_block(
        basis={"temp": "blended", "dew_point": "blended", "humidity": "blended", "wind_kmh": "measured"},
        values_from={"minute_at": None, "hourly_at": "2026-12-13T16:00:00Z",
                     "temp": "blend", "dew_point": "blend", "humidity": "blend", "wind": "hourly", "gust": "hourly"},
    )
    assert nc.fog_hint(blended_only) is None

    # Blended values do NOT meet D2, but station_values DO: fires using station_values.
    blended_with_station = {
        **blended_only,
        "temp": 5.0, "dew_point": 1.0, "humidity": 75,
        "station_values": {"temp": 1.8, "dew_point": 1.3, "humidity": 98},
    }
    hint = nc.fog_hint(blended_with_station)
    assert hint is not None and hint["humidity"] == 98 and hint["spread_c"] == 0.5

    # Blended values DO meet D2, but station_values do NOT: absent.
    station_dry = {
        **blended_only,
        "temp": 1.5, "dew_point": 1.5, "humidity": 100,
        "station_values": {"temp": 3.0, "dew_point": 1.0, "humidity": 90},
    }
    assert nc.fog_hint(station_dry) is None

    # Wind not measured or missing, or any station input missing: absent.
    assert nc.fog_hint(fog_now_block(basis={"temp": "measured", "dew_point": "measured",
                                            "humidity": "measured", "wind_kmh": "forecast"})) is None
    for missing in ("temp", "dew_point", "humidity", "wind_kmh", "observed_at"):
        assert nc.fog_hint(fog_now_block(**{missing: None})) is None


FOG_FROM, FOG_TO = "2026-12-13T16:00:00Z", "2026-12-13T19:00:00Z"


def at(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def test_fog_hint_needs_eccc_to_name_fog_now():
    named = {"mentions": [{"from": FOG_FROM, "to": FOG_TO}], "alerts": []}
    block = fog_now_block()
    assert "fog_hint" in nc.with_fog_hint(block, named, at(FOG_FROM))
    assert "fog_hint" not in nc.with_fog_hint(block, named, at(FOG_TO))
    assert "fog_hint" not in nc.with_fog_hint(block, named, at(FOG_FROM) - 1)
    for quiet in (None, {"mentions": [], "alerts": []}):
        assert "fog_hint" not in nc.with_fog_hint(block, quiet, at(FOG_FROM))
    assert "fog_hint" in nc.with_fog_hint(block, {"mentions": [], "alerts": [{"type": "advisory"}]}, at(FOG_FROM))
    # ECCC naming fog is not enough on its own, and an old hint never survives.
    stale = {**fog_now_block(humidity=90), "fog_hint": {"basis": "station"}}
    assert "fog_hint" not in nc.with_fog_hint(stale, named, at(FOG_FROM))


def test_publish_fog_hint_schema_with_and_without(tmp_path, monkeypatch):
    import test_nowblend as tb

    monkeypatch.setattr(nc, "fog_named_now", lambda fog, now: True)

    # With D2 met on station_values (default station_block has temp=5.2, dew=4.8, humidity=97, wind=2.0).
    store_on = tb.kitimat_store(tmp_path / "on")
    doc_on = tb.publish(tmp_path / "on", store_on, now_only=True)
    tb.tp.validate(doc_on, tb.tp.strict(tb.tp.SCHEMA))
    assert doc_on["now"]["fog_hint"] == {
        "basis": "station",
        "humidity": 97,
        "spread_c": 0.4,
        "wind_kmh": 2.0,
        "observed_at": doc_on["now"]["observed_at"],
        "rule": "D2, docs/ALGORITHM.md",
    }

    # With D2 met while precipitation is falling: includes while_falling: True and validates strictly.
    store_wet = tb.kitimat_store(tmp_path / "wet")
    pw = store_wet / "kitimat" / "now.json"
    stw = json.loads(pw.read_text())
    stw["precip_now"] = {
        "observed_at": stw["observed_at"],
        "falling": True,
        "phase": "rain",
        "gauge_10min_mm": 0.2,
    }
    pw.write_text(json.dumps(stw))
    doc_wet = tb.publish(tmp_path / "wet", store_wet, now_only=True)
    tb.tp.validate(doc_wet, tb.tp.strict(tb.tp.SCHEMA))
    assert doc_wet["now"]["fog_hint"] == {
        "basis": "station",
        "humidity": 97,
        "spread_c": 0.4,
        "wind_kmh": 2.0,
        "observed_at": doc_wet["now"]["observed_at"],
        "rule": "D2, docs/ALGORITHM.md",
        "while_falling": True,
    }

    # Without D2 met (humidity 90): no fog_hint, still validates strictly.
    store_off = tb.kitimat_store(tmp_path / "off")
    p = store_off / "kitimat" / "now.json"
    st = json.loads(p.read_text())
    st["humidity"] = 90
    p.write_text(json.dumps(st))
    doc_off = tb.publish(tmp_path / "off", store_off, now_only=True)
    tb.tp.validate(doc_off, tb.tp.strict(tb.tp.SCHEMA))
    assert "fog_hint" not in doc_off["now"]
