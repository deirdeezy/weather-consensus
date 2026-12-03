"""Offline request, cache integrity and refusal tests for the optional nightly path."""
import datetime as dt
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import openmeteo, score

# A Tuesday: the nights after it are weekdays, so the weekly rebuild (Sundays) stays out of
# the warm-path tests. The rebuild tests below pick their own dates.
ISSUE = dt.date(2026, 10, 20)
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
        self.logged = []
        self.reply = response

    def get(self, url, log):
        query = parse_qs(urlsplit(url).query)
        first, last = query["start_date"][0], query["end_date"][0]
        self.calls.append((first, last))
        return self.reply(first, last)

    def observations(self, station, first, last):
        self.stations.append((first, last))
        # one daily record: an empty answer is malformed since to-do #57
        return {"features": [{"properties": {"LOCAL_DATE": f"{first} 00:00:00"}}]}

    def run(self, issue=ISSUE, fast=True, freshest=True, place=PLACE, rebuild=None):
        cfg = {"deterministic_pool": ["gem_seamless"], "fast_nightly": fast, "freshest_day": freshest}
        extra = {} if rebuild is None else {"rebuild": rebuild}
        return score.fetch_history(place, cfg, self.path, issue, self.get, self.observations,
                                   self.log, self.stale, **extra)[1]

    def log(self, source, kind, detail):
        self.logged.append((source, kind))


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


# --- outside review, 30 Nov 2026: failed signed caches and old provider revisions ---

HISTORY = "kitimat/history/prev_gem_seamless.json"
SUNDAY = dt.date(2026, 10, 25)


def refuse(*args):
    raise openmeteo.LimitRefused("daily limit", limit=True)


def full_window(issue):
    return (str(issue - 200 * DAY), str(issue))


@pytest.mark.parametrize("damage", ["changed value", "changed request", "signature removed",
                                    "request removed", "changed place"])
def test_failed_signed_cache_is_never_used_when_its_replacement_is_refused(tmp_path, damage):
    night = Night(tmp_path)
    night.run()
    path = tmp_path / HISTORY
    saved = json.loads(path.read_bytes())
    place = PLACE
    if damage == "changed value":
        saved["hourly"]["temperature_2m_previous_day1"][3] = 40.0
    elif damage == "changed request":
        saved["_history_request"] = saved["_history_request"].replace("gem_seamless", "icon_seamless")
    elif damage == "signature removed":
        del saved["_history_sha256"]
    elif damage == "request removed":
        del saved["_history_request"]
    else:
        place = dict(PLACE, elevation_m=400)
    path.write_text(json.dumps(saved))
    night.reply = refuse
    night.calls.clear()
    got = night.run(ISSUE + DAY, place=place)
    assert "gem_seamless" not in got
    assert night.calls == [full_window(ISSUE + DAY)]
    assert night.stale[-1] == {"download": "previous_runs", "source": "gem_seamless",
                               "why": "limit", "used": None}
    assert ("gem_seamless", "history_rejected") in night.logged
    assert path.exists()  # kept for the record; the next full download replaces it


def test_unsigned_legacy_record_is_migrated_once(tmp_path):
    night = Night(tmp_path)
    legacy = night.run(fast=False)["gem_seamless"]
    night.reply = refuse
    night.calls.clear()
    assert night.run(ISSUE + DAY)["gem_seamless"] == legacy  # refusal: the default path's copy
    assert night.stale[-1]["used"]
    night.reply = response
    night.run(ISSUE + DAY)
    night.run(ISSUE + 2 * DAY)
    assert night.calls[1:] == [full_window(ISSUE + DAY), (str(ISSUE - 4 * DAY), str(ISSUE + 2 * DAY))]
    assert "_history_sha256" in json.loads((tmp_path / HISTORY).read_bytes())


@pytest.mark.parametrize("problem", ["other place", "missing field", "gap", "not a response"])
def test_unsigned_record_that_fails_validation_or_provenance_is_not_used(tmp_path, problem):
    night = Night(tmp_path)
    night.run(fast=False)
    path = tmp_path / HISTORY
    raw = json.loads(path.read_bytes())
    if problem == "other place":  # an answer for another elevation or point
        raw["elevation"], raw["longitude"] = 400, -127.0
    elif problem == "missing field":
        del raw["hourly"]["precipitation_previous_day3"]
    elif problem == "gap":
        for column in raw["hourly"].values():
            column.pop(30)
    elif problem == "not a response":
        raw = {"hourly": {"time": []}}
    path.write_text(json.dumps(raw))
    night.reply = refuse
    assert "gem_seamless" not in night.run(ISSUE + DAY)
    assert night.stale[-1]["used"] is None


def test_weekly_rebuild_runs_on_sunday_only(tmp_path):
    night = Night(tmp_path)
    night.run(SUNDAY - 6 * DAY)  # Monday: first full window
    for offset in range(-5, 7):  # Tuesday to the next Saturday
        night.run(SUNDAY + offset * DAY)
    full = [i for i, (first, last) in enumerate(night.calls)
            if dt.date.fromisoformat(last) - dt.date.fromisoformat(first) == 200 * DAY]
    assert [night.calls[i][1] for i in full] == [str(SUNDAY - 6 * DAY), str(SUNDAY)]
    assert len(night.calls) == 13  # one request a night
    night.run(SUNDAY + 7 * DAY)  # the next Sunday
    assert night.calls[-1] == full_window(SUNDAY + 7 * DAY)
    night.run(SUNDAY + 7 * DAY)  # the later nightly run on the same Sunday
    assert night.calls[-1] == (str(SUNDAY + 1 * DAY), str(SUNDAY + 7 * DAY))


def test_rebuild_replaces_stitched_history_and_reports_drift(tmp_path):
    night = Night(tmp_path)
    night.run(SUNDAY - DAY)
    old = f"{SUNDAY - 150 * DAY}T05:00"

    def revised(first, last):
        new = response(first, last)
        hours = new["hourly"]["time"]
        if old in hours:  # a provider revision older than the seven-day overlap
            new["hourly"]["temperature_2m_previous_day2"][hours.index(old)] = 4.0
            new["hourly"]["precipitation_previous_day5"][hours.index(old)] = None
        return new

    night.reply = revised
    rebuild = {}
    got = night.run(SUNDAY, rebuild=rebuild)["gem_seamless"]
    assert night.calls[-1] == full_window(SUNDAY)
    assert got["hourly"] == revised(*full_window(SUNDAY))["hourly"]
    assert json.loads((tmp_path / HISTORY).read_bytes()) == got  # replaced and re-signed
    assert rebuild["rebuilt"] == ["gem_seamless"]
    stitched = rebuild["stitched"]["gem_seamless"]["hourly"]
    assert stitched["temperature_2m_previous_day2"][hours_from(SUNDAY, old)] == 2.5
    drift = rebuild["models"]["gem_seamless"]
    assert drift["values_changed"] == 1 and drift["values_cleared"] == 1 and drift["values_filled"] == 0
    assert drift["dates"] == [[old[:10], old[:10]]]
    assert drift["largest"] == {"field": "temperature_2m_previous_day2", "time": old,
                                "stitched": 2.5, "full": 4.0}


def hours_from(issue, hour):
    first = issue - 200 * DAY
    return (dt.date.fromisoformat(hour[:10]) - first).days * 24 + int(hour[11:13])


def test_refused_rebuild_falls_back_to_warm_path_and_retries_next_night(tmp_path):
    night = Night(tmp_path)
    warm = night.run(SUNDAY - DAY)

    def refuse_full(first, last):
        if dt.date.fromisoformat(last) - dt.date.fromisoformat(first) > 7 * DAY:
            raise openmeteo.LimitRefused("daily limit", limit=True)
        return response(first, last)

    night.reply = refuse_full
    night.calls.clear()
    rebuild = {}
    got = night.run(SUNDAY, rebuild=rebuild)["gem_seamless"]
    assert night.calls == [full_window(SUNDAY), (str(SUNDAY - 6 * DAY), str(SUNDAY))]
    assert got["hourly"]["time"][-1] == f"{SUNDAY}T23:00" and got != warm
    assert not night.stale  # the warm path got today's data: scores are as fresh as any weekday
    assert rebuild["refused"] == [{"model": "gem_seamless", "why": "limit"}]
    assert ("gem_seamless", "rebuild_refused") in night.logged
    state = json.loads((tmp_path / "kitimat/history/rebuild.json").read_bytes())
    assert state["gem_seamless"]["pending_since"] == str(SUNDAY)
    night.reply = response
    night.calls.clear()
    night.run(SUNDAY + DAY)  # Monday: retried
    night.run(SUNDAY + 2 * DAY)  # Tuesday: warm again
    assert night.calls == [full_window(SUNDAY + DAY), (str(SUNDAY - 4 * DAY), str(SUNDAY + 2 * DAY))]
    state = json.loads((tmp_path / "kitimat/history/rebuild.json").read_bytes())
    assert state["gem_seamless"] == {"last": str(SUNDAY + DAY), "pending_since": None}


def test_refused_rebuild_and_refused_tail_use_the_verified_copy(tmp_path):
    night = Night(tmp_path)
    saved = night.run(SUNDAY - DAY)["gem_seamless"]
    night.reply = refuse
    assert night.run(SUNDAY)["gem_seamless"] == saved
    assert night.stale[-1]["used"] and night.stale[-1]["why"] == "limit"


def test_rebuild_is_off_without_fast_nightly(tmp_path):
    night = Night(tmp_path)
    night.run(SUNDAY - DAY, fast=False)
    night.run(SUNDAY, fast=False)
    assert not (tmp_path / "kitimat/history/rebuild.json").exists()


def test_drift_record_reports_largest_weight_change():
    def scores(weight):
        return {"leads": {"1": {"tmax": {"sources": {"a": {"weight": weight}, "b": {"weight": 0.5}}}},
                          "9": {"tmax": {"sources": {"a": {"weight": 0.9}}}}}}

    assert score.largest_weight_change(scores(0.0619), scores(0.1286)) == {
        "lead": 1, "variable": "tmax", "source": "a", "stitched": 0.0619, "full": 0.1286,
        "change": 0.0667}
    assert score.largest_weight_change(scores(0.2), scores(0.2))["change"] == 0


def test_sunday_scoring_appends_one_drift_line(tmp_path, monkeypatch):
    monkeypatch.setattr(score.hz, "PACE_S", 0)
    cfg = {"deterministic_pool": ["gem_seamless", "icon_seamless"], "fast_nightly": True,
           "freshest_day": True}
    night = Night(tmp_path)
    old = f"{SUNDAY - 120 * DAY}T12:00"

    def get(url, log=None):
        if "single-runs" in url:
            return {"hourly": {"time": [], "temperature_2m": [], "precipitation": []}}
        data = night.get(url, log)
        hours = data["hourly"]["time"]
        if "icon_seamless" in url:  # one model's archive moves 2 to 12 deg C on old days
            for i, hour in enumerate(hours):
                data["hourly"]["temperature_2m_previous_day1"][i] = 2.0 + dt.date.fromisoformat(hour[:10]).toordinal() % 11
        if night.revise and "gem_seamless" in url and old in hours:
            data["hourly"]["temperature_2m_previous_day1"][hours.index(old)] = 9.5
        return data

    def station(cid, first, last):
        days = pd.date_range(first, last, freq="D").date[:-1]
        return {"features": [{"properties": {"LOCAL_DATE": f"{d} 00:00:00", "MAX_TEMPERATURE": 2.5 + i % 3,
                                             "MIN_TEMPERATURE": 0.5, "TOTAL_PRECIPITATION": 1.0}}
                             for i, d in enumerate(days)]}

    def night_run(issue):
        try:
            score.score(PLACE, cfg, tmp_path, issue=issue, get=get, fetch_obs=station,
                        fetch_normal=lambda cid: [], echo=lambda *a: None, now=1_700_000_000)
        except score.ScoresRejected:
            pass  # the drift line does not depend on the candidate being promoted

    night.revise = False
    night_run(SUNDAY - DAY)
    drift = tmp_path / "kitimat/history/rebuild_drift.jsonl"
    assert not drift.exists()
    night.revise = True
    night_run(SUNDAY)
    lines = drift.read_text().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["issue_date"] == str(SUNDAY) and rec["rebuilt"] == ["gem_seamless", "icon_seamless"]
    assert rec["unchanged"] == ["icon_seamless"] and list(rec["models"]) == ["gem_seamless"]
    assert rec["values_changed"] == 1 and rec["refused"] == [] and rec["not_compared"] == []
    assert rec["largest_weight_change"]["change"] >= 0


def test_sunday_without_station_data_still_records_the_value_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(score.hz, "PACE_S", 0)
    cfg = {"deterministic_pool": ["gem_seamless"], "fast_nightly": True, "freshest_day": True}
    night = Night(tmp_path)
    night.run(SUNDAY - DAY)
    (tmp_path / "kitimat/history/eccc_daily_1064324.json").unlink()  # no saved station copy either

    def down(*args):
        raise RuntimeError("station service down")

    with pytest.raises(RuntimeError, match="no station observations"):
        score.score(PLACE, cfg, tmp_path, issue=SUNDAY, get=night.get, fetch_obs=down,
                    fetch_normal=lambda cid: [], echo=lambda *a: None, now=1_700_000_000)
    rec = json.loads((tmp_path / "kitimat/history/rebuild_drift.jsonl").read_text())
    assert rec["rebuilt"] == ["gem_seamless"] and rec["largest_weight_change"] is None
