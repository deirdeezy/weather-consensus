"""GeoMet weather-alerts in shadow beside the city page route (to-do #54).

Synthetic features and fake fetchers only, no network. The property names
follow a real weather-alerts feature (alert_code "SFW", alert_type "warning",
alert_name_en "snowfall warning", risk_colour_en "yellow", status_en
"continued"); every value here is SAMPLE data.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import citypage  # noqa: E402
from wxc import geomet_alerts as ga  # noqa: E402
from wxc.refresh import _write_json  # noqa: E402
from scripts import alerts_compare  # noqa: E402

NOW = int(dt.datetime(2026, 12, 19, 18, 0, tzinfo=dt.timezone.utc).timestamp())
PLACE = {"id": "kitimat", "name": "Kitimat", "lat": 54.05, "lon": -128.65,
         "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
SQUARE = [[-129.0, 53.5], [-128.0, 53.5], [-128.0, 54.5], [-129.0, 54.5], [-129.0, 53.5]]


def poly(*rings):
    return {"type": "Polygon", "coordinates": [list(r) for r in rings]}


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def props(**over):
    p = {"alert_code": "SFW", "alert_type": "warning", "alert_name_en": "snowfall warning",
         "alert_short_name_en": "snowfall", "publication_datetime": "2026-12-19T15:00:00Z",
         "expiration_datetime": "2026-12-20T15:00:00Z", "validity_datetime": "2026-12-19T15:00:00Z",
         "event_end_datetime": "2026-12-20T12:00:00Z", "alert_text_en": "SAMPLE text.",
         "risk_colour_en": "yellow", "confidence_en": "high", "impact_en": "moderate",
         "feature_name_en": "SAMPLE area", "province": "BC", "status_en": "continued",
         "feature_id": "SAMPLE-1"}
    p.update(over)
    return {k: v for k, v in p.items() if v is not ...}


def feature(geometry=None, **over):
    return {"type": "Feature", "geometry": poly(SQUARE) if geometry is None else geometry,
            "properties": props(**over)}


def answer(*features, matched=None):
    return {"type": "FeatureCollection", "features": list(features),
            "numberMatched": len(features) if matched is None else matched, "numberReturned": len(features)}


def result(*features, matched=None):
    payload = answer(*features, matched=matched)
    if matched == "missing":
        payload.pop("numberMatched")
    problem = ga.answer_problem(payload)
    return {"ok": problem is None, "checked_at": None if problem else ga.iso(NOW), "now": NOW,
            "features": [] if problem else payload["features"], "problem": problem, "url": "u"}


def run(tmp_path, *features, places=(PLACE,), **kw):
    return ga.shadow_run(list(places), tmp_path, get=lambda url: answer(*features, **kw),
                         echo=lambda *a: None, clock=lambda: NOW)


# --- point in polygon ----------------------------------------------------------

def test_inside_outside_edge_and_vertex():
    sq = ga.polygons(poly(SQUARE))[0]
    assert ga.contains(sq, -128.5, 54.0)
    assert not ga.contains(sq, -127.5, 54.0)
    assert ga.contains(sq, -128.0, 54.0)       # on the east edge
    assert ga.contains(sq, -129.0, 53.5)       # on a corner
    assert not ga.contains(sq, -128.0, 55.0)   # in line with an edge, past its end


def test_hole_is_outside_but_its_edge_is_inside():
    p = ga.polygons(poly(SQUARE, box(-128.7, 53.9, -128.3, 54.1)))[0]
    assert not ga.contains(p, -128.5, 54.0)   # in the hole
    assert ga.contains(p, -128.7, 54.0)       # on the hole's edge
    assert ga.contains(p, -128.9, 54.0)       # between hole and outer ring


def test_multipolygon_any_part_and_unclosed_ring():
    mp = {"type": "MultiPolygon", "coordinates": [[box(0, 0, 1, 1)], [box(5, 5, 6, 6)[:-1]]]}
    ps = ga.polygons(mp)
    assert any(ga.contains(p, 5.5, 5.5) for p in ps)
    assert not any(ga.contains(p, 3, 3) for p in ps)


@pytest.mark.parametrize("geom", [None, {}, {"type": "Point", "coordinates": [0, 0]},
                                  {"type": "Polygon", "coordinates": [[[0, 0], [1, "x"], [1, 1]]]},
                                  {"type": "Polygon", "coordinates": []},
                                  {"type": "MultiPolygon", "coordinates": "bad"},
                                  {"type": "Polygon", "coordinates": [[[0, 0], [1, float("nan")], [1, 1]]]}])
def test_unreadable_geometry_raises(geom):
    with pytest.raises(ValueError):
        ga.polygons(geom)


# --- the request ---------------------------------------------------------------

def test_one_request_with_padded_bbox_over_city_page_places_only():
    other = {"id": "yuma", "lat": 32.7, "lon": -114.6}
    terrace = {**PLACE, "id": "terrace", "lat": 54.52, "lon": -128.6}
    bb = ga.bbox_for([PLACE, terrace, other])
    assert bb == pytest.approx((-129.15, 53.55, -128.1, 55.02))
    url = ga.query_url(bb)
    assert url.startswith("https://api.weather.gc.ca/collections/weather-alerts/items?f=json&limit=500&bbox=")
    assert url.endswith("bbox=-129.1500,53.5500,-128.1000,55.0200")
    assert ga.bbox_for([other]) is None


def test_request_count_is_one_for_all_places(tmp_path):
    calls = []
    terrace = {**PLACE, "id": "terrace", "lat": 54.52, "lon": -128.6}

    def get(url):
        calls.append(url)
        return answer(feature())
    ga.shadow_run([PLACE, terrace], tmp_path, get=get, echo=lambda *a: None, clock=lambda: NOW)
    assert len(calls) == 1


@pytest.mark.parametrize("matched", [2, "missing", "3", True])
def test_partial_or_uncounted_answer_is_a_failed_check(matched):
    r = result(feature(), matched=matched)
    assert r["ok"] is False and r["problem"] == "partial_answer"
    b = ga.block(PLACE, r)
    assert b["check_verified"] is False and b["stale"] is True and b["checked_at"] is None


def test_request_failure_is_never_an_all_clear(tmp_path):
    def get(url):
        raise RuntimeError("refused")
    s = ga.shadow_run([PLACE], tmp_path, get=get, echo=lambda *a: None, clock=lambda: NOW)
    assert s["ok"] is False and s["problem"] == "request_failed"
    line = ga.read_lines(tmp_path / "kitimat" / ga.SHADOW)[-1]
    assert line["new_verified"] is False and line["new_checked_at"] is None and line["new_problem"] == "request_failed"
    refusals = (tmp_path / "refusals.jsonl").read_text()
    assert "geomet_alerts" in refusals
    for bad in (None, [], {"features": "x"}, {"numberMatched": 0}):
        b = ga.block(PLACE, {**result(), **{"ok": False, "problem": ga.answer_problem(bad), "checked_at": None}})
        assert b["check_verified"] is False and b["stale"] is True


def test_get_json_keeps_to_the_time_budget():
    t = [0.0]
    sleeps = []

    def opener(req, timeout):
        assert req.get_header("User-agent") == ga.USER_AGENT
        assert timeout <= ga.TRY_TIMEOUT_S
        t[0] += min(9, timeout)
        raise OSError("reset")

    def sleep(s):
        sleeps.append(s)
        t[0] += s
    logs = []
    with pytest.raises(RuntimeError, match="budget"):
        ga.get_json("https://example.invalid/x", deadline=ga.BUDGET_S, log=lambda k, d: logs.append(k), sleep=sleep,
                    clock=lambda: t[0], opener=opener)
    assert t[0] <= ga.BUDGET_S and logs and all(k == "network" for k in logs)


def test_a_slow_answer_is_given_up_on():
    import time
    with pytest.raises(TimeoutError):
        ga._within(lambda: time.sleep(2), 0.05)
    assert ga._within(lambda: 7, 1) == 7


# --- events --------------------------------------------------------------------

def test_inside_alert_is_an_event_in_city_page_shape(tmp_path):
    b = ga.block(PLACE, result(feature()))
    assert b["check_verified"] is True and b["stale"] is False and b["checked_at"] == ga.iso(NOW)
    (e,) = b["events"]
    for k in ("type", "priority", "colour", "description", "issued_at", "expires_at", "url", "text"):
        assert k in e
    assert (e["type"], e["description"], e["colour"]) == ("warning", "snowfall warning", "yellow")
    assert e["issued_at"] == "2026-12-19T15:00:00Z" and "unreadable" not in e


def test_outside_alert_is_not_an_event():
    b = ga.block(PLACE, result(feature(poly(box(-120, 50, -119, 51)))))
    assert b["events"] == [] and b["check_verified"] is True


def test_missing_fields_are_kept_and_flagged():
    bare = {"geometry": poly(SQUARE), "properties": {}}
    b = ga.block(PLACE, result(bare))
    assert len(b["events"]) == 1 and b["events"][0]["unreadable"] == ["alert_type", "alert_name_en"]
    assert b["check_verified"] is False and b["check_problem"] == "malformed_event" and b["stale"] is True
    # optional fields absent: still a complete check
    lean = {"geometry": poly(SQUARE), "properties": {"alert_type": "warning", "alert_name_en": "wind warning"}}
    b2 = ga.block(PLACE, result(lean))
    assert b2["check_verified"] is True and b2["events"][0]["expires_at"] is None


def test_unreadable_field_is_kept_and_flagged():
    b = ga.block(PLACE, result(feature(expiration_datetime="soon", risk_colour_en=3)))
    (e,) = b["events"]
    assert set(e["unreadable"]) == {"expiration_datetime", "risk_colour_en"}
    assert b["check_problem"] == "malformed_event"


def test_unreadable_geometry_in_same_province_makes_check_unverified():
    b = ga.block(PLACE, result(feature({"type": "Polygon", "coordinates": "?"})))
    assert b["check_verified"] is False and b["check_problem"] == "unreadable_geometry" and b["stale"]
    assert len(b["unplaced"]) == 1 and b["unplaced"][0]["description"] == "snowfall warning"
    for prov in ("british columbia", None, ...):
        b2 = ga.block(PLACE, result(feature({"type": "Polygon", "coordinates": "?"}, province=prov)))
        assert b2["check_verified"] is False
    other = ga.block(PLACE, result(feature({"type": "Polygon", "coordinates": "?"}, province="ON")))
    assert other["check_verified"] is True and other["unplaced"] == []


def test_non_object_feature_makes_check_unverified():
    b = ga.block(PLACE, result("garbage"))
    assert b["check_verified"] is False and b["check_problem"] == "unreadable_geometry"


@pytest.mark.parametrize("status", ["ended", "Cancelled", "canceled"])
def test_ended_or_cancelled_go_to_ended(status):
    b = ga.block(PLACE, result(feature(status_en=status)))
    assert b["events"] == [] and len(b["ended"]) == 1


@pytest.mark.parametrize("status", ["continued", "new", "upgraded", "something new", None, ...])
def test_unknown_or_missing_status_counts_as_in_effect(status):
    b = ga.block(PLACE, result(feature(status_en=status)))
    assert len(b["events"]) == 1 and b["ended"] == []


def test_expired_alert_is_dropped_but_unreadable_expiry_is_kept():
    b = ga.block(PLACE, result(feature(expiration_datetime="2026-12-19T17:59:00Z")))
    assert b["events"] == [] and b["ended"] == []
    b2 = ga.block(PLACE, result(feature(expiration_datetime="2026-12-19T18:00:00-07:00")))  # 01 UTC tomorrow
    assert len(b2["events"]) == 1


def test_same_alert_for_neighbouring_areas_is_one_event():
    west = feature(poly(box(-129.0, 53.5, -128.65, 54.5)), feature_name_en="West", feature_id="A")
    east = feature(poly(box(-128.65, 53.5, -128.0, 54.5)), feature_name_en="East", feature_id="B")
    other = feature(alert_name_en="wind warning", alert_code="WW")
    b = ga.block(PLACE, result(west, east, other))   # the place is on the shared edge
    assert [e["description"] for e in b["events"]] == ["snowfall warning", "wind warning"]


# --- the shadow file -----------------------------------------------------------

def saved_city_page(store, warnings, checked=True):
    sent = dt.datetime.fromtimestamp(NOW - 600, dt.timezone.utc).strftime("%Y%m%dT%H%M%S.000Z")
    saved = {"format": citypage.SAVED_FORMAT, "file": f"{sent}_MSC_CitypageWeather_s0000756_en.xml",
             "site": "s0000756", "name": "Kitimat", "issued_at": "2026-12-19T17:00:00Z",
             "warnings": warnings, "warnings_malformed": 0, "periods": []}
    _write_json(store / "kitimat" / citypage.SAVED, saved)
    if checked:
        _write_json(store / "kitimat" / citypage.CHECKED, citypage.receipt(saved, NOW - 60))


SNOW_OLD = {"type": "warning", "priority": "high", "colour": "yellow", "description": "YELLOW WARNING - SNOWFALL",
            "issued_at": "2026-12-19T15:00:00Z", "expires_at": "2026-12-20T15:00:00Z", "url": "https://weather.gc.ca/x"}


def test_name_key_matches_both_routes():
    assert ga.name_key("YELLOW WARNING - SNOWFALL") == ga.name_key("snowfall warning") == "snowfall warning"
    assert ga.name_key("SPECIAL WEATHER STATEMENT") == "special weather statement"
    assert ga.triples([SNOW_OLD]) == ga.triples(ga.block(PLACE, result(feature()))["events"])


def test_record_writes_on_difference_change_and_daily_heartbeat(tmp_path):
    saved_city_page(tmp_path, [SNOW_OLD])
    path = tmp_path / "kitimat" / ga.SHADOW
    run(tmp_path, feature())
    first = ga.read_lines(path)
    assert len(first) == 1 and first[0]["reasons"] == ["heartbeat"] and first[0]["old"] == first[0]["new"]
    assert first[0]["old_verified"] is True and first[0]["new_verified"] is True
    run(tmp_path, feature())                      # same sets, same day: nothing
    assert len(ga.read_lines(path)) == 1
    run(tmp_path)                                 # new route lost it: differ and changed
    assert ga.read_lines(path)[-1]["reasons"] == ["differ", "changed"]
    run(tmp_path)                                 # still differ
    assert ga.read_lines(path)[-1]["reasons"] == ["differ"]
    assert len(ga.read_lines(path)) == 3


def test_file_is_capped_oldest_out(tmp_path):
    path = tmp_path / "kitimat" / ga.SHADOW
    old = [{"time": "2026-12-18T00:00:00Z", "n": i, "old": [], "new": []} for i in range(ga.SHADOW_MAX_LINES)]
    ga.write_lines(path, old)
    run(tmp_path, feature())
    lines = ga.read_lines(path)
    assert len(lines) == ga.SHADOW_MAX_LINES and lines[0]["n"] == 1 and lines[-1]["time"] == ga.iso(NOW)
    assert not path.with_suffix(".jsonl.tmp").exists()


def test_one_place_failing_does_not_stop_the_others(tmp_path, monkeypatch):
    terrace = {**PLACE, "id": "terrace"}
    real = ga.record

    def flaky(store, place, *a):
        if place["id"] == "kitimat":
            raise OSError("disk")
        return real(store, place, *a)
    monkeypatch.setattr(ga, "record", flaky)
    s = run(tmp_path, feature(), places=(PLACE, terrace))
    assert s["failed"] and (tmp_path / "terrace" / ga.SHADOW).exists()


def test_shadow_failure_never_fails_obs(tmp_path, monkeypatch, capsys):
    from scripts import obs as obs_script
    monkeypatch.setattr(obs_script, "STORE", tmp_path)
    monkeypatch.setattr(obs_script.catalogue_places, "selected", lambda req: [PLACE])
    monkeypatch.setattr(obs_script.citypage, "fetch", lambda *a, **kw: None)
    monkeypatch.setattr(ga, "shadow_run", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(sys, "argv", ["obs.py", "--alerts-only"])
    assert obs_script.main() == 0
    assert "skipped (boom)" in capsys.readouterr().out


def test_obs_runs_shadow_after_city_pages(tmp_path, monkeypatch):
    from scripts import obs as obs_script
    order = []
    monkeypatch.setattr(obs_script, "STORE", tmp_path)
    monkeypatch.setattr(obs_script.catalogue_places, "selected", lambda req: [PLACE])
    monkeypatch.setattr(obs_script.citypage, "fetch", lambda *a, **kw: order.append("city") or None)
    monkeypatch.setattr(ga, "shadow_run", lambda places, store: order.append("shadow") or
                        {"ok": True, "problem": None, "places": 1, "lines": 0, "failed": []})
    monkeypatch.setattr(sys, "argv", ["obs.py", "--alerts-only"])
    assert obs_script.main() == 0 and order == ["city", "shadow"]


def test_published_place_file_is_byte_identical_with_shadow_on(tmp_path):
    import test_publish as tp
    from wxc import publish as pb
    place = {**tp.PLACE, "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
    store = tp.make_store(tmp_path / "a")
    twin = tmp_path / "b"
    shutil.copytree(store, twin)
    s = ga.shadow_run([place], store, get=lambda u: answer(feature()), echo=lambda *a: None, clock=lambda: tp.NOW)
    assert s["lines"] == 1 and (store / place["id"] / ga.SHADOW).exists()
    pb.publish(place, tp.CFG, store, tmp_path / "out_a", now=tp.NOW, echo=lambda *a: None)
    pb.publish(place, tp.CFG, twin, tmp_path / "out_b", now=tp.NOW, echo=lambda *a: None)
    name = f"{place['id']}.json"
    assert (tmp_path / "out_a" / name).read_bytes() == (tmp_path / "out_b" / name).read_bytes()


def test_merge_shadow_keeps_both_sides_in_time_order():
    a = '{"time":"2026-12-19T10:00:00Z","x":1}\n{"time":"2026-12-19T12:00:00Z","x":3}\n'
    b = '{"time":"2026-12-19T10:00:00Z","x":1}\n{"time":"2026-12-19T11:00:00Z","x":2}\n'
    merged = [json.loads(x)["x"] for x in ga.merge_shadow(a, b).splitlines()]
    assert merged == [1, 2, 3]


# --- the comparison report -----------------------------------------------------

def line(t, old, new, verified=True):
    return {"time": t, "old": old, "new": new, "new_verified": verified,
            "new_checked_at": t if verified else None, "new_problem": None if verified else "request_failed"}


def test_compare_counts_matches_misses_and_first_seen():
    snow, wind, fog = ["warning", "snowfall warning", "yellow"], ["warning", "wind warning", "yellow"], \
        ["advisory", "fog advisory", "yellow"]
    s = alerts_compare.analyse([
        line("2026-12-19T10:00:00Z", [], []),
        line("2026-12-19T10:30:00Z", [snow], []),              # old first
        line("2026-12-19T10:35:00Z", [snow], [snow]),          # new 5 min later
        line("2026-12-19T11:00:00Z", [snow, wind], [snow]),    # wind only old
        line("2026-12-19T11:30:00Z", [snow, wind], [snow]),
        line("2026-12-19T12:00:00Z", [snow], [snow, fog]),     # fog only new
        line("2026-12-19T12:30:00Z", [], []),
    ])
    assert s["checks"] == 7 and s["agreements"] == 3
    assert (s["events"], s["matched"], s["only_old"], s["only_new"]) == (3, 1, 1, 1)
    assert s["first_seen_diff_min"] == [5.0]
    assert s["max_miss_min"] == 60.0 and s["misses_over_limit"] == 1 and s["verified_misses"] == 2


def test_compare_main_prints_rule_not_passed(tmp_path, capsys):
    ga.write_lines(tmp_path / "kitimat" / ga.SHADOW, [line("2026-12-19T10:00:00Z", [], [])])
    assert alerts_compare.main(["--store", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "kitimat: checks 1" in out and "not passed, nothing switches" in out
