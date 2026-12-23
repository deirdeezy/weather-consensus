"""A place checked by the BC air station beside it (MK Bay Marina, Kitimat Haisla Village), and Yuma's recent days."""
import datetime as dt
import json
from pathlib import Path

import pytest

import test_townblend as tt
from wxc import airscore, eccc_shadow, noaa, places, publish as pb, score as sc, townblend as tb

PLACE = {"id": "bay", "name": "Bay", "lat": 54.52, "lon": -128.6, "elevation_m": 2, "timezone": "America/Vancouver",
         "status": "catalogue", "scored_leads_by_var": {v: list(range(1, 8)) for v in ("tmax", "tmin")},
         "truth": {"network": "BC-ENV-AQ", "station_id": "E300350", "station": "Next door"}}


def run(store, get_text=tt.town_text, monkeypatch=None):
    monkeypatch.setattr(tb, "_get_text", get_text)
    return sc.score(PLACE, tt.CFG, store, issue=tt.ISSUE, get=tt.fake_get, echo=lambda *a: None, fetch_hours=None,
                    fetch_obs=lambda *a: pytest.fail("no ECCC or NOAA download for this place"),
                    now=int(dt.datetime(2026, 11, 25, 9, tzinfo=dt.timezone.utc).timestamp()))


def test_highs_and_lows_learn_from_the_station_beside_it(tmp_path, monkeypatch):
    s = run(tmp_path, monkeypatch=monkeypatch)["scores"]
    assert s["scored"] == {"leads": list(range(1, 8)), "vars": ["tmax", "tmin"]} and sc.why_unusable(s) == []
    assert sorted(s["leads"], key=int) == [str(L) for L in range(1, 8)]
    assert all(set(v) == {"tmax", "tmin"} for v in s["leads"].values())  # no gauge there: rain is never scored
    d1 = s["leads"]["1"]["tmax"]
    assert d1["consensus_mae"] is not None and d1["sources"]["steady"]["weight"] > d1["sources"]["wild"]["weight"]
    assert s["credit"][-1] == tb.CREDIT


def test_no_hours_means_no_new_scores(tmp_path, monkeypatch):
    def down(url):
        raise TimeoutError("Province down")

    with pytest.raises(RuntimeError, match="nearby station"):
        run(tmp_path, get_text=down, monkeypatch=monkeypatch)
    assert not (tmp_path / "bay" / "scores.json").exists()


def test_config_marina_is_checked_and_the_lake_is_not():
    by_id = {p["id"]: p for p in json.loads((Path(__file__).parents[1] / "config/places.json").read_text())["places"]}
    bay, lake = by_id["mk-bay-marina"], by_id["lakelse-lake"]
    assert tb.nearby_station(bay) and not places.plain(bay) and places.plain(lake)
    assert tb.scored(bay, 7, "tmin") and not tb.scored(bay, 8, "tmax") and not tb.scored(bay, 1, "pcp")
    assert not tb.nearby_station(by_id["terrace"]) and not tb.nearby_station(by_id["yuma"])
    assert eccc_shadow.score(Path("/nowhere"), bay) is None


def test_recent_us_days_fill_in_only_after_the_official_record():
    official = [{"DATE": "2026-12-05", "STATION": "X", "TMAX": "19.4", "TMIN": "9.4", "PRCP": "0.0"},
                {"DATE": "2026-12-06", "STATION": "X", "TMAX": "18.3", "TMIN": "7.8", "PRCP": "0.0"}]
    answer = {"data": [["2026-12-06", "99", "99", "9.00"], ["2026-12-07", "66", "47", "0.40"],
                       ["2026-12-08", "68", "M", "T"], ["2026-12-09", "M", "M", "M"]]}
    d = noaa.parse_daily(noaa.add_recent(official, answer))
    assert [str(x) for x in d.index] == ["2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08"]
    assert d.tmax.tolist() == [19.4, 18.3, 18.9, 20.0] and d.pcp.tolist() == [0, 0, 10.2, 0]
    assert d.tmin.isna().tolist() == [False, False, False, True]


def test_the_official_record_stands_when_the_recent_days_fail(monkeypatch):
    official = [{"DATE": "2026-12-06", "STATION": "X", "TMAX": "18.3"}]

    def get(url, tries=4):
        if url.startswith(noaa.RECENT):
            raise TimeoutError("down")
        return official

    monkeypatch.setattr(noaa, "_get", get)
    assert noaa.fetch_daily("X", "2026-12-01", "2026-12-08") == official


def test_a_station_without_humidity_still_gives_its_hours():
    d = airscore.parse_town("DATE_PST,EMS_ID,TEMP_MEAN,WSPD_SCLR\n2026-12-20 01:00,E282711,1.5,2.0\n")
    assert d.temp.tolist() == [1.5] and d.rh.isna().all()
