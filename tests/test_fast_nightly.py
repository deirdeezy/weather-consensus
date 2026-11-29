"""Offline request, cache integrity and refusal tests for the optional nightly path."""
import datetime as dt
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import openmeteo, score

ISSUE = dt.date(2026, 10, 24)
DAY = dt.timedelta(days=1)
PLACE = {"id": "kitimat", "lat": 54.05, "lon": -128.63, "elevation_m": 98,
         "truth": {"climate_id": "1064324"}}


def response(first, last):
    start, end = dt.date.fromisoformat(first), dt.date.fromisoformat(last)
    hours = [f"{start + day * DAY}T{hour:02}:00"
             for day in range((end - start).days + 1) for hour in range(24)]
    units = {"time": "iso8601"}
    values = {"time": hours}
    for lead in range(1, 8):
        for variable, unit in (("temperature_2m", "°C"), ("precipitation", "mm")):
            key = f"{variable}_previous_day{lead}"
            units[key] = unit
            values[key] = [2.5] * len(hours)
    return {"latitude": 54.05, "longitude": -128.63, "elevation": 98, "utc_offset_seconds": 0,
            "hourly_units": units, "hourly": values}


class Night:
    def __init__(self, path):
        self.path = path
        self.calls = []
        self.stations = []
        self.stale = []
        self.reply = response

    def get(self, url, log):
        query = parse_qs(urlsplit(url).query)
        first, last = query["start_date"][0], query["end_date"][0]
        self.calls.append((first, last))
        return self.reply(first, last)

    def observations(self, station, first, last):
        self.stations.append((first, last))
        return {"features": []}

    def run(self, issue=ISSUE, fast=True, freshest=True, place=PLACE):
        cfg = {"deterministic_pool": ["gem_seamless"], "fast_nightly": fast, "freshest_day": freshest}
        return score.fetch_history(place, cfg, self.path, issue, self.get, self.observations,
                                   lambda *args: None, self.stale)[1]


@pytest.mark.parametrize("freshest", [False, True])
def test_tail_replaces_all_fields_and_preserves_full_station_window(tmp_path, freshest):
    night = Night(tmp_path)
    night.run(freshest=freshest)
    last = ISSUE if freshest else ISSUE - DAY
    assert night.calls == [(str(ISSUE - 200 * DAY), str(last))]
    def revised(first, end):
        new = response(first, end)
        new["hourly"]["temperature_2m_previous_day1"][0] = None
        new["hourly"]["precipitation_previous_day7"][5] = 7.75
        return new

    night.reply = revised
    result = night.run(ISSUE + DAY, freshest=freshest)["gem_seamless"]["hourly"]
    assert night.calls[-1] == (str(last - 5 * DAY), str(last + DAY))
    assert night.stations[-1] == (str(ISSUE - 199 * DAY), str(ISSUE + DAY))
    assert result["time"][0] == f"{ISSUE - 199 * DAY}T00:00"
    assert result["time"][-1] == f"{last + DAY}T23:00"
    assert result["temperature_2m_previous_day1"][-168] is None
    assert result["precipitation_previous_day7"][-163] == 7.75


@pytest.mark.parametrize("damage", ["absent", "gap", "missing field", "bad bytes", "changed value",
                                    "legacy", "changed place", "missed nights"])
def test_missing_or_incompatible_history_fetches_full_window(tmp_path, damage):
    night = Night(tmp_path)
    night.run()
    path = tmp_path / "kitimat/history/prev_gem_seamless.json"
    saved = json.loads(path.read_bytes())
    issue, place = ISSUE + DAY, PLACE
    if damage == "absent":
        path.unlink()
    elif damage == "bad bytes":
        path.write_bytes(b"{")
    elif damage == "changed place":
        place = dict(PLACE, elevation_m=400)
    elif damage == "missed nights":
        issue = ISSUE + 9 * DAY
    else:
        if damage == "gap":
            saved["hourly"]["time"].pop(40)
        elif damage == "missing field":
            del saved["hourly"]["precipitation_previous_day2"]
        elif damage == "legacy":
            del saved["_history_request"]
        else:
            saved["hourly"]["temperature_2m_previous_day2"][0] = None
        path.write_text(json.dumps(saved))
    night.calls.clear()
    night.run(issue, place=place)
    assert night.calls == [(str(issue - 200 * DAY), str(issue))]


def test_incomplete_tail_retries_full_and_preserves_valid_cache_on_failure(tmp_path):
    night = Night(tmp_path)
    previous = night.run()["gem_seamless"]
    def incomplete(first, last):
        data = response(first, last)
        data["hourly"]["time"].pop()
        return data

    night.reply = incomplete
    assert night.run(ISSUE + DAY)["gem_seamless"] == previous
    assert night.calls[-2:] == [(str(ISSUE - 5 * DAY), str(ISSUE + DAY)),
                                (str(ISSUE - 199 * DAY), str(ISSUE + DAY))]
    assert night.stale[-1]["used"]
    assert json.loads((tmp_path / "kitimat/history/prev_gem_seamless.json").read_bytes()) == previous


def test_refused_tail_never_escalates_to_large_request(tmp_path):
    night = Night(tmp_path)
    saved = night.run()["gem_seamless"]
    def refuse(*args):
        raise openmeteo.LimitRefused("daily limit", limit=True)

    night.reply = refuse
    night.calls.clear()
    assert night.run(ISSUE + DAY)["gem_seamless"] == saved
    assert len(night.calls) == 1
    assert night.stale[-1]["why"] == "limit"


def test_first_enabled_night_refusal_falls_back_like_default(tmp_path):
    night = Night(tmp_path)
    legacy = night.run(fast=False)["gem_seamless"]
    def refuse(*args):
        raise openmeteo.LimitRefused("daily limit", limit=True)

    night.reply = refuse
    night.calls.clear()
    assert night.run(ISSUE + DAY)["gem_seamless"] == legacy
    assert len(night.calls) == 1
    assert night.stale[-1]["used"]
    path = tmp_path / "kitimat/history/prev_gem_seamless.json"
    path.write_bytes(b"{")
    assert "gem_seamless" not in night.run(ISSUE + DAY)


def test_default_still_uses_full_plain_response_after_enabled_run(tmp_path):
    night = Night(tmp_path)
    night.run()
    result = night.run(ISSUE + DAY, fast=False)["gem_seamless"]
    assert night.calls[-1] == (str(ISSUE - 199 * DAY), str(ISSUE + DAY))
    assert result == response(*night.calls[-1])


@pytest.mark.parametrize("problem", ["grid changed", "missing column", "duplicate hour"])
def test_bad_overlap_is_replaced_with_one_complete_backfill(tmp_path, problem):
    night = Night(tmp_path)
    night.run()
    def recovered(first, last):
        data = response(first, last)
        if problem == "grid changed":
            data["latitude"] = 54.06
        elif len(data["hourly"]["time"]) == 7 * 24:
            if problem == "missing column":
                del data["hourly"]["temperature_2m_previous_day7"]
            else:
                data["hourly"]["time"][5] = data["hourly"]["time"][4]
        return data

    night.calls.clear()
    night.reply = recovered
    got = night.run(ISSUE + DAY)["gem_seamless"]
    assert night.calls == [(str(ISSUE - 5 * DAY), str(ISSUE + DAY)),
                           (str(ISSUE - 199 * DAY), str(ISSUE + DAY))]
    assert not night.stale
    assert got["hourly"] == recovered(*night.calls[-1])["hourly"]
