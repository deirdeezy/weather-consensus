"""ECCC city page: structured values, forecast log, alerts block and the shadow score.

Owner decision 30 Nov 2026. Fixtures in tests/fixtures/eccc_citypage/ are real
MSC Datamart files saved on 29 Nov 2026 (see tests/test_citypage.py).
"""
from __future__ import annotations

import datetime as dt
import email.message
import io
import json
import sys
import urllib.error
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage as cp  # noqa: E402
from wxc import eccc_shadow as sh  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "eccc_citypage"
KITIMAT = {"id": "kitimat", "name": "Kitimat", "lat": 54.0536, "lon": -128.6336,
           "truth": {"climate_id": "1064324", "station": "Kitimat Forest Ave"},
           "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
MK_BAY = {"id": "mk-bay-marina", "name": "MK Bay Marina", "lat": 53.9806, "lon": -128.652,
          "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
TERRACE = {"id": "terrace", "name": "Terrace", "lat": 54.52167, "lon": -128.6075,
           "eccc_city_forecast": {"site": "s0000757", "province": "BC", "name": "Terrace"}}


def utc(*a) -> int:
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp())


def kitimat_rec() -> dict:
    return cp.parse((FIX / "kitimat-no-fog-2026-11-29T15Z_en.xml").read_bytes())


# --- structured values from the XML -------------------------------------------

def test_structured_values_come_from_the_xml_elements():
    rec = kitimat_rec()
    today, tonight, monday = rec["periods"][:3]
    assert today["temperatures"] == [{"class": "high", "value": 4}]
    assert today["winds"] == [{"index": "1", "rank": "major", "speed": 20, "gust": 40, "direction": "N", "bearing": 36}]
    assert today["pop"] is None and today["humidity"] == 55 and today["icon"] == "02"
    assert today["precip"] == {"type": None, "start": None, "end": None, "accumulation": []}
    assert tonight["temperatures"] == [{"class": "low", "value": -1}]
    assert tonight["wind_chill"] == [{"class": "overnight", "value": -7}]
    # "Amount 2 to 4 cm." is sent as a structured 3 cm; the text stays as sent
    assert monday["precip"] == {"type": "snow", "start": "41", "end": "49",
                                "accumulation": [{"name": "snow", "amount": 3, "units": "cm"}]}
    assert "Amount 2 to 4 cm." in monday["text"]
    assert rec["regional_normals"] == [{"class": "high", "value": 2}, {"class": "low", "value": -3}]


def test_structured_values_leave_the_fog_block_unchanged():
    rec = kitimat_rec()
    lean = {**rec, "periods": [{k: p[k] for k in ("name", "label", "text")} for p in rec["periods"]]}
    now = utc(2026, 11, 29, 15, 30)
    assert cp.fog_block({**rec, "fetched_at": "x"}, now) == cp.fog_block({**lean, "fetched_at": "x"}, now)


# --- requests: backoff, Retry-After, one listing a run ----------------------------

def _http_error(code, retry_after=None):
    h = email.message.Message()
    if retry_after is not None:
        h["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError("u", code, "x", h, io.BytesIO(b""))


class _Answer:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.body


def _opener(answers):
    def open_(req, timeout):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return _Answer(a)
    return open_


def test_429_waits_for_retry_after_then_backs_off():
    slept, logged = [], []
    body = cp.get_bytes("https://example.invalid/x", log=lambda k, d: logged.append(k), sleep=slept.append,
                        opener=_opener([_http_error(429, 20), _http_error(503), b"ok"]))
    assert body == b"ok"
    assert slept == [20, 30]          # Retry-After 20 s, then the second backoff step
    assert logged == ["limit", "limit"]


def test_retry_after_is_capped_and_never_shortens_the_backoff():
    slept = []
    with pytest.raises(RuntimeError):
        cp.get_bytes("https://example.invalid/x", log=lambda *a: None, sleep=slept.append,
                     opener=_opener([_http_error(429, 600), _http_error(429, 1), _http_error(429)]))
    assert slept == [cp.RETRY_AFTER_MAX_S, 30]


def test_404_is_an_empty_answer_without_retries():
    slept = []
    assert cp.get_bytes("https://example.invalid/x", sleep=slept.append, opener=_opener([_http_error(404)])) is None
    assert slept == []


LISTING = ('<a href="20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml">x</a>'
           '<a href="20261129T150040.100Z_MSC_CitypageWeather_s0000757_en.xml">x</a>')


def _files():
    body = (FIX / "kitimat-no-fog-2026-11-29T15Z_en.xml").read_bytes()
    terrace = body.replace(b'code="s0000756"', b'code="s0000757"')
    folder = f"{cp.BASE}/BC/15/"
    return folder, {folder: LISTING.encode(),
                    folder + "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml": body,
                    folder + "20261129T150040.100Z_MSC_CitypageWeather_s0000757_en.xml": terrace}


def test_one_listing_and_one_file_per_site_for_all_places(tmp_path):
    folder, files = _files()
    calls = []

    def get(url):
        calls.append(url)
        return files.get(url)
    cache = cp.RunCache()
    now = utc(2026, 11, 29, 15, 20)
    for place in (KITIMAT, MK_BAY, TERRACE):
        assert cp.fetch(place, tmp_path, now=now, get=get, echo=lambda *a: None, cache=cache)["new"] is True
    assert calls == [folder, folder + "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml",
                     folder + "20261129T150040.100Z_MSC_CitypageWeather_s0000757_en.xml"]
    assert cache.requests == 3
    # one log per site, not per place
    assert sorted(p.name for p in (tmp_path / cp.LOG_DIR).iterdir()) == ["s0000756", "s0000757"]
    assert len(cp.read_log(tmp_path, "s0000756")) == 1


def test_an_unchanged_file_still_counts_as_a_check(tmp_path):
    folder, files = _files()
    get = files.get
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 20), get=get, echo=lambda *a: None)
    r = cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 55), get=get, echo=lambda *a: None)
    assert r["new"] is False and r["logged"] is False
    checked = json.loads((tmp_path / "kitimat" / cp.CHECKED).read_text())
    saved = json.loads((tmp_path / "kitimat" / cp.SAVED).read_text())
    assert checked == {"checked_at": "2026-11-29T15:55:00Z", "site": "s0000756",
                       "file": "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml",
                       "file_sent_at": "2026-11-29T15:00:36Z", "binding": cp.binding(saved)}


def test_a_failed_check_leaves_the_last_check_time(tmp_path):
    folder, files = _files()
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 20), get=files.get, echo=lambda *a: None)

    def down(url):
        raise RuntimeError("no answer after 3 tries: HTTP 429")
    assert cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 16, 20), get=down, echo=lambda *a: None) is None
    assert json.loads((tmp_path / "kitimat" / cp.CHECKED).read_text())["checked_at"] == "2026-11-29T15:20:00Z"


# --- the forecast log ----------------------------------------------------------

def test_log_is_append_only_and_deduplicated_by_issue_and_content(tmp_path):
    rec = kitimat_rec()
    n = cp.log_forecast(tmp_path, rec, "f1.xml", "2026-11-29T15:20:00Z")
    assert n > 0
    assert cp.log_forecast(tmp_path, rec, "f2.xml", "2026-11-29T16:20:00Z") == 0   # hourly re-send
    amended = json.loads(json.dumps(rec))
    amended["periods"][0]["text"] += " Amended."
    assert cp.log_forecast(tmp_path, amended, "f3.xml", "2026-11-29T16:40:00Z") > 0
    lines = cp.read_log(tmp_path, "s0000756")
    assert [x["amendment"] for x in lines] == [0, 1]
    assert [x["file"] for x in lines] == ["f1.xml", "f3.xml"]
    assert (tmp_path / cp.LOG_DIR / "s0000756" / "2026-11.jsonl").exists()
    first = lines[0]
    assert first["issued_at"] == "2026-11-29T12:00:00Z" and first["utc_offset_h"] == -7
    assert first["periods"][2]["precip"]["accumulation"][0]["amount"] == 3
    assert "warnings" not in first


def test_log_line_size_is_small():
    rec = kitimat_rec()
    line = json.dumps({"periods": rec["periods"]}, separators=(",", ":"))
    assert len(line) < 9000   # about 13 periods; a few issues a day


# --- the alerts block ------------------------------------------------------------

def _saved_with(warnings):
    return {"format": cp.SAVED_FORMAT, "file": "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml",
            **kitimat_rec(), "fetched_at": "2026-11-29T15:20:00Z", "warnings": warnings}


def _receipt(saved, checked_at):
    """A check receipt bound to `saved`, written at `checked_at`."""
    t = int(dt.datetime.fromisoformat(checked_at.replace("Z", "+00:00")).timestamp())
    return cp.receipt(saved, t)


ADVISORY = {"type": "advisory", "priority": "medium", "colour": "yellow", "description": "YELLOW ADVISORY - FOG",
            "issued_at": "2026-11-29T14:24:33Z", "expires_at": "2026-11-29T19:01:33Z",
            "url": "https://weather.gc.ca/warnings/report_e.html?onrm93"}


def test_every_event_is_published_exactly_as_sent():
    snow = {**ADVISORY, "type": "warning", "colour": "orange", "description": "ORANGE WARNING - SNOWFALL",
            "expires_at": None}
    ended = {**ADVISORY, "type": "ended", "description": "ENDED - YELLOW ADVISORY - FOG"}
    saved = _saved_with([ADVISORY, snow, ended])
    b = cp.alerts_block(KITIMAT, saved, _receipt(saved, "2026-11-29T15:20:00Z"), utc(2026, 11, 29, 15, 30))
    assert b["events"] == [ADVISORY, snow]          # byte for byte, in ECCC's order
    assert b["ended"] == [ended]
    assert b["stale"] is False and b["credit"] == "Data Source: Environment and Climate Change Canada"
    assert b["page_url"] == "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634"


def test_expired_events_are_not_in_effect():
    b = cp.alerts_block(KITIMAT, _saved_with([ADVISORY]), {"checked_at": "2026-11-29T19:00:00Z"},
                        utc(2026, 11, 29, 19, 2))
    assert b["events"] == [] and b["ended"] == []


@pytest.mark.parametrize("minutes, stale", [(0, False), (89, False), (90, False), (91, True), (600, True)])
def test_stale_after_ninety_minutes_without_a_check(minutes, stale):
    now = utc(2026, 11, 29, 15, 20) + minutes * 60
    saved = _saved_with([])
    b = cp.alerts_block(KITIMAT, saved, _receipt(saved, "2026-11-29T15:20:00Z"), now)
    assert b["stale"] is stale and b["stale_after_minutes"] == 90


def test_block_is_published_even_before_any_check(tmp_path):
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 20))
    assert b["checked_at"] is None and b["stale"] is True and b["events"] == []
    assert cp.load_alerts(tmp_path, {"id": "x", "lat": 0, "lon": 0}, 0) is None


def test_saved_file_for_another_site_publishes_no_events(tmp_path):
    (tmp_path / "terrace").mkdir()
    (tmp_path / "terrace" / cp.SAVED).write_text(json.dumps(_saved_with([ADVISORY])))  # s0000756
    b = cp.load_alerts(tmp_path, TERRACE, utc(2026, 11, 29, 15, 30))
    assert b["events"] == [] and b["site"] == "s0000757"


# --- ECCC periods onto our climate day --------------------------------------------

def period(name, label, *, high=None, low=None, pop=None, icon="10", acc=None, wind=None):
    temps = ([{"class": "high", "value": high}] if high is not None else []) + \
            ([{"class": "low", "value": low}] if low is not None else [])
    return {"name": name, "label": label, "text": "", "temperatures": temps, "pop": pop, "icon": icon,
            "precip": {"type": None, "start": None, "end": None, "accumulation": acc or []},
            "winds": [{"speed": wind}] if wind is not None else []}


def issue(offset=-7, issued="2026-11-30T12:00:00Z", fetched="2026-11-30T12:55:00Z"):
    return {"site": "s0000756", "issued_at": issued, "fetched_at": fetched, "utc_offset_h": offset, "amendment": 0,
            "periods": [
                period("Today", "Monday", high=1, icon="17", acc=[{"name": "snow", "amount": 2, "units": "cm"}], wind=20),
                period("Tonight", "Monday night", low=-4, icon="17", acc=[{"name": "snow", "amount": 1, "units": "cm"}], wind=20),
                period("Tuesday", "Tuesday", high=-1, icon="02", wind=20),
                period("Tuesday night", "Tuesday night", low=-1, icon="17"),         # snow, no amount stated
                period("Wednesday", "Wednesday", high=2, pop=60, icon="08",
                       acc=[{"name": "rain", "amount": 6, "units": "mm"}]),
                period("Wednesday night", "Wednesday night", low=-2, icon="10"),
                period("Thursday", "Thursday", high=-1, icon="10"),
            ]}


def test_climate_day_runs_06_to_06_utc():
    assert sh.climate_day_bounds(dt.date(2026, 12, 1)) == (
        dt.datetime(2026, 12, 1, 6, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 2, 6, tzinfo=dt.timezone.utc))


def test_periods_get_local_windows_in_utc():
    spans = sh.period_spans(issue())
    p, night, a, b = spans[1]
    assert p["name"] == "Tonight" and night is True
    assert a == dt.datetime(2026, 12, 1, 1, tzinfo=dt.timezone.utc)    # 18:00 local (UTC-7)
    assert b == dt.datetime(2026, 12, 1, 13, tzinfo=dt.timezone.utc)   # 06:00 local next morning


def test_high_from_the_day_low_from_the_night_ending_that_morning():
    v = sh.day_values(issue())
    tue = v[dt.date(2026, 12, 1)]
    assert tue["high"] == -1          # Tuesday day period
    assert tue["low"] == -4           # Monday night ends Tuesday 06:00 local, inside Tuesday's climate day
    wed = v[dt.date(2026, 12, 2)]
    assert wed["high"] == 2 and wed["low"] == -1


def test_precip_shares_by_hours_inside_the_day_and_snow_to_water():
    v = sh.day_values(issue())
    # Monday climate day starts 23:00 Sunday local; Sunday night is not in the forecast: not covered
    assert v[dt.date(2026, 11, 30)]["precip_mm"] is None
    # Tuesday: 7/12 of Monday night (1 cm), Tuesday day (none expected), 5/12 of Tuesday night (snow, no amount)
    assert v[dt.date(2026, 12, 1)]["precip_mm"] is None
    # an amount for Tuesday night makes Tuesday known: 7/12 * 1/0.7 + 0 + 5/12 * 0.7/0.7
    line = issue()
    line["periods"][3]["precip"]["accumulation"] = [{"name": "snow", "amount": 0.7, "units": "cm"}]
    tue = sh.day_values(line)[dt.date(2026, 12, 1)]
    assert tue["precip_mm"] == pytest.approx(round(7 / 12 * 1 / 0.7 + 5 / 12 * 1.0, 2))
    # Wednesday: 7/12 of Tuesday night (1 mm water), 6 mm rain, 5/12 of Wednesday night (dry)
    wed = sh.day_values(line)[dt.date(2026, 12, 2)]
    assert wed["precip_mm"] == pytest.approx(round(7 / 12 * 1.0 + 6, 2))


def test_chance_from_the_two_periods_mostly_inside_the_day():
    v = sh.day_values(issue())
    tue = v[dt.date(2026, 12, 1)]
    assert tue["chance"] == 100 and tue["chance_stated"] is False   # Monday night: snow icon, no percent
    wed = v[dt.date(2026, 12, 2)]
    assert wed["chance"] == 100                                       # Tuesday night 7 h; Wednesday 60%
    thu = v[dt.date(2026, 12, 3)]
    assert thu["chance"] == 0                                         # Wednesday night and Thursday: cloudy
    assert thu["precip_mm"] is None                                   # Thursday night not in the forecast


def test_wind_is_the_largest_stated_speed_or_none():
    v = sh.day_values(issue())
    assert v[dt.date(2026, 12, 1)]["wind_kmh"] == 20
    assert v[dt.date(2026, 12, 2)]["wind_kmh"] is None


def test_mapping_holds_at_utc_minus_8():
    v = sh.day_values(issue(offset=-8))
    tue = v[dt.date(2026, 12, 1)]
    assert tue["high"] == -1 and tue["low"] == -4


# --- pairing with the ledger and scoring ----------------------------------------------

def test_pairing_uses_the_issue_we_had_read_by_publish_time():
    early = issue(issued="2026-11-30T12:00:00Z", fetched="2026-11-30T12:55:00Z")
    late = issue(issued="2026-11-30T18:00:00Z", fetched="2026-11-30T17:56:00Z")
    log = [early, late]
    assert sh.issue_for(log, dt.datetime(2026, 11, 30, 13, 11, tzinfo=dt.timezone.utc)) is early
    assert sh.issue_for(log, dt.datetime(2026, 11, 30, 18, 11, tzinfo=dt.timezone.utc)) is late
    assert sh.issue_for(log, dt.datetime(2026, 11, 30, 12, 30, tzinfo=dt.timezone.utc)) is None
    assert sh.issue_for(log, dt.datetime(2026, 12, 1, 13, 11, tzinfo=dt.timezone.utc)) is None  # 19 h old


def _store(tmp_path, days):
    """A ledger, an ECCC log and station data for `days` morning issues."""
    pid = KITIMAT["id"]
    (tmp_path / pid / "history").mkdir(parents=True)
    ledger, feats = [], []
    for k in range(days):
        d = dt.date(2026, 11, 30) + dt.timedelta(days=k)
        when = f"{d.isoformat()}T13:11:00Z"
        line = issue(issued=f"{d.isoformat()}T12:00:00Z", fetched=f"{d.isoformat()}T12:55:00Z")
        line["periods"][0]["label"] = d.strftime("%A")
        line["periods"][1]["label"] = d.strftime("%A") + " night"
        nxt = d + dt.timedelta(days=1)
        line["periods"][2]["label"] = nxt.strftime("%A")
        line["periods"] = line["periods"][:3]
        cp.log_forecast(tmp_path, line, f"f{k}.xml", line["fetched_at"])
        ledger.append({"slot": "morning", "slot_start": f"{d.isoformat()}T13:00:00Z", "issue_date": d.isoformat(),
                       "issued_at": when, "days": [[1, 0.0, -5.0, 0.0, 30, 80]],
                       "weather": {"wind_max_kmh": [12.0]}})
        feats.append({"properties": {"LOCAL_DATE": f"{nxt.isoformat()} 00:00:00", "MAX_TEMPERATURE": -2.0,
                                     "MIN_TEMPERATURE": -4.0, "TOTAL_PRECIPITATION": 0.0}})
    (tmp_path / pid / "issue_ledger.jsonl").write_text("".join(json.dumps(x) + "\n" for x in ledger))
    (tmp_path / pid / "history" / "eccc_daily_1064324.json").write_text(json.dumps({"features": feats}))
    return tmp_path


def test_score_pairs_same_issue_times_and_waits_for_enough_days(tmp_path):
    store = _store(tmp_path, 3)
    r = sh.score(store, KITIMAT, now=utc(2026, 12, 3, 10))
    d1 = r["slots"]["morning"]["1"]
    assert d1["days"] == 3 and d1["high"] == {"days": 3, "ours_mae": None, "eccc_mae": None}
    assert r["weight"] == 0 and r["published"] is False and r["verdict"] is None
    assert r["verdict_earliest"] == "2027-01-29"
    rows = pd.read_csv(store / "kitimat" / sh.CSV)
    assert list(rows["eccc_high"]) == [-1, -1, -1] and list(rows["eccc_low"]) == [-4, -4, -4]


def test_score_gives_numbers_from_twenty_paired_days(tmp_path):
    store = _store(tmp_path, 20)
    d1 = sh.score(store, KITIMAT, now=utc(2026, 12, 21, 10))["slots"]["morning"]["1"]
    assert d1["high"] == {"days": 20, "ours_mae": 2.0, "eccc_mae": 1.0}      # ours 0 vs ECCC -1, station -2
    assert d1["low"] == {"days": 20, "ours_mae": 1.0, "eccc_mae": 0.0}
    assert d1["chance"]["ours_brier"] == pytest.approx(0.09) and d1["chance"]["eccc_brier"] == 1.0
    assert d1["wind"]["days"] == 0 and d1["wind"]["wind_not_stated"] == 0


def test_no_log_means_no_score(tmp_path):
    assert sh.score(tmp_path, KITIMAT) is None
    assert sh.score(tmp_path, MK_BAY) is None       # no truth station


# --- issues from before the ledger (backfill, owner decision 30 Nov 2026) ---------------

def _with_earlier_issues(tmp_path, earlier_days, ledger_days):
    """`ledger_days` paired mornings from 30 Nov, plus ECCC issues (no ledger) on the days before."""
    store = _store(tmp_path, ledger_days)
    for k in range(1, earlier_days + 1):
        d = dt.date(2026, 11, 30) - dt.timedelta(days=k)
        line = issue(issued=f"{d.isoformat()}T12:00:00Z", fetched=f"{d.isoformat()}T11:50:00Z")
        nxt = d + dt.timedelta(days=1)
        line["periods"][0]["label"], line["periods"][1]["label"] = d.strftime("%A"), d.strftime("%A") + " night"
        line["periods"][2]["label"] = nxt.strftime("%A")
        line["periods"] = line["periods"][:3]
        cp.log_forecast(store, line, f"e{k}.xml", line["fetched_at"], recovered="test")
    p = store / "kitimat" / "history" / "eccc_daily_1064324.json"
    feats = json.loads(p.read_text())["features"]
    for k in range(earlier_days):
        nxt = dt.date(2026, 11, 30) - dt.timedelta(days=k)
        feats.append({"properties": {"LOCAL_DATE": f"{nxt.isoformat()} 00:00:00", "MAX_TEMPERATURE": -3.0,
                                     "MIN_TEMPERATURE": -4.0, "TOTAL_PRECIPITATION": 0.0}})
    p.write_text(json.dumps({"features": feats}))
    return store


def test_slot_times_before_the_ledger_match_the_ledger_rule():
    log = [issue(issued="2026-11-25T12:00:00Z", fetched="2026-11-25T11:50:00Z")]
    ledger = [{"slot_start": "2026-11-27T13:00:00Z"}]
    got = sh.slots_before_ledger(log, ledger, dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc))
    assert got == [
        {"slot": "morning", "slot_start": "2026-11-25T13:00:00Z", "issue_date": "2026-11-25"},
        {"slot": "evening", "slot_start": "2026-11-26T01:00:00Z", "issue_date": "2026-11-25"},
        {"slot": "morning", "slot_start": "2026-11-26T13:00:00Z", "issue_date": "2026-11-26"},
        {"slot": "evening", "slot_start": "2026-11-27T01:00:00Z", "issue_date": "2026-11-26"},
    ]


def test_earlier_issues_are_scored_alone_and_leave_the_paired_numbers_unchanged(tmp_path):
    paired_only = sh.score(_store(tmp_path / "a", 20), KITIMAT, now=utc(2026, 12, 21, 10))
    r = sh.score(_with_earlier_issues(tmp_path / "b", 20, 20), KITIMAT, now=utc(2026, 12, 21, 10))
    assert r["slots"] == paired_only["slots"]                      # the comparison with ours is untouched
    assert r["verdict_earliest"] == paired_only["verdict_earliest"] == "2027-01-29"
    assert r["issues_logged"] == 40
    before = r["before_ledger"]["slots"]["morning"]["1"]
    assert before["high"] == {"days": 20, "eccc_mae": 2.0}         # ECCC -1 vs station -3
    assert before["low"] == {"days": 20, "eccc_mae": 0.0}
    assert r["before_ledger"]["slots"]["evening"]["1"]["days"] > 0  # the evening slot reads the 12 UTC issue
    rows = pd.read_csv(tmp_path / "b" / "kitimat" / sh.CSV)
    alone = rows[~rows["ledger"]]
    assert alone["ours_high"].isna().all() and alone["ledger_issued_at"].isna().all()
