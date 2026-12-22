"""Tests for backend/wxc/swob_minutes.py: minute SWOB precipitation archive."""
import datetime as dt
import gzip
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import obs  # noqa: E402
from wxc import swob_minutes as sm  # noqa: E402

PLACE = {
    "id": "kitimat",
    "name": "Kitimat",
    "lat": 54.0536,
    "lon": -128.6336,
    "elevation_m": 98,
    "obs_station": {
        "network": "ECCC",
        "climate_id": "1064324",
        "name": "Kitimat Forest Ave",
    },
}
NOW = int(dt.datetime(2026, 12, 22, 13, 15, 0, tzinfo=dt.timezone.utc).timestamp())


def make_feature(
    ts: str,
    *,
    clim_id: str = "1064324",
    provider: str = "MSC",
    minutely: bool = True,
    pcpn10: float | None = 0.0,
    pcpn10_flag: int | None = 1,
    rnfl1: float | None = 0.0,
    rnfl1_qa: int | None = 100,
    wb: float | None = 1.2,
    wb_flag: int | None = 1,
    air: float | None = 1.5,
    air_qa: int | None = 100,
    rh: float | None = 95,
    rh_qa: int | None = 100,
    dwpt: float | None = 0.8,
    dwpt_qa: int | None = None,
    extra: dict | None = None,
) -> dict:
    props = {
        "date_tm-value": ts,
        "clim_id-value": clim_id,
        "data_pvdr-value": provider,
        "_is-minutely_obs-value": minutely,
        "pcpn_amt_pst10mts": pcpn10,
        "pcpn_amt_pst10mts-data_flag-value": pcpn10_flag,
        "rnfl_amt_pst1mt": rnfl1,
        "rnfl_amt_pst1mt-qa": rnfl1_qa,
        "wetblb_temp": wb,
        "wetblb_temp-data_flag-value": wb_flag,
        "air_temp": air,
        "air_temp-qa": air_qa,
        "rel_hum": rh,
        "rel_hum-qa": rh_qa,
        "dwpt_temp": dwpt,
        "dwpt_temp-qa": dwpt_qa,
    }
    if extra:
        props.update(extra)
    return {"type": "Feature", "geometry": None, "properties": props}


class MinuteAPI:
    def __init__(self, features, *, fail=None, payload=None):
        self.features = features
        self.fail = fail
        self.payload = payload
        self.urls = []

    def __call__(self, url, log=print):
        self.urls.append(url)
        if self.fail is not None:
            log("limit", "try 1/2: HTTP 429")
            raise self.fail
        if self.payload is not None:
            return self.payload
        qs = parse_qs(urlsplit(url).query)
        since = qs["datetime"][0].split("/")[0]
        off = int(qs.get("offset", ["0"])[0])
        lim = int(qs["limit"][0])
        rows = [
            f for f in self.features
            if f["properties"]["date_tm-value"][:19] >= since[:19]
        ]
        return {"type": "FeatureCollection", "features": rows[off:off + lim]}


def test_parse_and_compact_keeps_only_requested_non_null_fields():
    feat = make_feature(
        "2026-12-22T13:00:00.000Z",
        dwpt_qa=None,
        extra={"stn_nam-value": "KITIMAT FOREST AVE", "mslp": 1012.3},
    )
    rec = sm.compact(feat["properties"])
    assert rec == {
        "t": "2026-12-22T13:00:00Z",
        "pcpn_amt_pst10mts": 0.0,
        "pcpn_amt_pst10mts-data_flag-value": 1,
        "rnfl_amt_pst1mt": 0.0,
        "rnfl_amt_pst1mt-qa": 100,
        "wetblb_temp": 1.2,
        "wetblb_temp-data_flag-value": 1,
        "air_temp": 1.5,
        "air_temp-qa": 100,
        "rel_hum": 95,
        "rel_hum-qa": 100,
        "dwpt_temp": 0.8,
    }
    assert "dwpt_temp-qa" not in rec
    assert "stn_nam-value" not in rec
    assert "mslp" not in rec
    assert "clim_id-value" not in rec

    # Round-trip to SWOB properties works directly with obs.precip_now.
    props = sm.to_swob_props(rec)
    assert props["date_tm-value"] == "2026-12-22T13:00:00Z"
    assert props["pcpn_amt_pst10mts"] == 0.0
    pn = obs.precip_now([props], None, int(dt.datetime(2026, 12, 22, 13, 5, tzinfo=dt.timezone.utc).timestamp()))
    assert pn is not None
    assert pn["gauge_10min_mm"] == 0.0
    assert pn["wet_bulb"] == 1.2
    assert pn["air_temp"] == 1.5


def test_query_url_parameters_and_properties():
    since = dt.datetime(2026, 12, 22, 12, 0, 0, tzinfo=dt.timezone.utc)
    url = sm.query_url("1064324", since, offset=50, limit=100)
    qs = parse_qs(urlsplit(url).query)
    assert qs["clim_id-value"] == ["1064324"]
    assert qs["_is-minutely_obs-value"] == ["true"]
    assert qs["datetime"] == ["2026-12-22T12:00:00Z/.."]
    assert qs["offset"] == ["50"]
    assert qs["limit"] == ["100"]
    assert qs["sortby"] == ["date_tm-value"]
    props = set(qs["properties"][0].split(","))
    expected_weather = set(obs.PRECIP_FIELDS) | {
        "date_tm-value",
        "air_temp", "air_temp-qa",
        "rel_hum", "rel_hum-qa",
        "dwpt_temp", "dwpt_temp-qa",
    }
    assert expected_weather <= props
    assert props <= expected_weather | {"clim_id-value", "data_pvdr-value", "_is-minutely_obs-value"}


def test_save_sorted_by_utc_day_and_idempotent_rerun(tmp_path):
    feats = [
        make_feature("2026-12-22T13:02:00.000Z", air=2.2),
        make_feature("2026-12-22T13:00:00.000Z", air=2.0),
        make_feature("2026-12-22T13:01:00.000Z", air=2.1),
    ]
    r1 = sm.archive(PLACE, tmp_path, now=NOW, get=MinuteAPI(feats), echo=lambda *a: None)
    assert r1 is not None and r1["added"] == 3 and r1["changed"] == 0

    day_path = tmp_path / "kitimat" / "swob" / "minutes-2026-12-22.jsonl"
    assert day_path.exists()
    raw_before = day_path.read_bytes()
    lines = [json.loads(line) for line in day_path.read_text().splitlines()]
    assert [line["t"] for line in lines] == [
        "2026-12-22T13:00:00Z",
        "2026-12-22T13:01:00Z",
        "2026-12-22T13:02:00Z",
    ]
    # Compact JSON: no spaces after separators.
    assert ": " not in day_path.read_text() and ", " not in day_path.read_text()

    # Rerun after >= 10 minutes with the exact same records: idempotent.
    r2 = sm.archive(PLACE, tmp_path, now=NOW + 15 * 60, get=MinuteAPI(feats), echo=lambda *a: None)
    assert r2 is not None and r2["added"] == 0 and r2["changed"] == 0
    assert day_path.read_bytes() == raw_before


def test_replace_on_resend_updates_line_in_place(tmp_path):
    feats = [
        make_feature("2026-12-22T12:59:00.000Z", pcpn10=0.0),
        make_feature("2026-12-22T13:00:00.000Z", pcpn10=0.0),
    ]
    sm.archive(PLACE, tmp_path, now=NOW, get=MinuteAPI(feats), echo=lambda *a: None)

    resent = [
        make_feature("2026-12-22T12:59:00.000Z", pcpn10=0.0),
        make_feature("2026-12-22T13:00:00.000Z", pcpn10=0.3),
    ]
    r = sm.archive(PLACE, tmp_path, now=NOW + 15 * 60, get=MinuteAPI(resent), echo=lambda *a: None)
    assert r is not None and r["added"] == 0 and r["changed"] == 1

    recs = sm.read_day(tmp_path, "kitimat", dt.date(2026, 12, 22))
    assert len(recs) == 2
    assert recs["2026-12-22T13:00:00Z"]["pcpn_amt_pst10mts"] == 0.3


def test_skip_when_last_saved_minute_under_10_minutes_old(tmp_path):
    feats = [make_feature("2026-12-22T13:08:00.000Z")]
    sm.archive(PLACE, tmp_path, now=NOW, get=MinuteAPI(feats), echo=lambda *a: None)

    api = MinuteAPI(feats)
    # Last saved minute is 13:08:00Z; NOW is 13:15:00Z (7 minutes old < 10 min).
    r = sm.archive(PLACE, tmp_path, now=NOW, get=api, echo=lambda *a: None)
    assert r is not None and r["skipped"] is True and api.urls == []

    # At 13:18:00Z (10 minutes old), it fetches again.
    api2 = MinuteAPI(feats)
    r2 = sm.archive(PLACE, tmp_path, now=NOW + 3 * 60, get=api2, echo=lambda *a: None)
    assert r2 is not None and not r2.get("skipped") and len(api2.urls) == 1
    since = parse_qs(urlsplit(api2.urls[0]).query)["datetime"][0].split("/")[0]
    assert since == "2026-12-22T12:03:00Z"  # 75 minutes before 13:18:00Z


def test_paging_and_filtering_non_msc_or_hourly(tmp_path, monkeypatch):
    monkeypatch.setattr(sm, "PAGE", 2)
    feats = [
        make_feature("2026-12-22T12:50:00.000Z"),
        make_feature("2026-12-22T12:51:00.000Z", provider="NAV CANADA"),
        make_feature("2026-12-22T12:52:00.000Z", clim_id="9999999"),
        make_feature("2026-12-22T12:53:00.000Z", minutely=False),
        make_feature("2026-12-22T12:54:00.000Z"),
    ]
    api = MinuteAPI(feats)
    r = sm.archive(PLACE, tmp_path, now=NOW, get=api, echo=lambda *a: None)
    assert r is not None and r["received"] == 5 and r["kept"] == 2
    assert len(api.urls) == 3
    assert "offset=0" in api.urls[0] and "offset=2" in api.urls[1] and "offset=4" in api.urls[2]
    recs = sm.read_day(tmp_path, "kitimat", dt.date(2026, 12, 22))
    assert list(recs) == ["2026-12-22T12:50:00Z", "2026-12-22T12:54:00Z"]


def test_error_does_not_raise_and_logs_one_line(tmp_path):
    # Seed existing data first to prove it stays untouched.
    sm.archive(PLACE, tmp_path, now=NOW - 3600, get=MinuteAPI([make_feature("2026-12-22T12:00:00.000Z")]),
               echo=lambda *a: None)
    path = tmp_path / "kitimat" / "swob" / "minutes-2026-12-22.jsonl"
    before = path.read_bytes()

    lines = []
    r = sm.archive(
        PLACE, tmp_path, now=NOW,
        get=MinuteAPI([], fail=RuntimeError("HTTP 429")),
        echo=lines.append,
    )
    assert r is None
    assert path.read_bytes() == before
    assert len(lines) == 1

    # Malformed payload also never raises and logs one line.
    lines2 = []
    r2 = sm.archive(
        PLACE, tmp_path, now=NOW,
        get=MinuteAPI([], payload={"features": "not-a-list"}),
        echo=lines2.append,
    )
    assert r2 is None
    assert len(lines2) == 1
    assert sm.archive({"id": "terrace"}, tmp_path, now=NOW, get=MinuteAPI([]), echo=lambda *a: None) is None


def test_whole_past_days_are_gzipped_and_readable(tmp_path):
    # First save records on 2026-12-21 while today is 2026-12-21.
    day1_now = int(dt.datetime(2026, 12, 21, 23, 50, tzinfo=dt.timezone.utc).timestamp())
    sm.archive(
        PLACE, tmp_path, now=day1_now,
        get=MinuteAPI([make_feature("2026-12-21T23:45:00.000Z", pcpn10=0.0)]),
        echo=lambda *a: None,
    )
    plain = tmp_path / "kitimat" / "swob" / "minutes-2026-12-21.jsonl"
    gz = tmp_path / "kitimat" / "swob" / "minutes-2026-12-21.jsonl.gz"
    assert plain.exists() and not gz.exists()

    # Next UTC day (2026-12-22 00:10Z): late minute on 2026-12-21 + new minute on 2026-12-22.
    day2_now = int(dt.datetime(2026, 12, 22, 0, 10, tzinfo=dt.timezone.utc).timestamp())
    r = sm.archive(
        PLACE, tmp_path, now=day2_now,
        get=MinuteAPI([
            make_feature("2026-12-21T23:59:00.000Z", pcpn10=0.2),
            make_feature("2026-12-22T00:00:00.000Z", pcpn10=0.2),
        ]),
        echo=lambda *a: None,
    )
    assert r is not None and r["added"] == 2
    assert not plain.exists() and gz.exists()
    assert (tmp_path / "kitimat" / "swob" / "minutes-2026-12-22.jsonl").exists()

    # Past day gz file is readable and contains both records sorted.
    past_recs = sm.read_day(tmp_path, "kitimat", dt.date(2026, 12, 21))
    assert list(past_recs) == ["2026-12-21T23:45:00Z", "2026-12-21T23:59:00Z"]
    assert past_recs["2026-12-21T23:59:00Z"]["pcpn_amt_pst10mts"] == 0.2

    # Gzipped past day also supports resend replacement and idempotent rerun.
    gz_before = gz.read_bytes()
    r_same = sm.archive(
        PLACE, tmp_path, now=day2_now + 20 * 60,
        get=MinuteAPI([make_feature("2026-12-21T23:59:00.000Z", pcpn10=0.2)]),
        echo=lambda *a: None,
    )
    assert r_same["added"] == 0 and r_same["changed"] == 0 and gz.read_bytes() == gz_before

    r_upd = sm.archive(
        PLACE, tmp_path, now=day2_now + 20 * 60,
        get=MinuteAPI([make_feature("2026-12-21T23:59:00.000Z", pcpn10=0.5)]),
        echo=lambda *a: None,
    )
    assert r_upd["changed"] == 1
    assert sm.read_day(tmp_path, "kitimat", dt.date(2026, 12, 21))["2026-12-21T23:59:00Z"]["pcpn_amt_pst10mts"] == 0.5
    # Verify actual gzip bytes decode cleanly.
    with gzip.open(gz, "rt", encoding="utf-8") as fh:
        assert len(fh.read().splitlines()) == 2


def test_deadline_budget_skips_without_raising(tmp_path):
    api = MinuteAPI([make_feature("2026-12-22T13:00:00.000Z")])
    lines = []
    r = sm.archive(PLACE, tmp_path, now=NOW, get=api, echo=lines.append, deadline=0.0)
    assert r is not None and r["skipped"] is True and r["reason"] == "budget"
    assert api.urls == [] and len(lines) == 1


def test_obs_script_hooks_swob_minutes_and_never_fails_on_error(tmp_path, monkeypatch):
    from scripts import obs as obs_script

    called = []
    monkeypatch.setattr(obs_script, "STORE", tmp_path)
    monkeypatch.setattr(obs_script.catalogue_places, "selected", lambda req=None: [PLACE])
    monkeypatch.setattr(obs_script, "fetch_now", lambda place, store: {
        "station": {"distance_km": 2.0},
        "observed_at": "2026-12-22T13:10:00Z",
        "values_from": {"temp": "minute", "wind": "hourly"},
        "temp": 1.0, "wind_kmh": 5.0,
        "high_so_far": 2.0, "low_so_far": 0.0,
        "precip_so_far_mm": 0.0, "so_far_hours": 7,
    })
    monkeypatch.setattr(obs_script, "archive", lambda place, store: {
        "asked_from": "2026-12-22T10:00:00Z", "received": 3, "added": 1, "changed": 0,
    })
    monkeypatch.setattr(obs_script, "alerts_shadow", lambda places: None)

    def fail_minutes(place, store, deadline=None):
        called.append((place["id"], deadline is not None))
        return None

    monkeypatch.setattr(obs_script.swob_minutes, "archive", fail_minutes)
    monkeypatch.setattr(sys, "argv", ["obs.py"])
    assert obs_script.main() == 0
    assert called == [("kitimat", True)]
