"""The live sky word end to end, offline: nightly records, publish, habit.json, trial and switch-back."""
import datetime as dt
import json
import sys
import urllib.parse
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "scripts", ROOT / "tests"):
    sys.path.insert(0, str(p))

import publish as publish_script  # noqa: E402
import sky_nightly as sn  # noqa: E402
import sky_trial as trial  # noqa: E402
import test_publish as tp  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import sky  # noqa: E402
from wxc import sky_habit as sh  # noqa: E402
from wxc import sky_store  # noqa: E402
from wxc.nowcast import hour_key  # noqa: E402

MODELS = [f"m{j}" for j in range(9)]
CONFIG = ROOT / "config"


# --- publish ---------------------------------------------------------------------------

def _sources(issue, cloud_by_lead, precip_by_lead=None):
    srcs = {m: {"temp": {}, "precip": {}, "snowfall": {}, "cloud": {}, "wind": {}, "wind_dir": {}, "rh": {}}
            for m in MODELS}
    for lead in range(1, 6):
        day = issue + dt.timedelta(days=lead)
        start = dt.datetime.combine(day, dt.time(0)) - dt.timedelta(hours=hr.CLIMATE_DAY_OFFSET_H)
        for h in range(28):
            k = hr.hour_key(start + dt.timedelta(hours=h))
            for i, m in enumerate(MODELS):
                srcs[m]["temp"][k] = 5.0
                srcs[m]["precip"][k] = (precip_by_lead or {}).get(lead, 0.0)
                srcs[m]["snowfall"][k] = 0.0
                srcs[m]["cloud"][k] = cloud_by_lead.get(lead, 90.0)
    return srcs


def _doc(sky_in, srcs, k=None):
    store = tp.make_store(Path(sky_in.pop("_tmp")))
    scores_ = json.loads((store / tp.PLACE["id"] / "scores.json").read_text())
    pulls = pb.load_pulls(store, tp.PLACE["id"], tp.CFG["deterministic_pool"])
    place = {**tp.PLACE, "sky_breaks_k": k or {"1": 2, "2": 2, "3": 2}}
    cfg = {**tp.CFG, "deterministic_pool": MODELS}
    inputs = {"sources": srcs}
    if sky_in is not None:
        inputs["sky_habit"] = sky_in
    doc = pb.build(place, cfg, scores_, pulls, None, tp.NOW, hourly_inputs=inputs)
    tp.validate(doc, tp.strict(tp.SCHEMA))
    return doc


def _fixes(b):
    return {L: {m: {"b": b, "n_local": 30, "n_others": 90} for m in MODELS} for L in sh.LEADS}


def test_dry_days_1_to_3_take_the_live_word_and_days_4_on_do_not(tmp_path):
    issue = pb.issue_date_at(tp.NOW)
    srcs = _sources(issue, {1: 90.0, 2: 90.0, 3: 90.0, 4: 90.0})
    shadow = []
    doc = _doc({"_tmp": tmp_path, "method": sh.METHOD, "fixes": _fixes(40.0), "shadow": shadow}, srcs)
    # 90 - 40 = 50: partly on days 1 to 3, shipped cloudy kept on day 4 and later
    assert [d["condition"] for d in doc["days"][:5]] == ["partly", "partly", "partly", "cloudy", "cloudy"]
    assert doc["verification"]["sky_method"] == "equal-habit-v1"
    assert "days.condition" in doc["verification"]["unverified"]   # still beta
    assert [r["shipped"]["condition"] for r in shadow] == ["cloudy"] * 3
    assert [r["published"]["condition"] for r in shadow] == ["partly"] * 3
    assert all(r["dry"] and r["habit"]["models"] == 9 for r in shadow)


@pytest.mark.parametrize("cls", ["rain", "snow", "mixed", None])
def test_wet_day_keeps_its_shipped_word(cls):
    issue = pb.issue_date_at(tp.NOW)
    srcs = _sources(issue, {2: 90.0})
    day = issue + dt.timedelta(days=2)
    d = {"day": 2, "date": day.isoformat(), "condition": cls}
    shadow = []
    pb._sky_word(d, day, srcs, MODELS, 2, tp.PLACE["lat"], tp.PLACE["lon"], _fixes(40.0), sh.METHOD, shadow)
    assert d == {"day": 2, "date": day.isoformat(), "condition": cls}
    assert shadow[0]["dry"] is False and shadow[0]["habit"] is None
    d = {"day": 2, "date": day.isoformat(), "condition": "cloudy"}
    pb._sky_word(d, day, srcs, MODELS, 2, tp.PLACE["lat"], tp.PLACE["lon"], _fixes(40.0), sh.METHOD, shadow)
    assert d["condition"] == "partly"


def test_no_habit_fix_or_switched_back_keeps_the_shipped_word(tmp_path):
    issue = pb.issue_date_at(tp.NOW)
    srcs = _sources(issue, {1: 90.0, 2: 90.0, 3: 90.0})
    few = {L: {m: {"b": 40.0} for m in MODELS[:4]} for L in sh.LEADS}   # 4 models: too few
    doc = _doc({"_tmp": tmp_path / "a", "method": sh.METHOD, "fixes": few, "shadow": []}, srcs)
    assert [d["condition"] for d in doc["days"][:3]] == ["cloudy"] * 3
    assert doc["verification"]["sky_method"] == "equal-habit-v1"
    doc = _doc({"_tmp": tmp_path / "b", "method": sh.SHIPPED, "fixes": _fixes(40.0), "shadow": []}, srcs)
    assert [d["condition"] for d in doc["days"][:3]] == ["cloudy"] * 3
    assert doc["verification"]["sky_method"] == "shipped"


def test_live_word_sets_and_clears_sky_breaks(tmp_path):
    issue = pb.issue_date_at(tp.NOW)
    # shipped: partly (all 60), no breaks; live: 60 + 20 = 80 cloudy, 9 models <= 70 -> breaks
    srcs = _sources(issue, {1: 60.0, 2: 60.0, 3: 60.0})
    doc = _doc({"_tmp": tmp_path / "a", "method": sh.METHOD, "fixes": _fixes(-20.0), "shadow": []}, srcs)
    assert all(d["condition"] == "cloudy" and d["sky_breaks"] is True for d in doc["days"][:3])
    # shipped: cloudy (all 65 <= 70) with breaks; live: 65 - 40 = 25 clear, no sky_breaks key
    srcs = _sources(issue, {1: 75.0, 2: 75.0, 3: 75.0})
    for m in MODELS[:3]:
        for k in list(srcs[m]["cloud"]):
            srcs[m]["cloud"][k] = 65.0
    doc = _doc({"_tmp": tmp_path / "b", "method": sh.METHOD, "fixes": _fixes(50.0), "shadow": []}, srcs)
    assert all(d["condition"] == "clear" and "sky_breaks" not in d for d in doc["days"][:3])


def test_documents_without_store_inputs_are_unchanged(tmp_path):
    issue = pb.issue_date_at(tp.NOW)
    srcs = _sources(issue, {1: 90.0})
    store = tp.make_store(tmp_path)
    scores_ = json.loads((store / tp.PLACE["id"] / "scores.json").read_text())
    pulls = pb.load_pulls(store, tp.PLACE["id"], tp.CFG["deterministic_pool"])
    doc = pb.build({**tp.PLACE, "sky_breaks_k": {"1": 2, "2": 2, "3": 2}}, {**tp.CFG, "deterministic_pool": MODELS},
                   scores_, pulls, None, tp.NOW, hourly_inputs={"sources": srcs})
    assert "sky_method" not in doc["verification"] and doc["days"][0]["condition"] == "cloudy"


def test_publish_reads_the_store_writes_latest_and_follows_the_trial_state(tmp_path):
    store = tp.make_store(tmp_path)
    out = tmp_path / "public"
    doc = pb.publish(tp.PLACE, tp.CFG, store, out, now=tp.NOW, echo=lambda *a: None)
    assert doc["verification"]["sky_method"] == "equal-habit-v1"
    latest = json.loads((store / tp.PLACE["id"] / "sky" / "latest.json").read_text())
    assert latest["issued_at"] == doc["issued_at"] and [r["day"] for r in latest["days"]] == [1, 2, 3]
    (store / "sky").mkdir()
    (store / "sky" / "trial.json").write_text(json.dumps({"state": "switched_back"}))
    doc = pb.publish(tp.PLACE, tp.CFG, store, out, now=tp.NOW, echo=lambda *a: None)
    assert doc["verification"]["sky_method"] == "shipped"
    jsonschema.validate(doc, tp.strict(tp.SCHEMA))


# --- habit fixes from the store and habit.json ---------------------------------------------

def _write_store(store, issue, bias_by_place, days=30, models=MODELS):
    for pid, bias in bias_by_place.items():
        mrows, trows = [], []
        for k in range(1, days + 1):
            d = (issue - dt.timedelta(days=k)).isoformat()
            mrows.append({"date": d, "lead": {str(L): {m: 50.0 + bias for m in models} for L in sh.LEADS}})
            trows.append({"date": d, "source": "goes", "cloud": 50.0, "word": "partly"})
        sky_store.write_jsonl(store / pid / "sky" / "models.jsonl", mrows)
        sky_store.write_jsonl(store / pid / "sky" / "truth.jsonl", trows)


def test_fixes_for_a_starting_place_and_a_searched_place(tmp_path):
    issue = dt.date(2026, 12, 12)
    _write_store(tmp_path, issue, {"kitimat": 20.0, "terrace": 0.0, "lakelse-lake": 0.0, "mk-bay-marina": 0.0})
    fx = sky_store.fixes_for(tmp_path, "kitimat", issue)
    assert fx[1]["m0"]["b"] == pytest.approx((30 * 20 + 10 * 0) / 40)
    assert fx[1]["m0"]["n_others"] == 90
    s = sky_store.fixes_for(tmp_path, "somewhere", issue)
    assert s[2]["m0"]["b"] == pytest.approx(5.0) and s[2]["m0"]["n_local"] == 0


def test_habit_json(tmp_path):
    issue = dt.date(2026, 12, 12)
    _write_store(tmp_path / "store", issue, {p: 8.0 for p in sh.FOUR})
    now = int(dt.datetime(2026, 12, 12, 14, tzinfo=dt.timezone.utc).timestamp())
    publish_script.write_sky_habit(tmp_path / "store", tmp_path / "public", now=now)
    doc = json.loads((tmp_path / "public" / "sky" / "habit.json").read_text())
    assert doc["method"] == "equal-habit-v1" and doc["in_force"] == "equal-habit-v1"
    assert doc["issue_date"] == "2026-12-12" and doc["places"] == list(sh.FOUR)
    assert set(doc["leads"]) == {"1", "2", "3"}
    assert doc["leads"]["1"]["m3"] == {"b": 8.0, "days": 120}
    text = (tmp_path / "public" / "sky" / "habit.json").read_text()
    assert str(tmp_path) not in text and "http" not in text


def test_habit_json_is_not_committed():
    assert "public/sky/" in (ROOT / ".gitignore").read_text().splitlines()


# --- nightly: models.jsonl, backfill, issued with the shipped word ------------------------

def _fake_previous_runs(calls, cloud=70.0):
    def fetch(url):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        calls.append(q)
        start = dt.datetime.fromisoformat(q["start_date"][0])
        end = dt.datetime.fromisoformat(q["end_date"][0]) + dt.timedelta(hours=23)
        times = []
        t = start
        while t <= end:
            times.append(t.strftime("%Y-%m-%dT%H:%M"))
            t += dt.timedelta(hours=1)
        h = {"time": times}
        for v in q["hourly"][0].split(","):
            L = int(v[-1])
            h[v] = [cloud + L for _ in times]
        return {"hourly": h}
    return fetch


def test_nightly_saves_models_for_the_four_places(tmp_path, capsys):
    calls = []
    day = dt.date(2026, 12, 10)
    res = sn.save_models(day, config_dir=CONFIG, store_dir=tmp_path, fetch_json=_fake_previous_runs(calls))
    pool = json.loads((CONFIG / "sources.json").read_text())["deterministic_pool"]
    assert res["calls"] == 4 * len(pool) == 36 and res["weight"] == 36.0
    q = calls[0]
    assert q["hourly"] == ["cloud_cover_previous_day1,cloud_cover_previous_day2,cloud_cover_previous_day3"]
    assert (q["start_date"], q["end_date"]) == (["2026-12-10"], ["2026-12-11"])
    for pid in sh.FOUR:
        rows = sky_store.read_jsonl(tmp_path / pid / "sky" / "models.jsonl")
        assert [r["date"] for r in rows] == ["2026-12-10"]
        assert rows[0]["lead"]["2"][pool[0]] == 72.0 and len(rows[0]["lead"]["3"]) == len(pool)
    # a rerun asks only for what is missing; a model failing keeps the earlier value (upsert by date)
    assert sn.save_models(day, config_dir=CONFIG, store_dir=tmp_path, fetch_json=_fake_previous_runs([]))["calls"] == 0
    path = tmp_path / "kitimat" / "sky" / "models.jsonl"
    row = sky_store.read_jsonl(path)[0]
    del row["lead"]["3"]["gfs_seamless"]
    sky_store.write_jsonl(path, [row])

    def flaky(url):
        if "models=ecmwf_ifs&" in url:
            raise ConnectionError("down")
        return _fake_previous_runs([], cloud=10.0)(url)
    assert sn.save_models(day, config_dir=CONFIG, store_dir=tmp_path, fetch_json=flaky)["calls"] == 1
    rows = sky_store.read_jsonl(path)
    assert rows[0]["lead"]["1"]["ecmwf_ifs"] == 71.0 and rows[0]["lead"]["1"]["gfs_seamless"] == 11.0
    assert rows[0]["lead"]["3"]["gfs_seamless"] == 13.0
    row = sky_store.read_jsonl(path)[0]
    del row["lead"]["1"]["ecmwf_ifs"]
    sky_store.write_jsonl(path, [row])
    res = sn.save_models(day, config_dir=CONFIG, store_dir=tmp_path, fetch_json=flaky)
    assert res["failed"] == ["kitimat/ecmwf_ifs"] and "ecmwf_ifs" in sky_store.read_jsonl(path)[0]["lead"]["2"]
    assert "36 Open-Meteo calls" in capsys.readouterr().out


def test_previous_runs_hours_become_daylit_cloud():
    day = dt.date(2026, 6, 21)
    lat, lon = 54.0536, -128.6336
    keys = [hour_key(t) for t in sky.local_day_times(lat, lon, day, 5.0)]
    hourly = {"time": [k.replace(":00", ":00") for k in keys],
              "cloud_cover_previous_day1": [40.0] * len(keys),
              "cloud_cover_previous_day2": [None] * len(keys)}
    got = sn.daylit_by_lead(sn.lead_series(hourly), lat, lon, day)
    assert got == {"1": 40.0}


def _cache(tmp_path, pid, model, last_day, value=33.0):
    start = dt.datetime(2026, 10, 1)
    end = dt.datetime.combine(last_day, dt.time(23))
    times, t = [], start
    while t <= end:
        times.append(t.strftime("%Y-%m-%dT%H:%M"))
        t += dt.timedelta(hours=1)
    h = {"time": times, **{f"cloud_cover_previous_day{L}": [value] * len(times) for L in sh.LEADS}}
    p = tmp_path / "cache" / "om" / f"{pid}__{model}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"hourly": h}))


def test_backfill_uses_the_cache_then_fetches_only_the_missing_days(tmp_path, capsys):
    pool = json.loads((CONFIG / "sources.json").read_text())["deterministic_pool"]
    today = dt.date(2026, 12, 12)
    for pid in sh.FOUR:
        for m in pool:
            _cache(tmp_path, pid, m, dt.date(2026, 12, 8))   # covers PST days to 7 Dec
    calls = []

    def no_goes(*a, **k):
        raise AssertionError("no GOES reads expected in this test")
    # truth already known for every day: no GOES reads
    store = tmp_path / "store"
    for pid in sh.FOUR:
        sky_store.write_jsonl(store / pid / "sky" / "truth.jsonl",
                              [{"date": (today - dt.timedelta(days=k)).isoformat(), "source": "goes", "cloud": 50.0}
                               for k in range(1, 61)])
    sn.backfill(60, today=today, config_dir=CONFIG, store_dir=store, cache=tmp_path / "cache",
                fetch_json=_fake_previous_runs(calls), read_hour_fn=no_goes)
    assert len(calls) == 36
    assert all((q["start_date"], q["end_date"]) == (["2026-12-08"], ["2026-12-12"]) for q in calls)
    rows = sky_store.read_jsonl(store / "terrace" / "sky" / "models.jsonl")
    assert len(rows) == 60 and rows[0]["date"] == "2026-10-13" and rows[-1]["date"] == "2026-12-11"
    by = {r["date"]: r for r in rows}
    assert by["2026-12-07"]["lead"]["1"][pool[0]] == 33.0   # from the cache
    assert by["2026-12-08"]["lead"]["1"][pool[0]] == 71.0   # fetched
    out = capsys.readouterr().out
    assert "36 Open-Meteo calls, 36.0 weighted" in out


def test_backfill_truth_from_the_cache_and_live_scans(tmp_path, monkeypatch):
    today = dt.date(2026, 6, 24)
    lat, lon = 54.0536, -128.6336
    acm = {p: {} for p in sh.FOUR}
    for d in (dt.date(2026, 6, 21), dt.date(2026, 6, 22)):
        for t in sky.local_day_times(lat, lon, d, 5.0):
            for p in sh.FOUR:
                acm[p][hour_key(t)] = 10.0
    monkeypatch.setattr(sn, "cache_goes", lambda cache=None: (acm, {}, dt.date(2026, 6, 22)))
    read = []

    def fake_read_hour(d, hour, pts, need_acm=True):
        read.append((d, hour))
        return {"time": f"{d.isoformat()}T{hour:02d}:00",
                "ACM": {p["id"]: {"pct": 95.0, "n": 20, "of": 25} for p in pts}}
    store = tmp_path / "store"
    sn.backfill(3, today=today, config_dir=CONFIG, store_dir=store, cache=tmp_path / "nocache",
                fetch_json=_fake_previous_runs([]), read_hour_fn=fake_read_hour)
    rows = sky_store.read_jsonl(store / "kitimat" / "sky" / "truth.jsonl")
    assert [(r["date"], r["word"]) for r in rows] == [("2026-06-21", "sunny"), ("2026-06-22", "sunny"),
                                                      ("2026-06-23", "cloudy")]
    assert {d for d, _ in read} == {dt.date(2026, 6, 23), dt.date(2026, 6, 24)}


def test_issued_rows_keep_the_shipped_word_of_the_same_publish(tmp_path):
    pub, store = tmp_path / "public", tmp_path / "store"
    pub.mkdir()
    doc = {"issued_at": "2026-12-12T02:00:00Z", "issue_date": "2026-12-11",
           "days": [{"day": 1, "date": "2026-12-12", "condition": "partly"},
                    {"day": 2, "date": "2026-12-13", "condition": "rain"},
                    {"day": 3, "date": "2026-12-14", "condition": "cloudy", "sky_breaks": True}]}
    (pub / "kitimat.json").write_text(json.dumps(doc))
    latest = {"issued_at": "2026-12-12T02:00:00Z", "issue_date": "2026-12-11", "sky_method": sh.METHOD,
              "days": [{"day": 1, "date": "2026-12-12", "dry": True, "habit": {"condition": "partly"},
                        "published": {"condition": "partly", "sky_breaks": False},
                        "shipped": {"condition": "cloudy", "sky_breaks": False}},
                       {"day": 2, "date": "2026-12-13", "dry": False, "habit": None,
                        "published": {"condition": "rain", "sky_breaks": False},
                        "shipped": {"condition": "rain", "sky_breaks": False}},
                       {"day": 3, "date": "2026-12-14", "dry": True, "habit": {"condition": "cloudy"},
                        "published": {"condition": "cloudy", "sky_breaks": True},
                        "shipped": {"condition": "partly", "sky_breaks": False}}]}
    (store / "kitimat" / "sky").mkdir(parents=True)
    (store / "kitimat" / "sky" / "latest.json").write_text(json.dumps(latest))
    assert sn._record_issued(pub, store, "kitimat") == 3
    rows = sky_store.read_jsonl(store / "kitimat" / "sky" / "issued.jsonl")
    assert rows[0] == {"issue_date": "2026-12-11", "date": "2026-12-12", "lead": 1, "condition": "partly",
                       "sky_breaks": False, "sky_method": sh.METHOD, "dry": True, "habit_word": True,
                       "shipped_condition": "cloudy", "shipped_sky_breaks": False}
    assert rows[1]["dry"] is False and rows[2]["shipped_condition"] == "partly"
    # a latest.json from another publish is not used
    latest["issued_at"] = "2026-12-12T01:00:00Z"
    (store / "kitimat" / "sky" / "latest.json").write_text(json.dumps(latest))
    (store / "kitimat" / "sky" / "issued.jsonl").unlink()
    sn._record_issued(pub, store, "kitimat")
    assert "shipped_condition" not in sky_store.read_jsonl(store / "kitimat" / "sky" / "issued.jsonl")[0]


# --- the trial -------------------------------------------------------------------------

def _trial_store(store, n_days, pub_right, shp_right, start=dt.date(2027, 1, 1), skip=()):
    """One dry lead-1 word per place and day; pub_right(k) / shp_right(k) say if each is right."""
    for pid in sh.FOUR:
        issued, truth = [], []
        for k in range(n_days):
            d = start + dt.timedelta(days=k)
            if k in skip:
                continue
            truth.append({"date": d.isoformat(), "source": "goes", "word": "partly"})
            issued.append({"issue_date": (d - dt.timedelta(days=1)).isoformat(), "date": d.isoformat(), "lead": 1,
                           "condition": "partly" if pub_right(k) else "cloudy", "sky_breaks": False,
                           "sky_method": sh.METHOD, "dry": True, "habit_word": True,
                           "shipped_condition": "partly" if shp_right(k) else "clear",
                           "shipped_sky_breaks": False})
        sky_store.write_jsonl(store / pid / "sky" / "issued.jsonl", issued)
        sky_store.write_jsonl(store / pid / "sky" / "truth.jsonl", truth)


def test_trial_running_before_30_days_no_interval(tmp_path, capsys):
    _trial_store(tmp_path, 10, lambda k: True, lambda k: k % 2 == 0)
    res = trial.run(tmp_path, now=0)
    assert res["state"] == "running" and res["days"] == 10 and res["words"] == 40
    assert res["published"] == 1.0 and res["shipped"] == 0.5 and res["interval95"] is None
    assert json.loads((tmp_path / "sky" / "trial.json").read_text())["state"] == "running"
    line = capsys.readouterr().out.strip()
    assert line.startswith("Sky trial (equal-habit-v1): 10 of 60 days scored (40 words)") and "\n" not in line


def test_trial_switches_back_early_when_the_whole_interval_is_below_0(tmp_path):
    _trial_store(tmp_path, 35, lambda k: k % 4 == 0, lambda k: True)
    res = trial.run(tmp_path, now=0)
    assert res["early_check"]["days"] == 30 and res["early_check"]["interval95"][1] < 0
    assert res["state"] == "switched_back"
    assert sky_store.method_in_force(tmp_path) == sh.SHIPPED
    # final: later nights do not change it, even if the numbers would
    _trial_store(tmp_path, 70, lambda k: True, lambda k: False)
    assert trial.run(tmp_path, now=1)["state"] == "switched_back"


def test_trial_no_early_switch_when_the_interval_crosses_0(tmp_path):
    _trial_store(tmp_path, 40, lambda k: k % 7 != 0 or k < 20, lambda k: k % 7 != 1)
    res = trial.run(tmp_path, now=0)
    assert res["early_check"]["switched_back"] is False and res["state"] == "running"


@pytest.mark.parametrize("pub_better,expected", [(True, "kept"), (False, "switched_back"), (None, "kept")])
def test_trial_verdict_at_60_days_uses_the_first_60(tmp_path, pub_better, expected):
    if pub_better is None:   # equal: difference 0 is kept
        _trial_store(tmp_path, 75, lambda k: k % 3 == 0, lambda k: k % 3 == 0)
    elif pub_better:
        _trial_store(tmp_path, 75, lambda k: k % 3 != 0, lambda k: k % 3 == 0)
    else:   # slightly worse, not enough for the early rule; days after 60 would flip it but do not count
        _trial_store(tmp_path, 75, lambda k: (k % 10 != 0) if k < 60 else True,
                     lambda k: (k % 15 != 0) if k < 60 else False)
    res = trial.run(tmp_path, now=0)
    assert res["days"] == 60 and res["state"] == expected
    if expected == "switched_back":
        assert res["difference"] < 0 and res["early_check"]["switched_back"] is False


def test_trial_skips_missing_nights_and_wet_or_pre_trial_rows(tmp_path):
    _trial_store(tmp_path, 12, lambda k: True, lambda k: True, skip={3, 4})
    path = tmp_path / "kitimat" / "sky" / "issued.jsonl"
    rows = sky_store.read_jsonl(path)
    rows.append({**rows[0], "issue_date": "2026-12-20", "date": "2026-12-21",
                 "habit_word": False})                                                    # before the first live day
    tpath = tmp_path / "kitimat" / "sky" / "truth.jsonl"
    sky_store.write_jsonl(tpath, sky_store.read_jsonl(tpath) + [{"date": "2026-12-21", "source": "goes",
                                                                 "word": "partly"}])
    rows.append({**rows[1], "date": rows[1]["date"], "lead": 2, "dry": False,
                 "issue_date": "2027-01-01"})                                             # wet day
    rows.append({**rows[2], "lead": 3, "issue_date": "2026-12-31", "sky_method": "shipped"})  # not the live rule
    sky_store.write_jsonl(path, rows)
    res = trial.run(tmp_path, now=0)
    assert res["days"] == 10 and res["words"] == 40 and res["first_live_day"] == "2026-12-31"


def test_trial_with_no_live_rows_is_running_with_nothing_scored(tmp_path):
    res = trial.run(tmp_path, now=0)
    assert res["state"] == "running" and res["days"] == 0 and res["first_live_day"] is None
    assert sky_store.method_in_force(tmp_path) == sh.METHOD


def test_nightly_script_runs_the_trial_after_sky_nightly():
    text = (ROOT / "backend" / "ci" / "nightly.sh").read_text()
    assert text.index("sky_nightly.py >>") < text.index("sky_trial.py >>") < text.index("save_data.sh")


def test_nightly_run_saves_truth_and_models_for_the_four_places(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)   # only Kitimat is live; the four still get records
    calls, reads = [], []

    def fake_read_hour(d, hour, pts, need_acm=True):
        reads.append(sorted(p["id"] for p in pts))
        return {"time": f"{d.isoformat()}T{hour:02d}:00",
                "ACM": {p["id"]: {"pct": 20.0, "n": 20, "of": 25} for p in pts}}
    day = dt.date(2026, 12, 10)
    rc = sn.run(day=day, config_dir=CONFIG, store_dir=tmp_path / "store", public_dir=tmp_path / "public",
                read_hour_fn=fake_read_hour, fetch_eccc_fn=lambda d: [], fetch_json_fn=_fake_previous_runs(calls))
    assert rc == 0 and len(calls) == 36
    assert reads and all(r == sorted(sh.FOUR) for r in reads)
    for pid in sh.FOUR:
        assert sky_store.read_jsonl(tmp_path / "store" / pid / "sky" / "truth.jsonl")[0]["word"] == "sunny"
        assert len(sky_store.read_jsonl(tmp_path / "store" / pid / "sky" / "models.jsonl")) == 1
