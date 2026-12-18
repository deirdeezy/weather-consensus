"""Blended "now" from several stations (backend/wxc/bcair.py, backend/wxc/nowblend.py).

Owner decision 28 Nov 2026: Forest Ave plus the BC air network stations,
openly licensed only; fall back to the station alone when the Province's file
is missing or late; forecasts unchanged; scored nightly by hiding each station.
"""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import bcair, nowblend as nb, nowcast  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc.refresh import _write_json, iso  # noqa: E402
import test_publish as tp  # noqa: E402

NOW = int(dt.datetime(2026, 11, 28, 20, 10, tzinfo=dt.timezone.utc).timestamp())
ISSUE = dt.date(2026, 11, 28)
STATION = {"network": "ECCC", "climate_id": "1064324", "name": "Kitimat Forest Ave",
           "lat": 54.056434, "lon": -128.604077, "elevation_m": 106}
NEAR = [("E223615", "Kitimat Whitesail", 54.066909, -128.639131, 94),
        ("E216670", "Kitimat Riverlodge", 54.05389, -128.671436, 18),
        ("E320051", "Kitimat Industrial Ave", 54.061, -128.688, 21),
        ("E223616", "Kitimat Haul Road", 54.029194, -128.70269, 11),
        ("E286269", "Kitimat Yacht Club", 54.0, -128.692, 2),
        ("E282711", "Kitimat Haisla Village", 53.973228, -128.650768, 5)]
PLACE = {"id": "kitimat", "name": "Kitimat", "lat": 54.0536, "lon": -128.6336, "elevation_m": 98,
         "timezone": "America/Vancouver", "status": "stage1", "obs_station": STATION,
         "truth": {"network": "ECCC", "climate_id": "1064324", "station": "Kitimat Forest Ave"},
         "nearby_stations": {"network": "BC-ENV-AQ", "stations": [
             {"id": i, "name": n, "lat": la, "lon": lo, "elevation_m": z} for i, n, la, lo, z in NEAR]}}
HEADER = ("SERIAL_CODE,EMS_ID,STATION_NAME,LATITUDE,LONGITUDE,STATUS,WDIR_VEC,WDIR_UNIT,WSPD_SCLR,WSPD_UNIT,"
          "TEMP,TEMP_UNIT,HUMIDITY,HUMIDITY_UNIT,DATE,DATE_PST")


def quiet(*a, **k):
    pass


def csv_text(temps: dict, date_pst="2026-11-28 11:00", rh=None, extra_rows=()):
    rh = rh or {}
    rows = [HEADER]
    for i, name, la, lo, _ in NEAR:
        if i not in temps:
            continue
        rows.append(f"1,{i},{name},{la},{lo},ON,180.0,Deg.,1.5,m/s,{temps[i]},Deg.C,"
                    f"{rh.get(i, '')},{'% RH' if i in rh else ''},Saturday 28 November 2026 12PM (PCT),{date_pst}")
    rows += list(extra_rows)
    return "\n".join(rows) + "\n"


ALL5 = {i: 5.0 for i, *_ in NEAR}


def station_block(temp=5.2, dew=4.8, minute_at="2026-11-28T20:08:00Z"):
    return {"observed_at": minute_at, "fetched_at": minute_at, "source": "ECCC SWOB real-time",
            "station": {"network": "ECCC", "id": "1064324", "name": "Kitimat Forest Ave", "distance_km": 2.0},
            "values_from": {"minute_at": minute_at, "hourly_at": "2026-11-28T20:00:00Z", "temp": "minute",
                            "dew_point": "hourly", "humidity": "minute", "wind": "hourly", "gust": "hourly"},
            "temp": temp, "dew_point": dew, "humidity": 97, "wind_kmh": 2.0, "wind_dir_deg": 180, "gust_kmh": 5.0,
            "pressure_kpa": 101.2, "pressure_tendency": "steady", "pressure_change_3h_kpa": 0.0,
            "precip_1h_mm": 0.0, "high_so_far": 6.0, "low_so_far": 3.0, "precip_so_far_mm": 0.0,
            "so_far_since": "2026-11-28T06:00:00Z", "so_far_hours": 14, "precip_now": None}


@pytest.fixture
def flat_fg(monkeypatch):
    """First guess 4.0 deg C at every time (the forecast's own tests are in test_hourly.py)."""
    monkeypatch.setattr(nb, "first_guess", lambda *a, **k: 4.0)


def lines_for(store, text, now=NOW):
    bcair.save(store, "kitimat", bcair.parse(text, [s[0] for s in NEAR]))
    return bcair.recent(store, "kitimat", now)


def do_blend(tmp_path, text, block=None, state=None, now=NOW):
    lines = lines_for(tmp_path, text, now)
    st = state if state is not None else {"stations": {}}
    return nb.blend(PLACE, block or station_block(), lines, {"x": {}}, {}, {}, now, ISSUE, st)


# --- the Province's file -------------------------------------------------------

def test_date_pst_is_the_end_of_the_hour_in_standard_time():
    assert bcair.hour_end_utc("2026-11-28 11:00") == dt.datetime(2026, 11, 28, 19, tzinfo=dt.timezone.utc)
    assert bcair.hour_end_utc("2026-07-01 24:00") == dt.datetime(2026, 7, 2, 8, tzinfo=dt.timezone.utc)
    assert bcair.hour_end_utc("garbled") is None


def test_parse_keeps_only_approved_stations_and_met_columns():
    other = "1,E999999,Somewhere Else,49,-123,ON,1,Deg.,1,m/s,9.9,Deg.C,50,% RH,x,2026-11-28 11:00"
    rows = bcair.parse(csv_text({"E223615": 5.1}, extra_rows=[other]), [s[0] for s in NEAR])
    assert [r["EMS_ID"] for r in rows] == ["E223615"]
    assert rows[0]["t"] == "2026-11-28T19:00:00Z"
    assert set(rows[0]) <= {"t", *bcair.KEEP}


def test_values_in_another_unit_are_dropped():
    r = bcair.reading({"t": "x", "TEMP": "41", "TEMP_UNIT": "Deg.F", "WSPD_SCLR": "2", "WSPD_UNIT": "m/s",
                       "HUMIDITY": "", "HUMIDITY_UNIT": ""})
    assert r["temp"] is None and r["wind_kmh"] == pytest.approx(7.2) and r["humidity"] is None


def test_archive_adds_replaces_and_never_duplicates(tmp_path):
    ids = [s[0] for s in NEAR]
    assert bcair.save(tmp_path, "kitimat", bcair.parse(csv_text(ALL5), ids)) == {"added": 6, "changed": 0}
    assert bcair.save(tmp_path, "kitimat", bcair.parse(csv_text(ALL5), ids)) == {"added": 0, "changed": 0}
    changed = {**ALL5, "E223615": 5.4}
    assert bcair.save(tmp_path, "kitimat", bcair.parse(csv_text(changed), ids)) == {"added": 0, "changed": 1}
    lines = (tmp_path / "kitimat" / "bc_air" / "hourly-2026-11.jsonl").read_text().splitlines()
    assert len(lines) == 6 and json.loads(lines[0])["t"] == "2026-11-28T19:00:00Z"


def test_refused_file_is_logged_and_returns_none(tmp_path):
    def refuse(log, **k):
        raise RuntimeError("HTTP 503")
    assert bcair.fetch(PLACE, tmp_path, now=NOW, get=refuse, echo=quiet) is None
    assert '"source": "bc_air"' in (tmp_path / "refusals.jsonl").read_text()


def test_fetch_logs_a_missing_station(tmp_path):
    text = csv_text({i: 5.0 for i, *_ in NEAR[:5]})
    res = bcair.fetch(PLACE, tmp_path, now=NOW, get=lambda log, **k: text, echo=quiet)
    assert res["rows"] == 5 and res["missing"] == ["E282711"]


def test_place_without_nearby_stations_fetches_nothing(tmp_path):
    called = []
    p = {k: v for k, v in PLACE.items() if k != "nearby_stations"}
    assert bcair.fetch(p, tmp_path, get=lambda **k: called.append(1)) is None and not called


# --- the blend -----------------------------------------------------------------

def test_blend_uses_every_passing_station_and_marks_the_values(tmp_path, flat_fg):
    out = do_blend(tmp_path, csv_text(ALL5, rh={"E223615": 95, "E320051": 90}))
    b = out["blend"]
    assert b["status"] == "blended" and b["reason"] is None and b["station_count"] == 7
    w = [s["weight"] for s in b["stations"]]
    assert sum(w) == pytest.approx(1.0, abs=0.03)
    forest = b["stations"][0]
    assert forest["role"] == "station" and forest["weight"] == max(w)  # nearest, freshest
    assert 5.0 <= out["values"]["temp"] <= 5.3
    pub = nb.apply(nowcast.with_condition(station_block(), {}, NOW), out)
    assert pub["temp"] == out["values"]["temp"]
    assert pub["station_values"] == {"temp": 5.2, "dew_point": 4.8, "humidity": 97}
    assert pub["values_from"]["temp"] == "blend" and pub["basis"]["temp"] == "blended"
    assert pub["basis"]["wind_kmh"] == "measured" and pub["wind_kmh"] == 2.0  # wind stays Forest Ave's
    assert b["oldest_at"] == "2026-11-28T19:00:00Z" and b["newest_at"] == "2026-11-28T20:08:00Z"


def test_dew_point_is_the_plain_average_and_humidity_follows(tmp_path, flat_fg):
    out = do_blend(tmp_path, csv_text(ALL5, rh={"E223615": 95, "E320051": 90}))
    tds = [nb.dew_point(5.0, 95), nb.dew_point(5.0, 90), 4.8]
    assert out["values"]["dew_point"] == round(sum(tds) / 3, 1)
    assert abs(out["values"]["humidity"] - nb.humidity(out["values"]["temp"], sum(tds) / 3)) <= 1  # unrounded temp
    assert [s["used_for_dew_point"] for s in out["blend"]["stations"]][:3] == [True, True, False]


def test_impossible_reading_fails_the_range_check(tmp_path, flat_fg):
    out = do_blend(tmp_path, csv_text({**ALL5, "E216670": -2149}))
    s = {x["id"]: x for x in out["blend"]["stations"]}["E216670"]
    assert s["status"] == "failed" and "range" in s["checks_failed"] and s["weight"] is None
    assert out["blend"]["station_count"] == 6


def test_station_far_from_its_neighbours_fails_the_buddy_check(tmp_path, flat_fg):
    out = do_blend(tmp_path, csv_text({**ALL5, "E286269": 15.0}))
    s = {x["id"]: x for x in out["blend"]["stations"]}["E286269"]
    assert s["checks_failed"] == ["buddy"] and s["status"] == "failed"
    assert out["values"]["temp"] < 5.5


def test_jump_of_more_than_8_degrees_in_an_hour_fails_the_step_check(tmp_path, flat_fg):
    state = {"stations": {"E223615": {"readings": {"2026-11-28T18:00:00Z": -5.0}}}}
    out = do_blend(tmp_path, csv_text(ALL5), state=state)
    assert "step" in {x["id"]: x for x in out["blend"]["stations"]}["E223615"]["checks_failed"]


def test_stuck_sensor_fails_when_the_first_guess_moved(tmp_path, monkeypatch):
    monkeypatch.setattr(nb, "first_guess", lambda s, sc, h, t, i: 2.0 + (t.hour % 4))  # moves 3 deg C
    hist = {f"2026-11-28T{h:02d}:00:00Z": 5.0 for h in range(13, 19)}
    out = do_blend(tmp_path, csv_text(ALL5), state={"stations": {"E223615": {"readings": hist}}})
    assert "stuck" in {x["id"]: x for x in out["blend"]["stations"]}["E223615"]["checks_failed"]


def test_stuck_check_needs_the_first_guess_to_move(tmp_path, flat_fg):
    hist = {f"2026-11-28T{h:02d}:00:00Z": 5.0 for h in range(13, 19)}
    out = do_blend(tmp_path, csv_text(ALL5), state={"stations": {"E223615": {"readings": hist}}})
    assert {x["id"]: x for x in out["blend"]["stations"]}["E223615"]["status"] == "used"


def test_dew_point_above_temperature_fails_internal_consistency(tmp_path, flat_fg):
    out = do_blend(tmp_path, csv_text(ALL5), block=station_block(temp=5.2, dew=7.0))
    forest = out["blend"]["stations"][0]
    assert "internal" in forest["checks_failed"] and forest["status"] == "failed"


def test_station_that_fails_often_is_set_aside_until_it_recovers():
    now = dt.datetime(2026, 11, 28, 20, tzinfo=dt.timezone.utc)
    state = {"stations": {"E223615": {"hours": {
        nb._iso(now - dt.timedelta(hours=h)): 1 for h in range(1, 100)}}}}
    nb.update_state(state, [], now)
    assert state["stations"]["E223615"]["set_aside"] is True
    state["stations"]["E223615"]["hours"] = {nb._iso(now - dt.timedelta(hours=h)): 0 for h in range(1, 100)}
    nb.update_state(state, [], now)
    assert state["stations"]["E223615"]["set_aside"] is False


def test_set_aside_station_is_not_used(tmp_path, flat_fg):
    state = {"stations": {"E223615": {"set_aside": True}}}
    out = do_blend(tmp_path, csv_text(ALL5), state=state)
    assert {x["id"]: x for x in out["blend"]["stations"]}["E223615"]["status"] == "set aside"


def test_late_province_file_falls_back_to_the_station_and_says_so(tmp_path, flat_fg):
    out = do_blend(tmp_path, csv_text(ALL5, date_pst="2026-11-28 08:00"))  # 16 UTC: 4.2 h old
    assert out["values"] is None and out["blend"]["status"] == "station_only"
    assert "late" in out["blend"]["reason"]
    pub = nb.apply(station_block(), out)
    assert pub["temp"] == 5.2 and "station_values" not in pub and pub["values_from"]["temp"] == "minute"


def test_missing_province_file_falls_back(tmp_path, flat_fg):
    out = nb.blend(PLACE, station_block(), [], {"x": {}}, {}, {}, NOW, ISSUE, {"stations": {}})
    assert out["blend"]["status"] == "station_only" and "not received" in out["blend"]["reason"]


def test_no_first_guess_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(nb, "first_guess", lambda *a, **k: None)
    out = do_blend(tmp_path, csv_text(ALL5))
    assert out["blend"]["status"] == "station_only" and "first guess" in out["blend"]["reason"]


def test_old_readings_are_not_used(tmp_path, flat_fg):
    lines = lines_for(tmp_path, csv_text(ALL5))
    lines.append({"t": "2026-11-28T16:00:00Z", "EMS_ID": "E999", "TEMP": "5"})  # not approved: ignored
    out = nb.blend(PLACE, station_block(minute_at="2026-11-28T16:00:00Z"), lines, {"x": {}}, {}, {},
                   NOW, ISSUE, {"stations": {}})
    forest = out["blend"]["stations"][0]
    assert forest["status"] == "too old" and out["blend"]["station_count"] == 6


def test_blend_needs_no_open_meteo_call(tmp_path, flat_fg, monkeypatch):
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("network call"))
    do_blend(tmp_path, csv_text(ALL5))


def test_first_guess_is_the_un_nudged_forecast_between_hours():
    # the forecast pieces (hourly.blend_temp) are tested in test_hourly.py
    srcs = {"a": {"temp": {"2026-11-28T20:00": 4.0, "2026-11-28T21:00": 6.0}}}
    scores = {"leads": {"1": {"tmax": {"sources": {"a": {"habit_fix": 0.0, "mse": 1.0}}},
                              "tmin": {"sources": {"a": {"habit_fix": 0.0, "mse": 1.0}}}}}}
    t = dt.datetime(2026, 11, 28, 20, 30, tzinfo=dt.timezone.utc)
    assert nb.first_guess(srcs, scores, {}, t, ISSUE) == pytest.approx(5.0)


# --- the state between runs ------------------------------------------------------

def test_state_counts_each_reading_once_and_trims(tmp_path, flat_fg):
    state = {"stations": {}}
    for _ in range(2):  # the hourly run and the light run see the same hour
        out = do_blend(tmp_path, csv_text(ALL5), state=state)
        nb.update_state(state, out["results"], dt.datetime.fromtimestamp(NOW, dt.timezone.utc))
    g = state["stations"]["E223615"]["gaps"]["2026-11-28"]
    assert g[0] == 1
    later = dt.datetime.fromtimestamp(NOW, dt.timezone.utc) + dt.timedelta(days=40)
    nb.update_state(state, [], later)
    assert state["stations"]["E223615"]["gaps"] == {} and state["stations"]["E223615"]["readings"] == {}


def test_track_record_scales_stay_within_bounds():
    st = {"stations": {"a": {"gaps": {"d": [200, 0, 800]}}, "b": {"gaps": {"d": [200, 0, 50]}},
                       "c": {"gaps": {"d": [200, 0, 200]}}, "d": {}}}
    s = nb.track_scales(st, ["a", "b", "c", "d"])
    assert s == {"a": 4.0, "b": 0.5, "c": 1.0, "d": 1.0}


# --- publish: forecasts unchanged, credit, now-only, log, nightly ---------------

def kitimat_store(tmp_path, with_file=True):
    store = tp.make_store(tmp_path)
    src = store / tp.PLACE["id"]
    dst = store / "kitimat"
    src.rename(dst)
    state = json.loads((dst / "state.json").read_text())
    for m in state.values():
        m["file"] = m["file"].replace(tp.PLACE["id"] + "/", "kitimat/")
    (dst / "state.json").write_text(json.dumps(state))
    for f in dst.glob("2026-11-25/*.json"):
        r = json.loads(f.read_text())
        r["place"] = "kitimat"
        f.write_text(json.dumps(r))
    _write_json(dst / "now.json", station_block(minute_at=iso(tp.NOW - 120)))
    if with_file:
        t = dt.datetime.fromtimestamp(tp.NOW, dt.timezone.utc) - dt.timedelta(hours=1)
        pst = (t - dt.timedelta(hours=8)).strftime("%Y-%m-%d %H:00")
        bcair.save(store, "kitimat", bcair.parse(csv_text(ALL5, date_pst=pst), [s[0] for s in NEAR]))
    return store


def place_for_test():
    return {**PLACE, "truth": tp.PLACE["truth"]}


def publish(tmp_path, store, now=tp.NOW, **kw):
    return pb.publish(place_for_test(), tp.CFG, store, tmp_path / "public", now=now, echo=quiet, **kw)


def strip_now(doc):
    d = copy.deepcopy(doc)
    d.pop("now", None)
    d["credits"] = [c for c in d["credits"] if c != bcair.CREDIT]
    d["verification"]["unverified"] = [x for x in d["verification"]["unverified"] if x != "now.blend"]
    return d


def test_blended_now_leaves_every_forecast_unchanged(tmp_path):
    a = publish(tmp_path / "a", kitimat_store(tmp_path / "a", with_file=True))
    b = publish(tmp_path / "b", kitimat_store(tmp_path / "b", with_file=False))
    assert a["now"]["blend"]["status"] == "blended" and b["now"]["blend"]["status"] == "station_only"
    assert a["now"]["temp"] != b["now"]["temp"]
    assert strip_now(a) == strip_now(b)  # days, today, hourly, blocks, nudge: the same


def test_file_with_a_blend_matches_the_strict_schema_and_credits_the_province(tmp_path):
    doc = publish(tmp_path, kitimat_store(tmp_path))
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert bcair.CREDIT in doc["credits"] and "now.blend" in doc["verification"]["unverified"]
    assert doc["now"]["blend"]["credit"].startswith("Contains information licensed under the Open Government")


def test_old_file_without_a_blend_still_matches_the_schema(tmp_path):
    store = kitimat_store(tmp_path)
    p = {k: v for k, v in place_for_test().items() if k != "nearby_stations"}
    doc = pb.publish(p, tp.CFG, store, tmp_path / "public", now=tp.NOW, echo=quiet)
    assert "blend" not in doc["now"] and bcair.CREDIT not in doc["credits"]
    tp.validate(doc, tp.strict(tp.SCHEMA))


def test_now_only_run_leaves_the_consensus_log_and_ledger_alone(tmp_path):
    store = kitimat_store(tmp_path)
    publish(tmp_path, store, now_only=True)
    assert not (store / "kitimat" / pb.CONSENSUS_LOG).exists()
    assert not (store / "kitimat" / pb.LEDGER).exists()
    assert len((store / "kitimat" / "now_log.jsonl").read_text().splitlines()) == 1
    publish(tmp_path, store)
    assert (store / "kitimat" / pb.CONSENSUS_LOG).exists() and (store / "kitimat" / pb.LEDGER).exists()


def test_alerts_only_run_saves_nothing_in_the_store(tmp_path):
    """The fast alerts job runs beside the refresh, now and nightly jobs. On
    15 Dec 2026 it also saved bc_air/checks.json, and three of their runs failed
    on the conflict. It must read the check state and never save it."""
    store = kitimat_store(tmp_path)
    publish(tmp_path / "hourly", store)  # the hourly job writes the state
    before = {p.relative_to(store): p.read_bytes() for p in store.rglob("*") if p.is_file()}
    assert bcair.folder(store, "kitimat").relative_to(store) / nb.CHECKS in before
    doc = publish(tmp_path / "alerts", store, now=tp.NOW + 600, alerts_only=True)
    assert doc["now"]["blend"]["status"] == "blended"
    after = {p.relative_to(store): p.read_bytes() for p in store.rglob("*") if p.is_file()}
    assert after == before


def test_now_log_records_the_blend_and_every_reading(tmp_path):
    store = kitimat_store(tmp_path)
    doc = publish(tmp_path, store)
    ln = json.loads((store / "kitimat" / "now_log.jsonl").read_text().splitlines()[-1])["now"]
    assert ln["temp"] == doc["now"]["temp"] and ln["station_values"]["temp"] == 5.2
    assert ln["blend"]["status"] == "blended"
    rows = ln["blend_detail"]["readings"]
    assert len(rows) == 7 and all(len(r) == len(ln["blend_detail"]["fields"]) for r in rows)
    assert (store / "kitimat" / "bc_air" / nb.CHECKS).exists()


def test_nightly_hides_each_station_and_compares_with_the_station_alone(tmp_path):
    store = kitimat_store(tmp_path)
    publish(tmp_path, store)
    lines = nowcast._lines(store / "kitimat" / "now_log.jsonl")
    h = nb.hide_a_station(lines, place_for_test(), "2026-01-01T00:00:00Z")
    assert h["all"]["n"] == 7 and set(h["stations"]) == {"1064324"} | {s[0] for s in NEAR}
    assert h["all"]["n_vs_station_only"] == 6  # every station but Forest Ave itself
    assert h["all"]["station_only_miss"] == pytest.approx(0.2, abs=0.01)  # 5.2 vs 5.0
    out = nowcast.score(store, "kitimat", tp.NOW + 3600, place_for_test())
    assert out["hide_a_station"]["all"]["n"] == 7 and out["shown_in_app"] is False
