"""Job 31 and 32: eight family test places, archive gate, full 14-day scoring, missing normal, Yuma/NOAA."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import citypage, eccc, eccc_shadow, noaa, obs, places  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc import score as sc  # noqa: E402
from wxc import townblend as tb  # noqa: E402
import backtest as bt  # noqa: E402
import refresh as refresh_script  # noqa: E402
import score as score_script  # noqa: E402
import test_publish as tp  # noqa: E402
import test_refresh as tr  # noqa: E402
import test_score as ts  # noqa: E402

EXPECTED_IDS = [
    "kitimat",
    "terrace",
    "lakelse-lake",
    "mk-bay-marina",
    "victoria",
    "powell-river",
    "squamish",
    "burnaby",
    "vancouver",
    "tsawwassen",
    "ottawa",
    "yuma",
]

PLAIN_IDS = {"lakelse-lake", "mk-bay-marina", "tsawwassen"}
CATALOGUE_TRUTH_IDS = {"victoria", "powell-river", "squamish", "burnaby", "vancouver", "ottawa", "yuma"}


def quiet(*a, **k):
    pass


# --- places.json & selection -------------------------------------------------

def test_selection_with_catalogue_enabled_needs_no_archive_for_truth_places(monkeypatch, tmp_path):
    """All 12 places select with PLACE_CATALOGUE=1 when only non-pending plain places
    (lakelse-lake and mk-bay-marina) are in catalogue-archive.json."""
    real_places = json.loads((ROOT / "config" / "places.json").read_text())
    real_archive = json.loads((ROOT / "config" / "catalogue-archive.json").read_text())
    # Keep only the verified plain places in the archive; remove terrace to prove truth places need none.
    plain_only_archive = {k: v for k, v in real_archive.items() if k in ("lakelse-lake", "mk-bay-marina")}
    (tmp_path / "places.json").write_text(json.dumps(real_places))
    (tmp_path / "catalogue-archive.json").write_text(json.dumps(plain_only_archive))

    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    sel = places.selected(config=tmp_path)
    assert [p["id"] for p in sel] == EXPECTED_IDS

    cat = places.catalogue(sel)
    assert [p["id"] for p in cat["places"]] == EXPECTED_IDS
    assert [p["station_checked"] for p in cat["places"]] == [pid not in PLAIN_IDS for pid in EXPECTED_IDS]


def test_real_config_selects_all_12_places_with_catalogue_enabled(monkeypatch):
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    sel = places.selected()
    assert [p["id"] for p in sel] == EXPECTED_IDS
    by_id = {p["id"]: p for p in sel}
    assert "note" in by_id["burnaby"]["truth"] and "11.5 km" in by_id["burnaby"]["truth"]["note"]
    assert "note" in by_id["squamish"]["truth"] and "9.1 km" in by_id["squamish"]["truth"]["note"]
    assert by_id["tsawwassen"]["truth"] is None
    assert by_id["tsawwassen"]["archive"] == "pending"
    assert by_id["yuma"]["truth"]["network"] == "NOAA"
    assert "eccc_city_forecast" not in by_id["yuma"]
    assert "obs_station" not in by_id["yuma"]
    assert "normal" not in by_id["yuma"]
    for pid in CATALOGUE_TRUTH_IDS:
        assert not by_id[pid].get("light")
        assert pid in bt.PLACES


def test_plain_place_without_pending_still_requires_archive(monkeypatch, tmp_path):
    cfg = {"places": [
        {"id": "sample-plain", "name": "Sample", "lat": 49.0, "lon": -123.0, "elevation_m": 10,
         "timezone": "America/Vancouver", "truth": None, "status": "catalogue"},
    ]}
    (tmp_path / "places.json").write_text(json.dumps(cfg))
    (tmp_path / "catalogue-archive.json").write_text("{}")
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    with pytest.raises(ValueError, match="verified archive"):
        places.selected(config=tmp_path)


def test_pending_archive_plain_place_publishes_model_mean_with_unverified_note(tmp_path):
    store = tp.make_store(tmp_path)
    (store / tp.PLACE["id"] / "scores.json").unlink()
    place = {**tp.PLACE, "status": "catalogue", "truth": None, "archive": "pending"}
    assert places.plain(place) is True
    doc = pb.publish(place, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert doc["place"]["verification_note"] == places.UNVERIFIED
    assert doc["place"]["consensus_only"] is True
    assert all(d["certainty"] is None and d["tier"] is None for d in doc["days"])


# --- catalogue refresh & full nightly scoring --------------------------------

def test_catalogue_truth_places_refresh_plain_and_score_all_14_days(tmp_path, monkeypatch):
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    by_id = {p["id"]: p for p in places.selected()}
    for pid in CATALOGUE_TRUTH_IDS:
        p = by_id[pid]
        assert not p.get("light")
        assert places.refresh_plain(p) is True
        assert places.plain(p) is False
        assert all(tb.scored(p, L, var) for L in range(1, 15) for var in ("tmax", "tmin", "pcp"))

    cat_place = {**tr.PLACE, "status": "catalogue",
                 "truth": {"network": "ECCC", "climate_id": "1018611", "station": "Victoria Gonzales CS"}}
    api = tr.FakeAPI(tr.all_meta())
    r = rf.refresh(cat_place, tr.CFG, tmp_path, now=tr.NOW, get=api, echo=quiet)
    assert r["checked"] == 2  # deterministic only, no ensemble
    assert r["pulled"] == ["ecmwf_ifs", "gfs_seamless"]
    assert api.extra == []  # no shadow extra hourly variables


def test_refresh_script_dry_run_lists_all_12_places_without_counted_calls(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    meta = {"last_run_initialisation_time": tr.RUN, "last_run_availability_time": tr.NOW - 3600}
    seen_urls = []

    def fake_get(url, tries=3, log=print):
        seen_urls.append(url)
        assert "/static/meta.json" in url
        return meta

    real_refresh = rf.refresh
    monkeypatch.setattr(refresh_script, "STORE", tmp_path)
    monkeypatch.setattr(refresh_script, "refresh",
                        lambda place, cfg, store, **kw: real_refresh(
                            place, cfg, store, now=tr.NOW, get=fake_get, echo=quiet, **kw))
    monkeypatch.setattr(refresh_script.om, "usage", [])
    monkeypatch.setattr(sys, "argv", ["refresh.py", "--dry-run"])
    rc = refresh_script.main()
    out = capsys.readouterr().out
    assert rc == 0
    for p in places.selected():
        assert f"{p['name']}:" in out
    assert "Open-Meteo: no counted calls" in out
    assert len(seen_urls) > 0


# --- missing normal path -----------------------------------------------------

@pytest.mark.parametrize("normal_val", ["absent", None])
def test_missing_normal_skips_normal_source_in_score_and_publish(tmp_path, monkeypatch, normal_val):
    monkeypatch.setattr(sc.hz, "PACE_S", 0)
    place = {**ts.PLACE, "name": "Victoria", "timezone": "America/Vancouver", "status": "catalogue"}
    if normal_val is None:
        place["normal"] = None

    def fail_normal(cid):
        raise AssertionError("normal should not be fetched when absent")

    res = sc.score(place, ts.CFG, tmp_path, issue=ts.ISSUE, get=ts.fake_get, fetch_obs=ts.obs_payload,
                   fetch_normal=fail_normal, echo=quiet)
    scores = res["scores"]
    assert scores["normal"] is None
    assert scores["method"]["normal_from_lead"] is None
    assert scores["method"]["pcp_normal_from_lead"] is None
    assert scores["method"]["pop_mix_from_lead"] is None
    assert "scored" not in scores
    assert set(scores["long_sources_with_history"]) == set(ts.CFG["deterministic_pool"])
    for L in range(8, 15):
        lead_stats = scores["leads"][str(L)]
        assert lead_stats["tmax"]["consensus_mae"] is not None
        for var in ("tmax", "tmin", "pcp"):
            srcs = lead_stats[var]["sources"]
            assert sc.NORMAL not in srcs
            assert any(st.get("weight") is not None for st in srcs.values())
    assert not sc.why_unusable(scores)

    # Now publish using the full-scored catalogue place with no normal: days 8 to 14 get Certainty.
    store = tp.make_store(tmp_path / "pub")
    pub_place = {**tp.PLACE, "status": "catalogue"}
    if normal_val is None:
        pub_place["normal"] = None
    doc = pb.publish(pub_place, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert "normals" not in doc
    assert all("normal" not in d for d in doc["days"])
    assert all(s["id"] != sc.NORMAL for s in doc["sources"])
    assert all(w["id"] != sc.NORMAL for d in doc["days"] for w in d["weights"])
    assert all("scored" not in d for d in doc["days"])
    assert all(d["certainty"] is not None and d["tier"] is not None for d in doc["days"])


def test_catalogue_place_with_normal_scores_and_publishes_days_8_to_14(tmp_path, monkeypatch):
    monkeypatch.setattr(sc.hz, "PACE_S", 0)
    place = {
        **ts.PLACE,
        "id": "vancouver",
        "name": "Vancouver",
        "timezone": "America/Vancouver",
        "status": "catalogue",
        "normal": {"climate_id": "1105669", "station": "N Vancouver Wharves", "period": "1991-2020"},
    }
    norm_days = [dt.date(1995, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    norm_payload = [{
        "type": "FeatureCollection",
        "features": [
            {"properties": {"LOCAL_DATE": f"{d} 00:00:00", "MAX_TEMPERATURE": 10.0,
                            "MIN_TEMPERATURE": 4.0, "TOTAL_PRECIPITATION": 3.0}}
            for d in norm_days
        ],
    }]

    res = sc.score(place, ts.CFG, tmp_path, issue=ts.ISSUE, get=ts.fake_get, fetch_obs=ts.obs_payload,
                   fetch_normal=lambda cid: norm_payload, echo=quiet)
    scores = res["scores"]
    assert scores["normal"] is not None
    assert scores["method"]["normal_from_lead"] == sc.hz.NORMAL_FROM_LEAD
    assert "scored" not in scores
    assert sc.NORMAL in scores["leads"]["14"]["tmax"]["sources"]
    assert not sc.why_unusable(scores)

    store = tp.make_store(tmp_path / "pub")
    (store / tp.PLACE["id"] / "history").mkdir(parents=True, exist_ok=True)
    (store / tp.PLACE["id"] / "history" / "normal_records_1105669.json").write_text(json.dumps(norm_payload))
    pub_place = {
        **tp.PLACE,
        "status": "catalogue",
        "normal": {"climate_id": "1105669", "station": "N Vancouver Wharves", "period": "1991-2020"},
    }
    doc = pb.publish(pub_place, tp.CFG, store, tmp_path / "out", now=tp.NOW, echo=quiet)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert doc["normals"]["station"]["id"] == "1105669"
    assert all("normal" in d for d in doc["days"])
    assert all("scored" not in d for d in doc["days"])
    assert all(d["certainty"] is not None and d["tier"] is not None for d in doc["days"])


# --- NOAA module & Yuma end-to-end -------------------------------------------

def test_noaa_daily_url_and_parse_fixture():
    url = noaa.daily_url("USW00003145", "2026-05-01", "2026-11-25")
    assert url.startswith("https://www.ncei.noaa.gov/access/services/data/v1?")
    assert "dataset=daily-summaries" in url
    assert "stations=USW00003145" in url
    assert "startDate=2026-05-01" in url
    assert "endDate=2026-11-25" in url
    assert "dataTypes=TMAX%2CTMIN%2CPRCP" in url
    assert "units=metric" in url
    assert "format=json" in url

    fixture = json.loads((ROOT / "tests" / "fixtures" / "noaa-yuma-sample.json").read_text())
    assert noaa.station_problem(fixture) is None
    df = noaa.parse_daily(fixture)
    assert list(df.columns) == ["tmax", "tmin", "pcp"]
    assert list(df.index) == [dt.date(2026, 11, d) for d in (1, 2, 3, 4)]
    assert df.at[dt.date(2026, 11, 1), "tmax"] == pytest.approx(28.9)
    assert df.at[dt.date(2026, 11, 1), "tmin"] == pytest.approx(12.8)
    assert df.at[dt.date(2026, 11, 1), "pcp"] == pytest.approx(0.0)
    assert df.at[dt.date(2026, 11, 2), "tmax"] == pytest.approx(27.2)
    assert df.at[dt.date(2026, 11, 2), "pcp"] == pytest.approx(2.5)
    assert pd.isna(df.at[dt.date(2026, 11, 3), "pcp"])
    assert pd.isna(df.at[dt.date(2026, 11, 4), "tmax"])

    # Same shape as eccc.parse_daily.
    eccc_df = eccc.parse_daily(ts.obs_payload())
    assert list(df.columns) == list(eccc_df.columns)
    assert df.index.name == eccc_df.index.name


def test_noaa_station_problem_rejects_bad_payloads():
    assert noaa.station_problem([]) is not None
    assert noaa.station_problem({}) is not None
    assert noaa.station_problem([{"STATION": "USW00003145"}]) is not None


def test_yuma_noaa_scoring_with_lag_and_publish_without_eccc(tmp_path, monkeypatch):
    monkeypatch.setattr(sc.hz, "PACE_S", 0)
    yuma = {
        "id": "yuma",
        "name": "Yuma",
        "lat": 32.6927,
        "lon": -114.6277,
        "elevation_m": 63,
        "timezone": "America/Phoenix",
        "truth": {
            "network": "NOAA",
            "station_id": "USW00003145",
            "station": "Yuma MCAS",
            "icao": "KNYL",
        },
        "sky_breaks_k": {"1": 2, "2": 2, "3": 2},
        "status": "catalogue",
    }

    # NCEI lags ~10 days: omit the 10 most recent days before ISSUE.
    lag_cutoff = ts.ISSUE - dt.timedelta(days=10)
    noaa_rows = [
        {"DATE": d.isoformat(), "STATION": "USW00003145",
         "TMAX": f"{ts.TRUTH[d]:.1f}", "TMIN": f"{ts.TRUTH[d] - 4.6:.1f}", "PRCP": "2.4"}
        for d in ts.DAYS if d <= lag_cutoff
    ]

    called = []

    def fake_noaa_fetch(station_id, start, end):
        called.append((station_id, start, end))
        return noaa_rows

    monkeypatch.setattr(noaa, "fetch_daily", fake_noaa_fetch)
    res = sc.score(yuma, ts.CFG, tmp_path, issue=ts.ISSUE, get=ts.fake_get, echo=quiet)
    scores = res["scores"]
    assert called and called[0][0] == "USW00003145"
    assert scores["obs_through"] == lag_cutoff.isoformat()
    assert "scored" not in scores
    assert all(str(L) in scores["leads"] for L in range(8, 15))
    assert (tmp_path / "yuma" / "history" / "noaa_daily_USW00003145.json").exists()
    assert noaa.CREDIT in scores["credit"]
    assert eccc.CREDIT not in scores["credit"]
    # Second nightly run recognises NOAA lag and does not re-score unnecessarily.
    assert sc.already_scored(tmp_path, "yuma", ts.ISSUE) is True

    # ECCC features skip cleanly for Yuma.
    assert obs.fetch_now(yuma, tmp_path, now=tp.NOW, echo=quiet) is None
    assert citypage.fetch(yuma, tmp_path, now=tp.NOW, echo=quiet) is None
    assert citypage.load_fog(tmp_path, yuma, tp.NOW) is None
    assert citypage.load_alerts(tmp_path, yuma, tp.NOW) is None
    assert eccc_shadow.score(tmp_path, yuma, now=tp.NOW) is None

    # Publish Yuma cleanly without ECCC city forecast, alerts, fog, obs, or normal.
    pub_store = tmp_path / "pub_store"
    state = {}
    for m in tp.POOL:
        rec = {**tp.pull(m), "place": "yuma"}
        rel = f"yuma/2026-11-25/{m}.json"
        rf._write_json(pub_store / rel, rec)
        state[m] = {"runs": {m: tp.RUN}, "fetched_unix": tp.NOW - 3600,
                    "fetched_at": pb.iso(tp.NOW - 3600), "file": rel}
    rf._write_json(pub_store / "yuma" / "state.json", state)
    rf._write_json(pub_store / "yuma" / "scores.json", tp.scores())
    doc = pb.publish(yuma, tp.CFG, pub_store, tmp_path / "out", now=tp.NOW, echo=quiet)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    assert doc["place"]["truth_station"] == {"network": "NOAA", "id": "USW00003145", "name": "Yuma MCAS"}
    assert doc["place"]["consensus_only"] is False
    assert all("scored" not in d for d in doc["days"])
    assert all(d["certainty"] is not None and d["tier"] is not None for d in doc["days"])
    assert "fog" not in doc and "alerts" not in doc and "now" not in doc and "normals" not in doc
    credit_texts = [c["text"] for c in doc["credits"]]
    assert any("NOAA" in t for t in credit_texts)
    assert not any("Environment and Climate Change Canada" in t for t in credit_texts)
