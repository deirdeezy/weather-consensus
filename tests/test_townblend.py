"""Town blend (to-do #71): weights from the airport, habit fix and Certainty
against the town station, highs and lows on days 1 to 7 only (no network)."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import publish as pb  # noqa: E402
from wxc import score as sc  # noqa: E402
from wxc import townblend as tb  # noqa: E402

import test_publish as fixture
from wxc import nowcast  # noqa: E402

ISSUE = dt.date(2026, 11, 25)
START = ISSUE - dt.timedelta(days=sc.HISTORY_DAYS)
DAYS = [START + dt.timedelta(days=i) for i in range(sc.HISTORY_DAYS + 16)]
POOL = ["steady", "middle", "wild"]
CFG = {"deterministic_pool": POOL}
PLACE = {"id": "town", "name": "Town", "lat": 54.52, "lon": -128.61, "elevation_m": 81,
         "status": "catalogue", "timezone": "America/Vancouver",
         "truth": {"network": "ECCC", "climate_id": "1068134", "station": "Terrace A (airport)"},
         "town_blend": {"airport": {"lat": 54.47, "lon": -128.58, "elevation_m": 217},
                        "town_station": {"network": "BC-ENV-AQ", "id": "E300350",
                                         "name": "Terrace Skeena Middle School"}}}
TOWN = {d: 5 + 6 * np.sin(i / 20) for i, d in enumerate(DAYS)}  # town day maxima of hourly means
AIR = {d: TOWN[d] - 1.5 for d in DAYS}                            # the airport runs cooler
HABIT = {"steady": 1.0, "middle": 0.0, "wild": -2.0}
# The airport record ranks the sources the other way round from the town:
# weights must follow the airport.
NOISE_AIR = {"steady": 2.0, "middle": 1.0, "wild": 0.3}
NOISE_TOWN = {"steady": 0.3, "middle": 1.0, "wild": 2.0}


def prev_payload(model, truth, noise, seed):
    rng = np.random.default_rng(seed + len(model))
    h = {"time": []}
    for L in sc.LEADS:
        h[f"temperature_2m_previous_day{L}"] = []
        h[f"precipitation_previous_day{L}"] = []
    for d in DAYS:
        err = {L: HABIT[model] + rng.normal(0, noise[model]) for L in sc.LEADS}
        for k in range(24):
            t = dt.datetime.combine(d, dt.time(6)) + dt.timedelta(hours=k)
            h["time"].append(t.strftime("%Y-%m-%dT%H:%M"))
            for L in sc.LEADS:
                h[f"temperature_2m_previous_day{L}"].append(truth[d] + err[L] - 0.2 * k)
                h[f"precipitation_previous_day{L}"].append(0.1)
    return {"hourly": h}


def fake_get(url, tries=8, log=print):
    model = url.split("models=")[1].split("&")[0]
    if "latitude=54.47" in url:
        return prev_payload(model, AIR, NOISE_AIR, 1)
    assert "latitude=54.52" in url
    return prev_payload(model, TOWN, NOISE_TOWN, 2)


def airport_obs(*_):
    feats = [{"properties": {"LOCAL_DATE": f"{d} 00:00:00", "MAX_TEMPERATURE": AIR[d],
                             "MIN_TEMPERATURE": AIR[d] - 4.6, "TOTAL_PRECIPITATION": 2.4}}
             for d in DAYS if d < ISSUE]
    return {"type": "FeatureCollection", "features": feats}


def town_csv(days, kind="recent"):
    """The Province's file: hour-ending fixed PST. Day max at 06 UTC, min 23 hours later."""
    if kind == "recent":
        rows = ["EMS_ID,STATION_NAME,PARAMETER,DATE_PST,REPORTED_VALUE,UNITS"]
    else:
        rows = ["DATE_PST,EMS_ID,STATION_NAME,TEMP_MEAN,TEMP_MEAN_UNITS"]
    for d in days:
        for k in range(24):
            start = dt.datetime.combine(d, dt.time(6)) + dt.timedelta(hours=k)
            pst = (start - dt.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M")
            v = TOWN[d] - 0.2 * k
            rows.append(f"E300350,Terrace Skeena Middle School,TEMP,{pst},{v},°C" if kind == "recent"
                        else f"{pst},E300350,Terrace Skeena Middle School,{v},°C")
    rows.append("E999999,Elsewhere,TEMP,2026-11-20 01:00,4.0,°C" if kind == "recent"
                else "2026-11-20 01:00,E999999,Elsewhere,4.0,°C")
    return "\n".join(rows) + "\n"


def town_text(url):
    past = [d for d in DAYS if d < ISSUE]
    return town_csv(past[-30:]) if "TEMP.csv" in url else town_csv(past, "ytd")


def run(store, get_text=town_text, now=None):
    now = now or int(dt.datetime(2026, 11, 25, 9, 0, tzinfo=dt.timezone.utc).timestamp())
    orig = tb._get_text
    tb._get_text = get_text
    try:
        return sc.score(PLACE, CFG, store, issue=ISSUE, get=fake_get, fetch_obs=airport_obs,
                        echo=lambda *a: None, now=now)
    finally:
        tb._get_text = orig


# --- pieces -------------------------------------------------------------------

def test_scored_switch():
    assert all(tb.scored(PLACE, L, v) for L in range(1, 8) for v in ("tmax", "tmin"))
    assert not any(tb.scored(PLACE, L, v) for L in range(8, 15) for v in ("tmax", "tmin"))
    assert not any(tb.scored(PLACE, L, "pcp") for L in range(1, 15))
    kitimat = {"truth": {"climate_id": "1064324"}}
    assert all(tb.scored(kitimat, L, v) for L in range(1, 15) for v in ("tmax", "tmin", "pcp"))
    assert not tb.scored({"truth": None}, 1, "tmax")


def test_province_files_parse_to_hour_start_utc():
    day = DAYS[-20]
    for kind in ("recent", "ytd"):
        h = tb.parse_hours(town_csv([day], kind), "E300350")
        assert len(h) == 24  # the other station's row is dropped
        assert h[f"{day}T06:00"] == pytest.approx(TOWN[day])
    assert tb.hour_start_utc("2026-12-01 01:00") == "2026-12-01T08:00"
    bad = "EMS_ID,PARAMETER,DATE_PST,REPORTED_VALUE,UNITS\nE300350,TEMP,2026-11-20 01:00,99,°C\n" \
          "E300350,TEMP,2026-11-20 02:00,5,°F\nE300350,HUMIDITY,2026-11-20 03:00,5,°C\n"
    assert tb.parse_hours(bad, "E300350") == {}


def test_town_series_is_corrected_to_true_extremes():
    day = dt.date(2026, 11, 10)
    hours = tb.parse_hours(town_csv([day]), "E300350")
    T = tb.town_series(hours)
    assert T.at[day, "tmax"] == pytest.approx(TOWN[day] + tb.SPOT_GAP[11][0] + tb.MEAN_SMOOTHING[0])
    assert T.at[day, "tmin"] == pytest.approx(TOWN[day] - 4.6 + tb.SPOT_GAP[11][1] - tb.MEAN_SMOOTHING[1])
    assert T["pcp"].isna().all()


# --- nightly ------------------------------------------------------------------

def test_nightly_weights_from_airport_habit_fix_from_town(tmp_path):
    s = run(tmp_path)["scores"]
    assert sorted(s["leads"], key=int) == [str(L) for L in range(1, 8)]
    assert all(set(v) == {"tmax", "tmin", "pcp_airport"} for v in s["leads"].values())
    assert s["scored"] == {"leads": list(range(1, 8)), "vars": ["tmax", "tmin"]}
    d1 = s["leads"]["1"]["tmax"]
    w = {m: v["weight"] for m, v in d1["sources"].items()}
    mse = {m: v["mse"] for m, v in d1["sources"].items()}
    assert mse["wild"] < mse["middle"] < mse["steady"]  # the airport's ranking, not the town's
    assert w["steady"] < w["middle"] <= w["wild"]
    month_gap = tb.SPOT_GAP[11][0] + tb.MEAN_SMOOTHING[0]
    assert d1["sources"]["steady"]["habit_fix"] == pytest.approx(1.0 - month_gap, abs=0.25)  # the town's habit
    assert d1["consensus_mae"] is not None and d1["spread_ref"] is not None
    assert s["truth"]["station"] == "Terrace A (airport)" and s["town_station"]["id"] == "E300350"
    assert s["credit"][1].startswith("Based on Environment and Climate Change Canada data")
    assert s["credit"][2] == tb.CREDIT
    assert s["method"]["town_blend"] == tb.METHOD and s["downloads_stale"] == []
    hist = tmp_path / "town" / "history"
    assert (hist / "airport" / "eccc_daily_1068134.json").exists()
    assert (hist / "airport" / "prev_steady.json").exists() and (hist / "prev_steady.json").exists()
    saved = json.loads((hist / "town_E300350.json").read_text())
    assert saved["station"] == "E300350" and len(saved["hours"]) > 24 * 150  # seeded from year to date
    assert sc.why_unusable(s) == []


def test_town_station_down_uses_saved_hours_and_is_stale(tmp_path):
    run(tmp_path)

    def down(url):
        raise TimeoutError("Province down")

    s = run(tmp_path, get_text=down)["scores"]
    stale = [x for x in s["downloads_stale"] if x["download"] == "town_station"]
    assert stale and stale[0]["used"] == "saved hours"
    assert sc.why_unusable(s) == []


def test_no_town_series_never_falls_back_to_airport_only(tmp_path):
    def down(url):
        raise TimeoutError("Province down")

    with pytest.raises(sc.ScoresRejected) as e:
        run(tmp_path, get_text=down)
    assert e.value.why == ["days 1 to 7: no stats"]
    assert not (tmp_path / "town" / "scores.json").exists()


def test_airport_station_down_means_no_new_scores(tmp_path):
    def down(*a):
        raise TimeoutError("ECCC down")

    orig = tb._get_text
    tb._get_text = town_text
    try:
        with pytest.raises(RuntimeError, match="truth station"):
            sc.score(PLACE, CFG, tmp_path, issue=ISSUE, get=fake_get, fetch_obs=down,
                     echo=lambda *a: None)
    finally:
        tb._get_text = orig
    assert not (tmp_path / "town" / "scores.json").exists()


def test_town_consensus_matches_blend_row_by_row(tmp_path):
    """The nightly's consensus arithmetic is publish's cs.blend for each day."""
    from wxc import consensus as cs
    rng = np.random.default_rng(3)
    idx = pd.Index([DAYS[0] + dt.timedelta(days=i) for i in range(120)])
    T = pd.Series(rng.normal(5, 3, len(idx)), index=idx)
    Ft = pd.DataFrame({m: T + HABIT[m] + rng.normal(0, NOISE_TOWN[m], len(idx)) for m in POOL}, index=idx)
    Ft.iloc[100:, 2] = np.nan  # a source that stops
    mse = pd.DataFrame({"steady": 4.0, "middle": 1.0, "wild": 0.1}, index=idx)
    cons, _, bias = tb.town_consensus(Ft, T, mse, 1)
    for i in (90, 110):
        want, _, _ = cs.blend(Ft.iloc[i], bias.iloc[i], mse.iloc[i])
        assert cons.iloc[i] == pytest.approx(want)


# --- publish --------------------------------------------------------------------

def test_published_town_blend(tmp_path):
    s = run(tmp_path)["scores"]
    place = {**PLACE, "id": fixture.PLACE["id"]}
    cfg = {"deterministic_pool": fixture.POOL, "labels": {}}
    # the fixture's sources, with the nightly's day 1 to 7 stats renamed onto them
    names = dict(zip(POOL, fixture.POOL))
    s["leads"] = {L: {v: {**x, "sources": {names[m]: st for m, st in x["sources"].items()}}
                      for v, x in by.items()} for L, by in s["leads"].items()}
    store = fixture.make_store(tmp_path / "hourly")
    sources = nowcast.load_sources(store, fixture.PLACE["id"], fixture.POOL, fixture.NOW)
    doc = pb.build(place, cfg, s, fixture._pulls(), fixture.normal_table(), fixture.NOW,
                   hourly_inputs={"sources": sources, "hourly_scores": {"ignored": True}})
    fixture.validate(doc, fixture.strict(fixture.SCHEMA))
    days = doc["days"]
    assert [d["scored"] for d in days[:7]] == [{"high": True, "low": True, "precip": False}] * 7
    assert [d["scored"] for d in days[7:]] == [{"high": False, "low": False, "precip": False}] * 7
    assert all(d["certainty"] is not None and d["tier"] for d in days[:7])
    assert all(d["certainty"] is None and d["tier"] is None for d in days[7:])
    for d in days[7:]:  # plain average: equal weights, no normal
        ws = [w["weight"] for w in d["weights"]]
        assert len(set(ws)) == 1 and all(w["id"] != "normal" for w in d["weights"])
    assert "normals" not in doc and "normal" not in days[8]
    # No hourly truth yet: the hours are a plain average, unverified (to-do #75).
    assert doc["hourly"]["method"] == doc["blocks"]["method"] == "plain_average_beta_v1"
    assert doc["today"]["verified"] is False and "hourly" in doc["verification"]["unverified"]
    ts = doc["place"]["truth_station"]
    assert ts["name"] == "Terrace A (airport)" and ts["id"] == "1068134"
    assert ts["town_correction"] == {"network": "BC-ENV-AQ", "id": "E300350",
                                     "name": "Terrace Skeena Middle School"}
    assert doc["place"]["consensus_only"] is False and (doc["place"]["lat"], doc["place"]["lon"]) == (54.52, -128.61)
    texts = [c["text"] for c in doc["credits"]]
    assert texts[0] == pb.OPEN_METEO["text"]
    assert texts[1].startswith("Based on Environment and Climate Change Canada data")
    assert "Open Government Licence – British Columbia" in texts[2]
    assert pb.ECCC["text"] not in texts


def test_a_place_without_a_town_blend_publishes_no_scored_field():
    doc = pb.build(fixture.PLACE, fixture.CFG, fixture.scores(), fixture._pulls(), None, fixture.NOW)
    assert all("scored" not in d for d in doc["days"])
    assert "town_correction" not in doc["place"]["truth_station"]


def test_town_blend_refreshes_like_a_plain_place():
    from wxc import places
    assert places.refresh_plain(PLACE) and places.refresh_plain({"status": "catalogue", "truth": None})
    assert not places.refresh_plain(fixture.PLACE)
    assert not places.plain(PLACE)


def test_config_terrace_is_a_town_blend_at_the_town_point():
    terrace = next(p for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]
                   if p["id"] == "terrace")
    assert (terrace["lat"], terrace["lon"], terrace["elevation_m"]) == (54.52167, -128.6075, 81)
    assert terrace["truth"] == {"network": "ECCC", "climate_id": "1068134", "station": "Terrace A (airport)"}
    assert terrace["town_blend"]["town_station"]["id"] == "E300350"
    assert terrace["town_blend"]["airport"] == {"lat": 54.4686, "lon": -128.5783, "elevation_m": 217}
