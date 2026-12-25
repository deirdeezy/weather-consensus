"""A searched place's day is its own (wxc.placeday), against boundaries worked out by hand."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import daily, placeday, publish  # noqa: E402
from wxc import openmeteo as om  # noqa: E402

CASES = json.loads((ROOT / "tests" / "fixtures" / "region" / "days.json").read_text())


def utc(text):
    return dt.datetime.fromisoformat(text).replace(tzinfo=None)


@pytest.mark.parametrize("case", CASES, ids=[f"{c['zone']} {c['at']}" for c in CASES])
def test_day_boundaries(case):
    zone, day = case["zone"], dt.date.fromisoformat(case["date"])
    assert placeday.date_at(utc(case["at"]), zone) == day
    assert placeday.start_of(day, zone) == utc(case["start"])
    hours = placeday.hours_of(day, zone)
    assert len(hours) == case["hours"]
    assert {placeday.date_at(t, zone) for t in hours} == {day}


@pytest.mark.parametrize("zone, start, n, peak", [
    ("Europe/London", "2026-07-03T23:00", 24, "2026-07-04T05:00"),    # 6 AM: was counted in the day before
    ("Pacific/Honolulu", "2026-12-25T10:00", 24, "2026-12-26T07:00"),  # 9 PM: was counted in the day after
    ("Europe/London", "2026-10-24T23:00", 25, "2026-10-25T23:00"),    # the 25th hour
    ("Europe/London", "2026-03-29T00:00", 23, "2026-03-29T22:00"),
])
def test_a_high_counts_on_the_day_it_happens(zone, start, n, peak):
    first = utc(start) - dt.timedelta(hours=24)
    times = [(first + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M") for k in range(72)]
    temps = [20.0 if t == peak else 5.0 for t in times]
    rain = [1.0] * len(times)
    day = placeday.date_at(utc(peak), zone)
    out = daily.hourly_to_daily(times, temps, rain, zone=zone)
    assert out["tmax"][day] == 20.0
    assert (out["tmax"].drop(day).dropna() == 5.0).all()
    assert out["pcp"][day] == n


def test_the_request_covers_fifteen_whole_local_days():
    url = om.point_url("51.51", "-0.13", dt.date(2026, 10, 23), ["ecmwf_ifs"], "Europe/London")
    assert "start_hour=2026-10-22T23%3A00&end_hour=2026-11-07T00%3A00" in url


def test_published_places_keep_the_climate_day_their_scores_use():
    for pid, zone in (("yuma", "America/Phoenix"), ("ottawa", "America/Toronto"), ("kitimat", "America/Vancouver")):
        assert placeday.zone_of({"id": pid, "timezone": zone}) is None
    assert placeday.zone_of({"id": "point-4071n-7401w", "timezone": "America/New_York"}) == "America/New_York"
    assert placeday.zone_of({"id": "point-5478n-12717w", "timezone": "America/Vancouver"}) is None
    now = int(dt.datetime(2026, 7, 4, 5, 30, tzinfo=dt.timezone.utc).timestamp())
    assert publish.issue_date_at(now) == dt.date(2026, 7, 3)
    assert publish.issue_date_at(now, "Europe/London") == dt.date(2026, 7, 4)
