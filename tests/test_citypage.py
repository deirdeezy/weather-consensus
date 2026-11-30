"""citypage.py: fog and mist from Environment Canada's public city forecast.

Fixtures in tests/fixtures/eccc_citypage/ are real MSC Datamart files saved on
29 Nov 2026 (Kitimat with no fog, Burns Lake BC with fog patches in three
periods, Coaticook QC with evening fog patches, Sault Ste. Marie ON under a
fog advisory). Data Source: Environment and Climate Change Canada. Other
sentences below are written for the test, in ECCC's wording style.
"""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage as cp  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "eccc_citypage"
KITIMAT = {"id": "kitimat", "name": "Kitimat",
           "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}


def utc(*a):
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp())


def load(name):
    return cp.parse((FIX / name).read_bytes())


NOW = utc(2026, 11, 29, 16, 0)


def saved(periods, issued="2026-11-29T12:00:00Z", offset=-7.0, warnings=()):
    return {"site": "s0000756", "name": "Kitimat", "issued_at": issued, "utc_offset_h": offset,
            "periods": periods, "warnings": list(warnings), "fetched_at": "2026-11-29T15:10:00Z"}


def day_period(name, label, text):
    return {"name": name, "label": label, "text": text}


# --- the real files -------------------------------------------------------------

def test_kitimat_today_names_no_fog_or_mist():
    rec = load("kitimat-no-fog-2026-11-29T15Z_en.xml")
    assert rec["site"] == "s0000756" and rec["name"] == "Kitimat"
    assert rec["issued_at"] == "2026-11-29T12:00:00Z" and rec["utc_offset_h"] == -7.0
    assert len(rec["periods"]) == 13 and rec["periods"][0]["name"] == "Today"
    b = cp.fog_block(rec, NOW)
    assert b["mentions"] == [] and b["alerts"] == []
    assert b["source"] == "Environment and Climate Change Canada" and b["verified"] is False


def test_fog_patches_map_to_dates_and_parts_of_day():
    rec = load("burns-lake-fog-patches-2026-11-29T15Z_en.xml")
    b = cp.fog_block(rec, utc(2026, 11, 29, 15, 30))  # 08:30 local
    got = [(m["period_name"], m["date"], m["period"], m["kind"], m["text"],
            [(p["date"], p["part"]) for p in m["parts"]]) for m in b["mentions"]]
    assert got == [
        ("Today", "2026-11-29", "day", "fog patches", "Fog patches dissipating near noon.",
         [("2026-11-29", "morning")]),
        ("Tonight", "2026-11-29", "night", "fog patches", "Fog patches developing after midnight.",
         [("2026-11-30", "night")]),
        ("Monday", "2026-11-30", "day", "fog patches", "Fog patches dissipating in the morning.",
         [("2026-11-30", "morning")]),
    ]
    # local UTC-7: morning 06 to 12 is 13:00 to 19:00 UTC; night 00 to 06 is 07:00 to 13:00 UTC
    assert (b["mentions"][0]["from"], b["mentions"][0]["to"]) == ("2026-11-29T13:00:00Z", "2026-11-29T19:00:00Z")
    assert (b["mentions"][1]["from"], b["mentions"][1]["to"]) == ("2026-11-30T07:00:00Z", "2026-11-30T13:00:00Z")


def test_mentions_whose_time_has_passed_are_dropped():
    rec = load("burns-lake-fog-patches-2026-11-29T15Z_en.xml")
    b = cp.fog_block(rec, utc(2026, 11, 29, 20, 0))  # 13:00 local: this morning's fog is over
    assert [m["period_name"] for m in b["mentions"]] == ["Tonight", "Monday"]


def test_evening_fog_in_another_time_zone():
    rec = load("coaticook-fog-patches-evening-2026-11-29T15Z_en.xml")
    assert rec["utc_offset_h"] == -5.0
    b = cp.fog_block(rec, NOW)
    m = [x for x in b["mentions"] if x["period_name"] == "Tonight"][0]
    assert m["text"] == "Fog patches late this evening."
    assert [(p["date"], p["part"]) for p in m["parts"]] == [("2026-11-29", "evening")]
    assert (m["from"], m["to"]) == ("2026-11-29T23:00:00Z", "2026-11-30T05:00:00Z")


def test_fog_advisory_is_published_as_sent():
    rec = load("sault-ste-marie-fog-advisory-2026-11-29T15Z_en.xml")
    b = cp.fog_block(rec, NOW)
    assert b["alerts"] == [{
        "type": "advisory", "colour": "yellow", "description": "YELLOW ADVISORY - FOG",
        "issued_at": "2026-11-29T14:24:33Z", "expires_at": "2026-11-29T19:01:33Z",
        "url": "https://weather.gc.ca/warnings/report_e.html?onrm93#1247347221562307359202611290503"}]


def test_expired_or_ended_advisory_and_other_alerts_are_left_out():
    w = {"type": "advisory", "colour": "yellow", "description": "YELLOW ADVISORY - FOG",
         "issued_at": "2026-11-29T14:24:33Z", "expires_at": "2026-11-29T19:01:33Z", "url": "u"}
    assert cp.fog_block(saved([], warnings=[w]), utc(2026, 11, 29, 19, 2))["alerts"] == []
    assert cp.fog_block(saved([], warnings=[{**w, "type": "ended"}]), NOW)["alerts"] == []
    wind = {**w, "description": "YELLOW WARNING - WIND"}
    assert cp.fog_block(saved([], warnings=[wind]), NOW)["alerts"] == []


# --- wording -------------------------------------------------------------------

@pytest.mark.parametrize("text, kind, parts", [
    ("Fog.", "fog", ["morning", "afternoon"]),
    ("Mist.", "mist", ["morning", "afternoon"]),
    ("Rain or drizzle. Fog patches.", "fog patches", ["morning", "afternoon"]),
    ("Fog patches developing in the afternoon.", "fog patches", ["afternoon"]),
    ("Fog patches developing near noon.", "fog patches", ["afternoon"]),
    ("Fog patches dissipating late this morning.", "fog patches", ["morning"]),
    ("Freezing fog patches dissipating in the morning.", "freezing fog", ["morning"]),
    ("Ice fog.", "ice fog", ["morning", "afternoon"]),
    ("Foggy in the afternoon.", "fog", ["afternoon"]),
])
def test_day_period_wording(text, kind, parts):
    b = cp.fog_block(saved([day_period("Monday", "Monday", text)]), NOW)
    fog = [m for m in b["mentions"]]
    assert len(fog) == 1 and fog[0]["kind"] == kind
    assert fog[0]["text"] in text
    assert [p["part"] for p in fog[0]["parts"]] == parts
    assert {p["date"] for p in fog[0]["parts"]} == {"2026-11-30"}


@pytest.mark.parametrize("text, parts", [
    ("Fog patches.", [("2026-11-30", "evening"), ("2026-12-01", "night")]),
    ("Fog patches overnight.", [("2026-12-01", "night")]),
    ("Fog patches developing near midnight.", [("2026-12-01", "night")]),
    ("Mist this evening.", [("2026-11-30", "evening")]),
    ("Fog patches developing this evening.", [("2026-11-30", "evening"), ("2026-12-01", "night")]),
])
def test_night_period_wording(text, parts):
    b = cp.fog_block(saved([day_period("Monday night", "Monday night", text)]), NOW)
    assert [(p["date"], p["part"]) for p in b["mentions"][0]["parts"]] == parts


def test_words_that_only_contain_fog_or_mist_are_not_fog():
    p = day_period("Monday", "Monday", "Sunny. Wind northwest 20 km/h. Chance of a mistake is not weather.")
    assert cp.fog_block(saved([p]), NOW)["mentions"] == []


def test_only_the_fog_sentence_is_published():
    p = day_period("Monday", "Monday", "Cloudy. Fog patches dissipating in the morning. High plus 3.")
    assert [m["text"] for m in cp.fog_block(saved([p]), NOW)["mentions"]] == [
        "Fog patches dissipating in the morning."]


def test_forecast_issued_after_midnight_starting_with_last_night():
    # issued 03:30 local Monday 30 Nov (UTC-7); first period is still "Sunday night"
    ps = [day_period("Tonight", "Sunday night", "Fog patches."),
          day_period("Monday", "Monday", "Fog.")]
    b = cp.fog_block(saved(ps, issued="2026-11-30T10:30:00Z"), utc(2026, 11, 30, 10, 45))
    assert [(m["date"], m["period"]) for m in b["mentions"]] == [("2026-11-29", "night"), ("2026-11-30", "day")]
    assert [p["part"] for p in b["mentions"][0]["parts"]] == ["night"]  # the evening has passed


# --- missing or old feed: show nothing --------------------------------------------

def test_no_saved_forecast_means_no_block(tmp_path):
    assert cp.load_fog(tmp_path, KITIMAT, NOW) is None
    assert cp.fog_block(None, NOW) is None


def test_place_without_a_city_forecast_has_no_block(tmp_path):
    (tmp_path / "kitimat").mkdir()
    (tmp_path / "kitimat" / cp.SAVED).write_text(json.dumps(saved([])))
    assert cp.load_fog(tmp_path, {"id": "kitimat"}, NOW) is None


def test_forecast_older_than_a_day_means_no_block():
    assert cp.fog_block(saved([], issued="2026-11-28T15:59:00Z"), NOW) is None
    assert cp.fog_block(saved([], issued="2026-11-28T16:00:00Z"), NOW) is not None


def test_unreadable_saved_file_means_no_block(tmp_path):
    (tmp_path / "kitimat").mkdir()
    (tmp_path / "kitimat" / cp.SAVED).write_text("{not json")
    assert cp.load_fog(tmp_path, KITIMAT, NOW) is None


LISTING = '<a href="20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml">x</a>' \
          '<a href="20261129T150036.704Z_MSC_CitypageWeather_s0000756_fr.xml">x</a>' \
          '<a href="20261129T150036.704Z_MSC_CitypageWeather_s0000757_en.xml">x</a>'


def fake_get(files, calls):
    def get(url):
        calls.append(url)
        return files.get(url)
    return get


def test_fetch_saves_the_newest_english_file_and_skips_it_when_unchanged(tmp_path):
    body = (FIX / "kitimat-no-fog-2026-11-29T15Z_en.xml").read_bytes()
    folder = f"{cp.BASE}/BC/15/"
    files = {folder: LISTING.encode(),
             folder + "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml": body}
    calls = []
    now = utc(2026, 11, 29, 16, 5)
    r = cp.fetch(KITIMAT, tmp_path, now=now, get=fake_get(files, calls), echo=lambda *a: None)
    assert r == {"file": "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml", "new": True,
                 "issued_at": "2026-11-29T12:00:00Z", "logged": True}
    assert calls == [f"{cp.BASE}/BC/16/", folder, folder + r["file"]]  # hour 16 not made yet (404)
    rec = json.loads((tmp_path / "kitimat" / cp.SAVED).read_text())
    assert rec["file"] == r["file"] and rec["fetched_at"] == "2026-11-29T16:05:00Z"
    calls.clear()
    r = cp.fetch(KITIMAT, tmp_path, now=now, get=fake_get(files, calls), echo=lambda *a: None)
    assert r["new"] is False and calls == [f"{cp.BASE}/BC/16/", folder]  # listing only
    assert not (tmp_path / "refusals.jsonl").exists()


def test_missing_feed_is_logged_and_saves_nothing(tmp_path):
    calls = []
    r = cp.fetch(KITIMAT, tmp_path, now=NOW, get=fake_get({}, calls), echo=lambda *a: None)
    assert r is None and len(calls) == cp.LOOK_BACK_H + 1
    assert not (tmp_path / "kitimat" / cp.SAVED).exists()
    line = json.loads((tmp_path / "refusals.jsonl").read_text().splitlines()[0])
    assert line["source"] == "eccc_citypage" and line["kind"] == "missing"
    assert cp.load_fog(tmp_path, KITIMAT, NOW) is None


def test_refused_feed_keeps_the_saved_forecast_until_it_ages_out(tmp_path):
    (tmp_path / "kitimat").mkdir()
    (tmp_path / "kitimat" / cp.SAVED).write_text(json.dumps(saved([])))

    def down(url):
        raise RuntimeError("no answer after 3 tries: HTTP 500")
    assert cp.fetch(KITIMAT, tmp_path, now=NOW, get=down, echo=lambda *a: None) is None
    assert cp.load_fog(tmp_path, KITIMAT, NOW) is not None
    assert cp.load_fog(tmp_path, KITIMAT, NOW + 21 * 3600) is None  # issued 12:00, now 13:00 next day


def test_old_files_in_an_hour_folder_from_yesterday_are_ignored(tmp_path):
    # folders are by hour of day: hour 16 may still hold yesterday's file
    old = '<a href="20261128T160036.704Z_MSC_CitypageWeather_s0000756_en.xml">x</a>'
    calls = []
    get = fake_get({f"{cp.BASE}/BC/16/": old.encode()}, calls)
    assert cp.newest_file("BC", "s0000756", utc(2026, 11, 29, 16, 5), get) is None


def test_file_for_another_site_is_refused(tmp_path):
    body = (FIX / "burns-lake-fog-patches-2026-11-29T15Z_en.xml").read_bytes()
    folder = f"{cp.BASE}/BC/16/"
    name = "20261129T160036.704Z_MSC_CitypageWeather_s0000756_en.xml"
    files = {folder: f'<a href="{name}">'.encode(), folder + name: body}
    assert cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 16, 5), get=fake_get(files, []),
                    echo=lambda *a: None) is None
    assert not (tmp_path / "kitimat" / cp.SAVED).exists()
