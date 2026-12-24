"""A damaged ECCC bulletin or model run must never hide a warning or replace good wind. Synthetic values."""
import copy
import json
from pathlib import Path
import sys

from jsonschema import validate
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import publish_marine as pub
from test_marine import BUOY, feature, grid
from wxc.marine import channel as c

T0 = c.epoch("2027-01-15T08:30:00Z")
GALE = {"name": {"en": "SAMPLE Gale warning"}, "status": {"en": "IN EFFECT"}}
STORM = {"name": {"en": "SAMPLE Storm warning"}, "status": {"en": "IN EFFECT"}}


def bulletin(stamp, events=(), **changes):
    f = copy.deepcopy(feature())
    f["properties"]["lastUpdated"] = stamp
    f["properties"]["warnings"] = {"locations": [{"events": list(events)}] if events else []}
    for key, value in changes.items():
        if value is None:
            f["properties"].pop(key, None)
        else:
            f["properties"][key] = value
    return f


def run(tmp_path, answers, when, get=None):
    """`answers` are served in turn, the last one again and again. Returns the published file and the read count."""
    reads = []

    def read(url):
        if "ndbc" in url:
            return BUOY
        reads.append(url)
        answer = answers[min(len(reads), len(answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer)

    def refuse(*args, **kwargs):
        raise OSError()
    doc = pub.publish(tmp_path / "state", tmp_path / "public", now=when, get=get or refuse, read_url=read,
                      sleep=lambda s: None)
    validate(doc, json.loads((ROOT / "docs/marine/marine-v1.schema.json").read_bytes()))
    return doc, len(reads)


def names(doc):
    return [e["name"] for e in doc["official"]["events"]]


def test_unreadable_warning_list_is_retried_and_keeps_the_known_gale(tmp_path):
    run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [GALE])], T0)
    broken = bulletin("2027-01-15T09:00:00Z", warnings=None)
    for hour in (1, 2):  # a second bad hour must not lose it or repeat the note
        doc, reads = run(tmp_path, [broken], T0 + hour * 3600)
        assert reads == pub.OFFICIAL_TRIES
        assert doc["official"]["complete"] is False
        assert names(doc) == ["SAMPLE Gale warning"]
        assert doc["official"]["events"][0]["status"] == "IN EFFECT" + c.UNCONFIRMED


def test_a_retry_that_reads_the_whole_list_wins(tmp_path):
    run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [GALE])], T0)
    doc, reads = run(tmp_path, [bulletin("2027-01-15T09:00:02Z", warnings=None),
                                bulletin("2027-01-15T09:00:00Z", [STORM])], T0 + 3600)
    assert reads == 2 and doc["official"]["complete"]
    assert names(doc) == ["SAMPLE Storm warning"]


def test_whole_copy_a_moment_older_than_a_saved_partial_one_is_accepted(tmp_path):
    run(tmp_path, [bulletin("2027-01-15T08:00:02Z", warnings=None)], T0)
    doc, _ = run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [GALE])], T0 + 3600)
    assert doc["official"]["complete"] and names(doc) == ["SAMPLE Gale warning"]
    assert doc["official"]["events"][0]["status"] == "IN EFFECT"


def test_an_older_all_clear_never_answers_for_a_newer_unreadable_list(tmp_path):
    clear = bulletin("2027-01-15T08:00:00Z")
    run(tmp_path, [clear], T0)
    doc, _ = run(tmp_path, [bulletin("2027-01-15T09:00:00Z", warnings=None), clear], T0 + 3600)
    assert doc["official"]["complete"] is False


def test_partial_list_adds_the_new_warning_beside_the_known_one(tmp_path):
    run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [GALE])], T0)
    partial = bulletin("2027-01-15T09:00:00Z")
    partial["properties"]["warnings"]["locations"] = ["unreadable", {"events": [STORM, "unreadable"]}]
    doc, _ = run(tmp_path, [partial], T0 + 3600)
    assert doc["official"]["complete"] is False
    assert sorted(names(doc)) == ["SAMPLE Gale warning", "SAMPLE Storm warning"]


def test_ended_warning_is_not_carried_and_a_whole_list_clears_the_rest(tmp_path):
    ended = {**GALE, "status": {"en": "ENDED"}}
    run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [ended, STORM])], T0)
    doc, _ = run(tmp_path, [bulletin("2027-01-15T09:00:00Z", warnings=None)], T0 + 3600)
    assert names(doc) == ["SAMPLE Storm warning"]
    doc, _ = run(tmp_path, [bulletin("2027-01-15T10:00:00Z")], T0 + 7200)
    assert doc["official"]["complete"] and names(doc) == []


def test_new_warning_survives_a_missing_or_faulty_forecast(tmp_path):
    wave = {"locations": [{"weatherCondition": {"textSummary": {"en": "SAMPLE waves"}}}]}  # no issue time
    for n, change in enumerate(({"regularForecast": None}, {"waveForecast": wave},
                                {"regularForecast": {"issuedDatetimeUTC": "2027-01-15T09:00:00Z", "locations": None}})):
        place = tmp_path / str(n)
        before, _ = run(place, [bulletin("2027-01-15T08:00:00Z")], T0)
        doc, _ = run(place, [bulletin("2027-01-15T09:00:00Z", [GALE], **change)], T0 + 3600)
        assert doc["official"]["complete"] and names(doc) == ["SAMPLE Gale warning"]
        # The last readable forecast stays, with its own issue time.
        assert doc["official"]["products"] == before["official"]["products"]


def test_new_warning_is_published_with_no_forecast_ever_read(tmp_path):
    doc, _ = run(tmp_path, [bulletin("2027-01-15T09:00:00Z", [GALE], regularForecast=None)], T0 + 3600)
    assert names(doc) == ["SAMPLE Gale warning"] and doc["official"]["products"] == []


def test_empty_bulletin_is_not_an_all_clear(tmp_path):
    run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [GALE])], T0)
    for hour in (1, 2):
        doc, _ = run(tmp_path, [bulletin("2027-01-15T09:00:00Z", regularForecast=None)], T0 + hour * 3600)
        assert doc["official"]["complete"] is False and names(doc) == ["SAMPLE Gale warning"]


@pytest.mark.parametrize("stamp", ["2027-01-15T08:00:00Z", "2027-01-15T08:00:02Z"])
@pytest.mark.parametrize("saved", [False, True])
def test_an_all_clear_as_old_or_older_never_erases_a_storm_just_read(tmp_path, saved, stamp):
    damaged, clear = bulletin(stamp, [STORM, None]), bulletin("2027-01-15T08:00:00Z")
    if saved:
        run(tmp_path, [damaged], T0)
    for hour in (1, 2):
        doc, _ = run(tmp_path, [clear] if saved else [damaged, clear], T0 + hour * 3600)
        assert doc["official"]["complete"] is False and names(doc) == ["SAMPLE Storm warning"]
    doc, _ = run(tmp_path, [bulletin("2027-01-15T10:00:00Z")], T0 + 3 * 3600)  # a newer whole list does
    assert doc["official"]["complete"] and names(doc) == []


def test_a_worse_retry_keeps_a_storm_read_earlier_in_the_hour(tmp_path):
    first = bulletin("2027-01-15T08:00:00Z", [STORM, None])
    for n, later in enumerate(("2027-01-15T08:01:00Z", "2027-01-15T07:59:58Z")):
        doc, _ = run(tmp_path / str(n), [first, bulletin(later, warnings=None)], T0)
        assert names(doc) == ["SAMPLE Storm warning"]


def test_an_explicit_end_beats_a_gale_only_carried_along(tmp_path):
    run(tmp_path, [bulletin("2027-01-15T08:00:00Z", [GALE])], T0)
    ended = {**GALE, "status": {"en": "ENDED"}}
    for hour in (1, 2):
        doc, _ = run(tmp_path, [bulletin("2027-01-15T09:00:00Z", warnings=None),
                                bulletin("2027-01-15T09:00:00Z", [ended, None])], T0 + hour * 3600)
        assert [e["status"] for e in doc["official"]["events"]] == ["ENDED"]


def test_an_old_all_clear_is_not_renewed_once_a_newer_unreadable_bulletin_is_seen(tmp_path):
    clear = bulletin("2027-01-15T08:00:00Z")
    run(tmp_path, [clear], T0)
    broken = bulletin("2027-01-15T10:00:00Z", regularForecast=None, warnings=None)
    doc, _ = run(tmp_path, [broken, clear], T0 + 7200)
    assert doc["official"]["complete"] is False
    before = doc["official"]
    doc, _ = run(tmp_path, [clear], T0 + 10800)  # nor in the next hour
    assert doc["official"] == before


def test_warning_without_a_status_is_still_listed():
    f = bulletin("2027-01-15T08:00:00Z", [{"name": {"en": "SAMPLE Storm warning"}}])
    b = c.parse_official(f, c.AREA, T0)
    assert b["complete"] is False
    assert [(e["name"], e["status"]) for e in b["events"]] == [("SAMPLE Storm warning", c.NO_STATUS)]


def winds(run_time, wind, gust):
    g = grid()
    g["hourly"]["time"] = [T0 + 3600 * h for h in range(6)]
    for key, value in zip(c.FIELDS, (wind, 180, gust, 0, None)):
        g["hourly"][key] = value if isinstance(value, list) else [value] * 6
    return run_time, g


def source(served):
    def get(url, tries):
        if "static/meta" in url:
            return {"last_run_initialisation_time": served[0], "last_run_availability_time": served[0]}
        return served[1]
    return get


def test_new_run_missing_wind_keeps_the_good_run_and_is_fetched_again(tmp_path):
    area = [bulletin("2027-01-15T08:00:00Z")]
    gaps = [60] * 3 + [None] * 3
    run(tmp_path, area, T0, source(winds(T0 - 7200, 60, 90)))
    for wind, gust in ((None, None), (gaps, 90), (60, gaps)):
        doc, _ = run(tmp_path, area, T0 + 600, source(winds(T0 - 3600, wind, gust)))
        assert {g["run"] for g in doc["model"]["grids"]} == {T0 - 7200}
        assert all(h["gust"] is not None for h in doc["model"]["hours"])
    doc, _ = run(tmp_path, area, T0 + 1200, source(winds(T0 - 3600, 50, 70)))
    assert {g["run"] for g in doc["model"]["grids"]} == {T0 - 3600}


def test_run_with_no_wind_is_refused_even_with_nothing_saved(tmp_path):
    doc, _ = run(tmp_path, [bulletin("2027-01-15T08:00:00Z")], T0, source(winds(T0 - 3600, None, None)))
    assert doc["model"]["hours"] == []


def test_run_with_wind_only_in_the_past_is_refused(tmp_path):
    late = winds(T0 - 3600, [60, None, None, None, None, None], None)
    late[1]["hourly"]["time"] = [T0 - 7200 + 3600 * h for h in range(6)]
    doc, _ = run(tmp_path, [bulletin("2027-01-15T08:00:00Z")], T0, source(late))
    assert doc["model"]["grids"] == []


# Second opinion by GPT-6.3 Astra, 24 Dec 2026: each failed before the 60-second rule in publish_marine.py.
def at(clock, events=(), **changes):
    return bulletin(f"2027-01-15T{clock}Z", events, **changes)


def active(doc):
    return [(e["location"], e["name"]) for e in doc["official"]["events"]
            if e["status"].startswith("IN EFFECT")]


STORM_KEY = ("Douglas Channel", "SAMPLE Storm warning")
END = {**STORM, "status": {"en": "ENDED"}}


def test_fast_mirror_cannot_clear_partial_storm(tmp_path):
    # Same issue, same products, stamps inside the observed mirror spread.
    doc, _ = run(tmp_path, [at("08:00:00", [STORM, None]), at("08:00:03")], T0)
    assert (doc["official"]["complete"], active(doc)) == (False, [STORM_KEY])


def test_same_stamp_must_cover_saved_complete_list(tmp_path):
    run(tmp_path, [at("08:00:00", [STORM])], T0)
    doc, _ = run(tmp_path, [at("08:00:00")], T0 + 3600)
    assert active(doc) == [STORM_KEY], doc["official"]


def test_older_end_cannot_override_newer_direct_sighting(tmp_path):
    # Not a carried warning: the newer reading explicitly says IN EFFECT.
    doc, _ = run(tmp_path, [at("08:00:45", [STORM, None]), at("08:00:00", [END])], T0)
    assert (doc["official"]["complete"], active(doc)) == (False, [STORM_KEY])


def test_duplicate_end_does_not_hide_active_entry_on_next_bad_check(tmp_path):
    first = at("08:00:00", warnings={"locations": [
        {"name": {"en": "North"}, "events": [STORM, END]},
        {"name": {"en": "South"}, "events": [STORM, GALE]},
    ]})
    before, _ = run(tmp_path, [first], T0)
    doc, _ = run(tmp_path, [at("09:00:00", warnings=None)], T0 + 3600)
    assert sorted(active(doc)) == sorted(active(before))


def test_repaired_same_run_fills_gaps_without_waiting_for_new_cycle(tmp_path):
    # Cold start: no previous run to compare. Both models serve the same six slots.
    answers = [at("08:00:00")]
    cycle = T0 - 3600
    partial = winds(cycle, [60, 60, 60, None, None, None], [90, 90, 90, None, None, None])
    run(tmp_path, answers, T0, source(partial))
    doc, _ = run(tmp_path, answers, T0 + 3600, source(winds(cycle, 60, 90)))
    assert [(h["time"] - T0, h["wind"] is not None, h["gust"] is not None)
            for h in doc["model"]["hours"]] == [(i * 3600, True, True) for i in range(1, 6)]


def test_newer_copy_of_one_bulletin_may_end_a_warning_by_name(tmp_path):
    run(tmp_path, [at("08:00:00", [STORM])], T0)
    doc, _ = run(tmp_path, [at("08:00:03", [END])], T0 + 3600)
    assert doc["official"]["complete"] and active(doc) == []
