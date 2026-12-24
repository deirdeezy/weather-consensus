"""Bug hunt in the forecast pipeline, 24 Dec 2026: one test or more per proven bug.
Every number here is SAMPLE (synthetic), no network."""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

import test_nowblend as tb  # noqa: E402
import test_noaa_obs as tn  # noqa: E402
import test_publish as tp  # noqa: E402
import test_refresh as tr  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import nowcast as nc  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc import swob_archive as sa  # noqa: E402
from wxc.daily import hourly_to_daily  # noqa: E402


def quiet(*a, **k):
    pass


def unix(*t) -> int:
    return int(dt.datetime(*t, tzinfo=dt.timezone.utc).timestamp())


# --- the same run, or a run with holes, never replaces a good one --------------------------

RUN_START = dt.datetime(2026, 12, 30)
RUN_HOURS = 96


def answer(day: dt.datetime, shift=0.0, days=5) -> dict:
    """SAMPLE Open-Meteo answer: hours from 00 UTC of `day`, null past the run's end."""
    times = [day + dt.timedelta(hours=k) for k in range(24 * days)]
    lead = [(t - RUN_START).total_seconds() / 3600 for t in times]
    return {"hourly": {"time": [t.strftime("%Y-%m-%dT%H:%M") for t in times],
                       "temperature_2m": [shift + h / 10 if h < RUN_HOURS else None for h in lead],
                       "precipitation": [0.1 if h < RUN_HOURS else None for h in lead]}}


class API(tr.FakeAPI):
    def __init__(self, meta, payload):
        super().__init__(meta)
        self.payload = payload

    def __call__(self, url, tries=8, log=print):
        if "/static/meta.json" in url or "start_hour=" in url:
            return super().__call__(url, tries, log)
        return copy.deepcopy(self.payload)


def state(store):
    return json.loads((store / "kitimat" / "state.json").read_text())


@pytest.mark.parametrize("metadata", ["ahead", "down"])
def test_same_run_fetched_after_midnight_utc_is_not_fresh(tmp_path, metadata):
    first = unix(2026, 12, 31, 18, 17)
    api = API(tr.all_meta(unix(2026, 12, 31, 12), first - 3600), answer(dt.datetime(2026, 12, 31)))
    tr.run(tmp_path, api, now=first)
    before = state(tmp_path)

    later = unix(2027, 1, 1, 0, 30)  # the answer now starts on 1 January
    api.meta = tr.all_meta(unix(2026, 12, 31, 18), later - 1200) if metadata == "ahead" else {}
    api.payload = answer(dt.datetime(2027, 1, 1))
    r = tr.run(tmp_path, api, now=later)
    assert r["pulled"] == [] and len(r["unchanged"]) == 3
    assert {m: (s["fetched_unix"], s["runs"]) for m, s in state(tmp_path).items()} \
        == {m: (s["fetched_unix"], s["runs"]) for m, s in before.items()}

    # the real new run is still taken
    api.meta = tr.all_meta(unix(2026, 12, 31, 18), later - 1200)
    api.payload = answer(dt.datetime(2027, 1, 1), shift=1.5)
    assert len(tr.run(tmp_path, api, now=later + 3600)["pulled"]) == 3


def test_hours_past_the_end_of_a_short_run_do_not_make_two_runs_the_same(tmp_path):
    """Guard on the fix: days later only empty hours are shared, and that is a new run."""
    first = unix(2026, 12, 31, 18, 17)
    api = API(tr.all_meta(unix(2026, 12, 31, 12), first - 3600), answer(dt.datetime(2026, 12, 31)))
    tr.run(tmp_path, api, now=first)
    late = answer(dt.datetime(2027, 1, 4))
    late["hourly"]["temperature_2m"][48:72] = [3.0] * 24  # after the last saved hour
    api.meta, api.payload = {}, late
    assert len(tr.run(tmp_path, api, now=unix(2027, 1, 4, 12))["pulled"]) == 3


@pytest.mark.parametrize("field", ["temperature_2m", "precipitation"])
def test_new_run_without_tomorrow_keeps_the_good_one(tmp_path, field):
    first = unix(2026, 12, 31, 12, 17)
    api = API(tr.all_meta(unix(2026, 12, 31, 6), first - 3600), answer(dt.datetime(2026, 12, 31)))
    tr.run(tmp_path, api, now=first)
    before = state(tmp_path)

    later = first + 6 * 3600
    api.meta = tr.all_meta(unix(2026, 12, 31, 12), later - 3600)
    api.payload = answer(dt.datetime(2026, 12, 31), shift=1.5)
    api.payload["hourly"][field][30:] = [None] * (len(api.payload["hourly"][field]) - 30)
    r = tr.run(tmp_path, api, now=later)
    assert len(r["failed"]) == 3 and state(tmp_path) == before

    # never for ever: once the saved pull is a day old, what comes is taken
    assert len(tr.run(tmp_path, api, now=first + 25 * 3600)["pulled"]) == 3


# --- an old station reading is not "now" ---------------------------------------------------

def old_block_doc(tmp_path, monkeypatch, minutes_old, **pn):
    store = tb.kitimat_store(tmp_path, with_file=False)
    path = store / "kitimat" / "now.json"
    b = json.loads(path.read_text())
    b["precip_now"] = {"observed_at": pb.iso(tp.NOW - minutes_old * 60), "falling": True, "phase": "rain",
                       "gauge_10min_mm": 0.6, "rain_gauge_10min_mm": 0.6, "wet_bulb": 5.0,
                       "wet_bulb_from": "minute", "air_temp": 6.0, **pn}
    path.write_text(json.dumps(b))
    return tb.publish(tmp_path, store, now_only=True)


def test_rain_measured_hours_ago_is_not_falling_now(tmp_path, monkeypatch):
    doc = old_block_doc(tmp_path, monkeypatch, minutes_old=300)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert doc["now"]["precip_now"] is None
    assert doc["now"]["condition"]["falling"] is False  # the forecast hour is dry
    assert doc["now"]["basis"]["falling"] == "forecast"


def test_a_recent_reading_still_counts(tmp_path, monkeypatch):
    doc = old_block_doc(tmp_path, monkeypatch, minutes_old=10)
    assert doc["now"]["condition"]["falling"] is True and doc["now"]["basis"]["falling"] == "measured"


def test_a_dry_gauge_hours_ago_does_not_hide_forecast_snow():
    """The station last read 6 deg C and dry 10 hours ago; it is now snowing in the forecast."""
    now = unix(2026, 12, 31, 20)
    key = "2026-12-31T20:00"
    src = {"run_unix": now, "temp": {key: -3.0}, "precip": {key: 1.0}, "cloud": {key: 100.0},
           "snowfall": {key: 0.7}, "rh": {key: 95.0}, "wind": {}, "wind_dir": {}}
    old = pb.iso(now - 10 * 3600)
    block = {"observed_at": old, "temp": 6.0, "humidity": 90,
             "precip_now": {"observed_at": old, "falling": False, "phase": None,
                            "gauge_10min_mm": 0.0, "rain_gauge_10min_mm": 0.0}}
    out = nc.with_condition(block, {"a": src}, now, fixes={"a": (0.0, 1.0)})
    assert out["condition"]["class"] == "snow" and out["basis"]["phase"] == "forecast"


# --- today ------------------------------------------------------------------------------------

ISSUE = dt.date(2026, 12, 31)
START = dt.datetime(2026, 12, 31, 6)


def today(now, block, temp=lambda t: 2.0, rain=lambda t: 0.0):
    hours = [START + dt.timedelta(hours=k) for k in range(40)]
    s = {k: {hr.hour_key(t): v for t in hours} for k, v in
         (("snowfall", 0.0), ("cloud", 100.0), ("rh", 90.0), ("wind", 5.0), ("wind_dir", 180.0))}
    s.update(temp={hr.hour_key(t): temp(t) for t in hours}, precip={hr.hour_key(t): rain(t) for t in hours})
    st = {m: {"habit_fix": 0.0, "mse": 1.0, "mae": 1.0} for m in "abc"}
    scores = {"leads": {"1": {v: {"sources": st} for v in ("tmax", "tmin", "pcp")}}}
    return hr.today_block({m: s for m in "abc"}, scores, {}, now, ISSUE, block, 0.0, None)


def station(last: str, **kw):
    return {"observed_at": last, "temp": 2.0, "values_from": {"hourly_at": last}, "high_so_far": 3.0,
            "low_so_far": 1.0, "precip_so_far_mm": 0.0, "so_far_since": "2026-12-31T06:00:00Z", **kw}


def test_today_keeps_the_afternoon_when_the_station_stopped_in_the_morning():
    """Last record 15:00 UTC, afternoon peak of 9 deg C at 21:00 and 4 mm at 19:00, now 02:17 UTC."""
    t = today(unix(2027, 1, 1, 2, 17), station("2026-12-31T15:00:00Z"),
              temp=lambda t: 9.0 if t.hour == 21 else 2.0, rain=lambda t: 4.0 if t.hour == 19 else 0.0)
    assert (t["high"], t["high_from"]) == (9.0, "forecast")
    assert t["precip_mm"] == 4.0


def test_today_ignores_a_block_from_the_day_before():
    t = today(unix(2027, 1, 1, 2, 17), station("2026-12-31T04:00:00Z", so_far_since="2026-12-30T06:00:00Z"),
              temp=lambda t: 9.0 if t.hour == 21 else 2.0)
    assert t["high"] == 9.0


@pytest.mark.parametrize("last", ["2026-12-31T20:00:00Z", "2026-12-31T19:57:00Z"])  # ECCC, NWS
def test_todays_rain_counts_each_hour_once(last):
    """5 mm fell from 19:00 to 20:00 and was measured; the forecast has the same hour, stamped 20:00,
    and 1 mm from 05:00 to 06:00, stamped 06:00."""
    t = today(unix(2026, 12, 31, 20, 17), station(last, precip_so_far_mm=5.0),
              rain=lambda t: 5.0 if t.hour == 20 else 1.0 if t == START + dt.timedelta(hours=24) else 0.0)
    assert (t["precip_so_far_mm"], t["precip_rest_mm"], t["precip_mm"]) == (5.0, 1.0, 6.0)


def test_scored_place_without_a_station_has_the_hours_before_midnight_utc(tmp_path):
    """Burnaby's shape: scored, no obs_station. At 03 UTC the newest pull starts at 00 UTC, so the
    climate day's first 18 hours come from the day before's pull."""
    store = tp.make_store(tmp_path)
    pid, now = tp.PLACE["id"], unix(2026, 11, 26, 3)
    states = json.loads((store / pid / "state.json").read_text())
    for m in tp.POOL:
        rec = tp.pull(m, fetched=unix(2026, 11, 25, 20))
        h = rec["response"]["hourly"]
        h["temperature_2m"] = [12.0 if t == "2026-11-25T21:00" else 4.0 for t in h["time"]]
        (store / pid / "2026-11-25" / f"200000Z_{m}.json").write_text(json.dumps(rec))
        for k in h:
            h[k] = h[k][24:]
        rec["fetched_at"] = "2026-11-26T01:17:00Z"
        rel = f"{pid}/2026-11-26/011700Z_{m}.json"
        (store / rel).parent.mkdir(exist_ok=True)
        (store / rel).write_text(json.dumps(rec))
        states[m].update(file=rel, fetched_unix=unix(2026, 11, 26, 1, 17), runs={m: unix(2026, 11, 25, 18)})
    (store / pid / "state.json").write_text(json.dumps(states))
    doc = pb.publish(tp.PLACE, tp.CFG, store, tmp_path / "public", now=now, echo=quiet)
    assert doc["today"]["date"] == "2026-11-25"
    assert doc["today"]["high"] > 11


# --- rain amounts --------------------------------------------------------------------------------

@pytest.mark.parametrize("lead", [1, 6])
def test_rain_after_a_perfect_dry_record_is_not_zero_or_missing(lead):
    """60 dry days called dry by every source: no miss to weigh by, and now they all say 20 mm."""
    scores = tp.scores()
    for L in scores["leads"].values():
        L["pcp"]["sources"] = {m: {"mae": 0.0, "mse": 0.0, "brier": 0.0, "days": 60} for m in tp.POOL}
    pulls = {m: {"daily": hourly_to_daily(tp.pull(m)["response"]["hourly"]["time"],
                                          [5.0] * 24 * tp.DAYS[m], [20 / 24] * 24 * tp.DAYS[m]),
                 "run_unix": tp.RUN, "fetched_unix": tp.NOW} for m in tp.POOL}
    day = pb.build(tp.PLACE, tp.CFG, scores, pulls, None, tp.NOW)["days"][lead - 1]
    assert day["precip_chance"] == 100 and day["precip_mm"] == 20.0 and day["source_counts"]["precip"] >= 2


# --- US station: a special report after the hourly one --------------------------------------------

def report(raw, minute, mm=None):
    p = copy.deepcopy(tn.FIXTURE["features"][0]["properties"])
    p.update(timestamp=f"2026-12-23T04:{minute}:00+00:00", rawMessage=raw,
             precipitationLastHour={"value": mm, "qualityControl": "V" if mm is not None else "Z"})
    return p


def noaa_block(*reports):
    return tn.noaa_obs.build_now(list(reports), None, tn.PLACE, tn.PLACE["noaa_station"], tn.NOW)


def test_special_report_does_not_wipe_the_hours_rain():
    metar = report("KNYL 230453Z RMK AO2 P0020", 53, 5.08)
    special = report("KNYL 230458Z RMK AO2", 58)  # SAMPLE: no rain since 04:53, so no P group
    assert noaa_block(metar)["precip_1h_mm"] == 5.1
    assert noaa_block(metar, special)["precip_1h_mm"] == 5.1


def test_unreadable_amount_is_unknown_not_dry():
    metar = report("KNYL 230453Z RMK AO2 P0020", 53)
    assert noaa_block(metar, report("KNYL 230458Z RMK AO2", 58))["precip_1h_mm"] is None


# --- station archive: a crash between its two files ------------------------------------------------

def feature(hour, **extra):
    return {"properties": {"date_tm-value": f"2026-12-31T{hour:02d}:00:00.000Z", "clim_id-value": "1064324",
                           "air_temp": 1.0, "air_temp-qa": 100, **extra}, "geometry": None}


def test_crash_while_saving_leaves_every_archived_record_readable(tmp_path, monkeypatch):
    sa.save_records(tmp_path, "kitimat", [feature(10)])
    writes = []

    def crash_after_the_first(real):
        def f(*a, **k):
            if writes:
                raise KeyboardInterrupt  # the job's time limit
            writes.append(1)
            return real(*a, **k)
        return f
    with monkeypatch.context() as mp:
        mp.setattr(sa, "_write_lines", crash_after_the_first(sa._write_lines))
        mp.setattr(sa, "_write_json", crash_after_the_first(sa._write_json))
        with pytest.raises(KeyboardInterrupt):
            sa.save_records(tmp_path, "kitimat", [feature(11, **{"snw_dpth-qa": 100})])
    assert len(nc.truth(tmp_path, "kitimat")) >= 1  # the nightly reads every record
