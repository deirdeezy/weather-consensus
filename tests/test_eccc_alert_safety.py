"""To-do #56: a valid ECCC warning must never turn into a fresh all-clear.

Rule (owner, 30 Nov 2026): the alerts block may say "nothing in effect" only
after a complete, recent, verified check. Anything less is published as not
checked (stale true), so readers show "alerts weren't checked and may be in
effect", never "no alerts". Fixtures only, no network: the city page files are
the saved Kitimat file with a SAMPLE warning written into it.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage as cp  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "eccc_citypage"
KITIMAT = {"id": "kitimat", "name": "Kitimat", "lat": 54.0536, "lon": -128.6336,
           "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
MK_BAY = {"id": "mk-bay-marina", "name": "MK Bay Marina", "lat": 53.9806, "lon": -128.652,
          "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
FOLDER = f"{cp.BASE}/BC/15/"
OLDER = "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml"
NEWER = "20261129T151912.100Z_MSC_CitypageWeather_s0000756_en.xml"
WARNING = (b'<warnings>'
           b'<event type="warning" priority="high" alertColourLevel="orange" '
           b'description="SAMPLE - ORANGE WARNING - SNOWFALL" expiryTime="20261130060000" '
           b'url="https://weather.gc.ca/warnings/report_e.html?bcrm30">'
           b'<dateTime name="eventIssue" zone="UTC" UTCOffset="0"><timeStamp>20261129151500</timeStamp></dateTime>'
           b'</event></warnings>')


def utc(*a) -> int:
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp())


def quiet(*a):
    return None


def plain_file() -> bytes:
    return (FIX / "kitimat-no-fog-2026-11-29T15Z_en.xml").read_bytes()


def warning_file() -> bytes:
    body = plain_file()
    assert b"<warnings/>" in body
    return body.replace(b"<warnings/>", WARNING)


def listing(*names) -> bytes:
    return "".join(f'<a href="{n}">x</a>' for n in names).encode()


def server(names, files):
    """A city page folder that lists `names` and serves `files`."""
    answers = {FOLDER: listing(*names), **{FOLDER + n: b for n, b in files.items()}}
    return answers.get


def all_clear(block: dict) -> bool:
    """What a reader turns into "No Environment Canada alerts": nothing in effect and a fresh check."""
    return block["events"] == [] and block["stale"] is False


def accept_warning(store: Path, place=KITIMAT) -> dict:
    get = server([OLDER, NEWER], {NEWER: warning_file(), OLDER: plain_file()})
    r = cp.fetch(place, store, now=utc(2026, 11, 29, 15, 20), get=get, echo=quiet)
    assert r is not None and r["file"] == NEWER
    b = cp.load_alerts(store, place, utc(2026, 11, 29, 15, 20))
    assert [e["description"] for e in b["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL"]
    assert b["stale"] is False
    return b


# --- (a) an older city file for the same site ----------------------------------------

def test_older_city_file_for_the_same_site_never_replaces_a_warning(tmp_path):
    before = accept_warning(tmp_path)
    # one minute later the listing only shows the older file (no warning in it)
    behind = server([OLDER], {OLDER: plain_file()})
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 21), get=behind, echo=quiet)
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 21))
    assert not all_clear(b)
    assert [e["description"] for e in b["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL"]
    assert b["file_sent_at"] >= before["file_sent_at"]          # never backwards
    saved = json.loads((tmp_path / "kitimat" / cp.SAVED).read_text())
    assert saved["file"] == NEWER


def test_older_file_is_refused_per_site_not_only_per_place(tmp_path):
    # Kitimat has the newer file; MK Bay Marina (same site) must not take the older one later.
    accept_warning(tmp_path)
    behind = server([OLDER], {OLDER: plain_file()})
    cp.fetch(MK_BAY, tmp_path, now=utc(2026, 11, 29, 15, 21), get=behind, echo=quiet)
    b = cp.load_alerts(tmp_path, MK_BAY, utc(2026, 11, 29, 15, 21))
    assert not all_clear(b)


# --- (b) saved city data missing, its check receipt still there ---------------------------

def test_missing_saved_city_file_with_its_receipt_is_not_an_all_clear(tmp_path):
    accept_warning(tmp_path)
    (tmp_path / "kitimat" / cp.SAVED).unlink()
    assert (tmp_path / "kitimat" / cp.CHECKED).exists()
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 25))
    assert not all_clear(b)
    assert b["stale"] is True


def test_receipt_for_another_file_does_not_vouch_for_the_saved_one(tmp_path):
    accept_warning(tmp_path)
    saved_path = tmp_path / "kitimat" / cp.SAVED
    saved = json.loads(saved_path.read_text())
    saved["warnings"] = []          # the warnings no longer match what was checked
    saved_path.write_text(json.dumps(saved))
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 25))
    assert not all_clear(b)


# --- (c) a malformed sibling event --------------------------------------------------

def test_malformed_sibling_event_never_drops_the_valid_warning(tmp_path):
    accept_warning(tmp_path)
    broken = warning_file().replace(
        b"</event></warnings>",
        b'</event><event type="advisory" alertColourLevel="yellow" description="" '
        b'expiryTime="not-a-time" url="x"></event></warnings>')
    get = server([NEWER, "20261129T152500.000Z_MSC_CitypageWeather_s0000756_en.xml"],
                 {"20261129T152500.000Z_MSC_CitypageWeather_s0000756_en.xml": broken})
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 26), get=get, echo=quiet)
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 26))
    assert not all_clear(b)
    assert "SAMPLE - ORANGE WARNING - SNOWFALL" in [e["description"] for e in b["events"]]


# --- the positive case stays positive -------------------------------------------------

def test_a_complete_recent_bound_check_with_nothing_in_effect_is_an_all_clear(tmp_path):
    get = server([OLDER], {OLDER: plain_file()})
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 20), get=get, echo=quiet)
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 30))
    assert all_clear(b)
    assert b["check_verified"] is True and b["check_problem"] is None


def test_malformed_event_is_kept_and_named_as_the_problem(tmp_path):
    broken = warning_file().replace(
        b"</event></warnings>",
        b'</event><event type="advisory" alertColourLevel="yellow" description="SAMPLE - YELLOW ADVISORY - FOG" '
        b'expiryTime="2026-11-30 25:99" url="x"></event></warnings>')
    get = server([NEWER], {NEWER: broken})
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 20), get=get, echo=quiet)
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 21))
    assert [e["description"] for e in b["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL",
                                                       "SAMPLE - YELLOW ADVISORY - FOG"]
    assert b["check_problem"] == "malformed_event" and b["stale"] is True


def test_older_issue_in_a_newer_file_is_accepted_by_send_time(tmp_path):
    # R1.7 (#99, 10 Dec 2026): ECCC's send time decides which file is newer, not forecastIssue,
    # so a newer file that drops or adds a warning is never refused for an older forecast block.
    accept_warning(tmp_path)
    older_issue = plain_file().replace(b"<timeStamp>20261129120000</timeStamp>",
                                       b"<timeStamp>20261128230000</timeStamp>", 1)
    assert older_issue != plain_file()
    later = "20261129T153000.000Z_MSC_CitypageWeather_s0000756_en.xml"
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 31), get=server([later], {later: older_issue}),
             echo=quiet)
    saved = json.loads((tmp_path / "kitimat" / cp.SAVED).read_text())
    assert saved["file"] == later
    b = cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 31))
    assert b["events"] == [] and b["check_verified"] is True


def test_files_saved_before_this_change_are_read_again_once(tmp_path):
    # data branch files from 30 Nov: no "format", receipt without a binding
    get = server([OLDER], {OLDER: plain_file()})
    cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 20), get=get, echo=quiet)
    saved_path, checked_path = tmp_path / "kitimat" / cp.SAVED, tmp_path / "kitimat" / cp.CHECKED
    legacy = json.loads(saved_path.read_text())
    legacy.pop("format"), legacy.pop("warnings_malformed")
    saved_path.write_text(json.dumps(legacy))
    checked_path.write_text(json.dumps({"checked_at": "2026-11-29T15:20:00Z", "file": OLDER,
                                        "file_sent_at": "2026-11-29T15:00:36Z"}))
    assert cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 25))["check_problem"] == "receipt_mismatch"
    calls = []

    def counted(url):
        calls.append(url)
        return get(url)
    r = cp.fetch(KITIMAT, tmp_path, now=utc(2026, 11, 29, 15, 55), get=counted, echo=quiet)
    assert r["new"] is True and calls == [FOLDER, FOLDER + OLDER]    # re-read and validated
    assert all_clear(cp.load_alerts(tmp_path, KITIMAT, utc(2026, 11, 29, 15, 56)))
