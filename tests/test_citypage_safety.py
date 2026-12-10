"""Safety tests for ECCC land weather warnings (to-do #99: R1.1, R1.2, R1.4, R1.7).

Offline fixtures only, no network calls.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage as cp  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "eccc_citypage"
KITIMAT = {
    "id": "kitimat",
    "name": "Kitimat",
    "lat": 54.0536,
    "lon": -128.6336,
    "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"},
}
MK_BAY = {
    "id": "mk-bay-marina",
    "name": "MK Bay Marina",
    "lat": 53.9806,
    "lon": -128.652,
    "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"},
}
FOLDER_15 = f"{cp.BASE}/BC/15/"
OLDER = "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml"
NEWER = "20261129T151912.100Z_MSC_CitypageWeather_s0000756_en.xml"
EVEN_NEWER = "20261129T152800.000Z_MSC_CitypageWeather_s0000756_en.xml"
WARNING = (
    b'<warnings>'
    b'<event type="warning" priority="high" alertColourLevel="orange" '
    b'description="SAMPLE - ORANGE WARNING - SNOWFALL" expiryTime="20261130060000" '
    b'url="https://weather.gc.ca/warnings/report_e.html?bcrm30">'
    b'<dateTime name="eventIssue" zone="UTC" UTCOffset="0">'
    b'<timeStamp>20261129151500</timeStamp></dateTime>'
    b'</event></warnings>'
)


def _utc(*parts: int) -> int:
    return int(dt.datetime(*parts, tzinfo=dt.timezone.utc).timestamp())


def _quiet(*_args):
    return None


def _plain_xml() -> bytes:
    return (FIX / "kitimat-no-fog-2026-11-29T15Z_en.xml").read_bytes()


def _warning_xml() -> bytes:
    body = _plain_xml()
    assert b"<warnings/>" in body
    return body.replace(b"<warnings/>", WARNING)


def _listing(*names: str) -> bytes:
    return "".join(f'<a href="{n}">x</a>' for n in names).encode()


def _saved(file_name: str | None, warnings: list[dict] | None = None) -> dict:
    rec = cp.parse(_plain_xml())
    return {
        "format": cp.SAVED_FORMAT,
        "file": file_name,
        "fetched_at": "2026-11-29T12:05:00Z",
        **cp.lean(rec),
        "warnings": warnings if warnings is not None else [],
        "warnings_malformed": 0,
    }


# --- R1.1: file_sent_at max age -----------------------------------------------

def test_file_sent_at_age_boundary_119_vs_121_min():
    assert cp.ALERTS_FILE_MAX_AGE_MIN == 120
    name = "20261129T120000.000Z_MSC_CitypageWeather_s0000756_en.xml"
    saved = _saved(name)
    checked = cp.receipt(saved, _utc(2026, 11, 29, 13, 55, 0))

    b_119 = cp.alerts_block(KITIMAT, saved, checked, _utc(2026, 11, 29, 13, 59, 0))
    assert b_119["stale"] is False and b_119["check_verified"] is True

    b_120 = cp.alerts_block(KITIMAT, saved, checked, _utc(2026, 11, 29, 14, 0, 0))
    assert b_120["stale"] is False

    b_121 = cp.alerts_block(KITIMAT, saved, checked, _utc(2026, 11, 29, 14, 1, 0))
    assert b_121["stale"] is True


@pytest.mark.parametrize("bad_file", [None, "", "not-a-valid-file-name.xml"])
def test_missing_or_unreadable_file_sent_at_is_stale(bad_file):
    saved = _saved(bad_file)
    now = _utc(2026, 11, 29, 12, 10, 0)
    checked = cp.receipt(saved, now - 60)
    block = cp.alerts_block(KITIMAT, saved, checked, now)
    assert block["file_sent_at"] is None
    assert block["stale"] is True


def test_future_file_sent_at_beyond_skew_is_stale():
    now = _utc(2026, 11, 29, 15, 10, 0)
    near_future = "20261129T151459.000Z_MSC_CitypageWeather_s0000756_en.xml"
    far_future = "20261129T151501.000Z_MSC_CitypageWeather_s0000756_en.xml"

    s_ok = _saved(near_future)
    assert cp.alerts_block(KITIMAT, s_ok, cp.receipt(s_ok, now), now)["stale"] is False

    s_bad = _saved(far_future)
    assert cp.alerts_block(KITIMAT, s_bad, cp.receipt(s_bad, now), now)["stale"] is True


# --- R1.2: newest_file future skew --------------------------------------------

def test_newest_file_future_skew_boundary_299_vs_301_s():
    assert cp.FUTURE_SKEW_S == 300
    now = _utc(2026, 11, 29, 15, 10, 0)
    name_299 = "20261129T151459.000Z_MSC_CitypageWeather_s0000756_en.xml"
    name_300 = "20261129T151500.000Z_MSC_CitypageWeather_s0000756_en.xml"
    name_301 = "20261129T151501.000Z_MSC_CitypageWeather_s0000756_en.xml"

    got_299 = cp.newest_file("BC", "s0000756", now, {FOLDER_15: _listing(OLDER, name_299)}.get)
    assert got_299 == FOLDER_15 + name_299

    got_300 = cp.newest_file("BC", "s0000756", now, {FOLDER_15: _listing(OLDER, name_300)}.get)
    assert got_300 == FOLDER_15 + name_300

    got_301 = cp.newest_file("BC", "s0000756", now, {FOLDER_15: _listing(name_301)}.get)
    assert got_301 is None

    got_301_with_older = cp.newest_file("BC", "s0000756", now, {FOLDER_15: _listing(OLDER, name_301)}.get)
    assert got_301_with_older == FOLDER_15 + OLDER


# --- R1.4: future checked_at --------------------------------------------------

def test_future_checked_at_boundary_299_vs_301_s():
    name = "20261129T150000.000Z_MSC_CitypageWeather_s0000756_en.xml"
    saved = _saved(name)
    now = _utc(2026, 11, 29, 15, 10, 0)

    b_299 = cp.alerts_block(KITIMAT, saved, cp.receipt(saved, now + 299), now)
    assert b_299["stale"] is False

    b_300 = cp.alerts_block(KITIMAT, saved, cp.receipt(saved, now + 300), now)
    assert b_300["stale"] is False

    b_301 = cp.alerts_block(KITIMAT, saved, cp.receipt(saved, now + 301), now)
    assert b_301["stale"] is True


# --- R1.7: newer send time accepted, rejected newer file leaves unverified ----

def test_newer_send_time_with_older_forecast_issue_is_accepted(tmp_path):
    first_xml = _plain_xml()
    assert b"<timeStamp>20261129120000</timeStamp>" in first_xml
    t1 = _utc(2026, 11, 29, 15, 10, 0)
    r1 = cp.fetch(KITIMAT, tmp_path, now=t1,
                  get={FOLDER_15: _listing(OLDER), FOLDER_15 + OLDER: first_xml}.get, echo=_quiet)
    assert r1 is not None and r1["file"] == OLDER

    older_issue_warning = _warning_xml().replace(
        b"<timeStamp>20261129120000</timeStamp>",
        b"<timeStamp>20261129100000</timeStamp>",
        1,
    )
    t2 = _utc(2026, 11, 29, 15, 20, 0)
    r2 = cp.fetch(KITIMAT, tmp_path, now=t2,
                  get={FOLDER_15: _listing(OLDER, NEWER), FOLDER_15 + NEWER: older_issue_warning}.get,
                  echo=_quiet)
    assert r2 is not None and r2["new"] is True and r2["file"] == NEWER
    assert r2["issued_at"] == "2026-11-29T10:00:00Z"

    block = cp.load_alerts(tmp_path, KITIMAT, t2)
    assert block is not None
    assert [e["description"] for e in block["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL"]
    assert block["stale"] is False and block["check_verified"] is True and block["check_problem"] is None


def test_newer_file_rejected_for_parse_problem_leaves_check_unverified(tmp_path):
    t1 = _utc(2026, 11, 29, 15, 10, 0)
    cp.fetch(KITIMAT, tmp_path, now=t1,
             get={FOLDER_15: _listing(OLDER), FOLDER_15 + OLDER: _plain_xml()}.get, echo=_quiet)
    saved_before = (tmp_path / "kitimat" / cp.SAVED).read_bytes()
    b1 = cp.load_alerts(tmp_path, KITIMAT, t1)
    assert b1["stale"] is False and b1["check_verified"] is True

    # Newer file fails to parse: saved file stays untouched, check becomes unverified.
    t2 = _utc(2026, 11, 29, 15, 20, 0)
    r2 = cp.fetch(KITIMAT, tmp_path, now=t2,
                  get={FOLDER_15: _listing(OLDER, NEWER), FOLDER_15 + NEWER: b"<siteData><broken"}.get,
                  echo=_quiet)
    assert r2 is None
    assert (tmp_path / "kitimat" / cp.SAVED).read_bytes() == saved_before
    b2 = cp.load_alerts(tmp_path, KITIMAT, t2)
    assert b2["check_verified"] is False
    assert b2["stale"] is True
    assert b2["checked_at"] == "2026-11-29T15:10:00Z"

    # Next run sees only the older file: must NOT stamp a fresh checked_at onto the old file.
    t3 = _utc(2026, 11, 29, 15, 25, 0)
    r3 = cp.fetch(KITIMAT, tmp_path, now=t3,
                  get={FOLDER_15: _listing(OLDER), FOLDER_15 + OLDER: _plain_xml()}.get, echo=_quiet)
    assert r3 is None
    b3 = cp.load_alerts(tmp_path, KITIMAT, t3)
    assert b3["check_verified"] is False
    assert b3["stale"] is True
    assert b3["checked_at"] == "2026-11-29T15:10:00Z"

    # Sibling place sharing the same site must not accept the older file either.
    r_sib = cp.fetch(MK_BAY, tmp_path, now=t3,
                     get={FOLDER_15: _listing(OLDER), FOLDER_15 + OLDER: _plain_xml()}.get, echo=_quiet)
    assert r_sib is None
    assert cp.load_alerts(tmp_path, MK_BAY, t3)["stale"] is True

    # Recovery: once a valid newer file is served, the check becomes verified again.
    t4 = _utc(2026, 11, 29, 15, 30, 0)
    r4 = cp.fetch(KITIMAT, tmp_path, now=t4,
                  get={FOLDER_15: _listing(OLDER, EVEN_NEWER), FOLDER_15 + EVEN_NEWER: _warning_xml()}.get,
                  echo=_quiet)
    assert r4 is not None and r4["new"] is True and r4["file"] == EVEN_NEWER
    b4 = cp.load_alerts(tmp_path, KITIMAT, t4)
    assert b4["check_verified"] is True and b4["stale"] is False
    assert [e["description"] for e in b4["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL"]


@pytest.mark.parametrize("bad_body", [
    b"",
    (FIX / "burns-lake-fog-patches-2026-11-29T15Z_en.xml").read_bytes(),
])
def test_newer_file_rejected_for_empty_or_wrong_site_leaves_check_unverified(tmp_path, bad_body):
    t1 = _utc(2026, 11, 29, 15, 10, 0)
    cp.fetch(KITIMAT, tmp_path, now=t1,
             get={FOLDER_15: _listing(OLDER), FOLDER_15 + OLDER: _plain_xml()}.get, echo=_quiet)

    t2 = _utc(2026, 11, 29, 15, 20, 0)
    r2 = cp.fetch(KITIMAT, tmp_path, now=t2,
                  get={FOLDER_15: _listing(OLDER, NEWER), FOLDER_15 + NEWER: bad_body}.get, echo=_quiet)
    assert r2 is None
    b2 = cp.load_alerts(tmp_path, KITIMAT, t2)
    assert b2["check_verified"] is False and b2["stale"] is True

    # Next run seeing only the old file must not refresh checked_at.
    t3 = _utc(2026, 11, 29, 15, 25, 0)
    cp.fetch(KITIMAT, tmp_path, now=t3,
             get={FOLDER_15: _listing(OLDER), FOLDER_15 + OLDER: _plain_xml()}.get, echo=_quiet)
    b3 = cp.load_alerts(tmp_path, KITIMAT, t3)
    assert b3["check_verified"] is False and b3["stale"] is True
    assert b3["checked_at"] == "2026-11-29T15:10:00Z"
