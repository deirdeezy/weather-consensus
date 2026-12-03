"""Data-loss and stale-data guards (to-do #57, outside review 2, findings 4 to 7).

1. A refused, empty, truncated or malformed download never replaces the last
   good saved copy (Open-Meteo pulls, the nightly downloads, ECCC SWOB, BC air).
2. The issue ledger gets a line only when every place file of the run published.
3. No false freshness: a re-fetch of the same model run does not move
   fresh_data_at, and an older station reading does not replace a newer one.
4. Scores are promoted only when days 1 to 14 are complete (highs, lows and
   precipitation), and the five score files are replaced together or not at all.
No network: every download is a fake.
"""
import copy
import datetime as dt
import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import bcair, obs, swob_archive  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc import score as sc  # noqa: E402
import publish as publish_script  # noqa: E402
import test_last_good_scores as lg  # noqa: E402
import test_nowblend as tn  # noqa: E402
import test_obs as to  # noqa: E402
import test_publish as tp  # noqa: E402
import test_refresh as tr  # noqa: E402


def quiet(*a, **k):
    pass


@pytest.fixture(autouse=True)
def no_pacing(monkeypatch):
    """As tests/test_last_good_scores.py: no pacing sleeps, a fixed 'today'."""
    monkeypatch.setattr(sc.hz, "PACE_S", 0)
    monkeypatch.setattr(sc.om, "echo", lambda *a: None)
    monkeypatch.setattr(sc.hz, "utc_today", lambda: lg.D2)


def refusals(store: Path) -> list[dict]:
    p = store / "refusals.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def snapshot(folder: Path) -> dict:
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()
            and p.name != "refusals.jsonl"}


# --- 1. downloads are checked before they replace anything -------------------------

def good_forecast(model: str, k: int = 0) -> dict:
    times = [f"2026-12-03T{h:02d}:00" for h in range(24)]
    return {"hourly": {"time": times, "temperature_2m": [1.0 + k + h / 10 for h in range(24)],
                       "precipitation": [0.0] * 24, "model": model}}


class Serving(tr.FakeAPI):
    """FakeAPI whose forecast answers come from `answer(model)`."""

    def __init__(self, meta, answer):
        super().__init__(meta)
        self.answer = answer

    def __call__(self, url, tries=8, log=print):
        if "/static/meta.json" in url or "start_hour=" in url:
            return super().__call__(url, tries, log)
        model = url.split("models=")[1].split("&")[0]
        self.pulls.append(model)
        return copy.deepcopy(self.answer(model))


@pytest.mark.parametrize("bad", [
    {},                                                         # empty object
    {"hourly": {"time": []}},                                   # empty hourly block
    {"hourly": {"time": ["2026-12-03T00:00", "2026-12-03T01:00"], "temperature_2m": [1.0]}},  # truncated
    {"hourly": {"time": ["2026-12-03T00:00"], "precipitation": [0.0]}},  # no temperature
    {"hourly": {"time": ["2026-12-03T00:00"], "temperature_2m": [None]}},  # no values
    ["not", "an", "object"],
])
def test_malformed_open_meteo_pull_never_replaces_the_saved_one(tmp_path, bad):
    api = Serving(tr.all_meta(), lambda m: good_forecast(m))
    tr.run(tmp_path, api)
    state = json.loads((tmp_path / "kitimat" / "state.json").read_text())
    before = snapshot(tmp_path / "kitimat")

    api.meta["ecmwf_ifs"] = tr.meta(tr.RUN + 6 * 3600, tr.NOW + 3600)
    api.answer = lambda m: bad
    r = tr.run(tmp_path, api, now=tr.NOW + 2 * 3600)
    assert r["failed"] == ["ecmwf_ifs"] and r["pulled"] == []
    assert snapshot(tmp_path / "kitimat") == before  # no new file, state.json untouched
    assert json.loads((tmp_path / "kitimat" / "state.json").read_text()) == state
    assert [x["kind"] for x in refusals(tmp_path)] == ["malformed"]

    # the run is asked for again next hour, and a good answer is taken
    api.answer = lambda m: good_forecast(m, 5)
    r = tr.run(tmp_path, api, now=tr.NOW + 3 * 3600)
    assert r["pulled"] == ["ecmwf_ifs"]


def test_nightly_keeps_the_saved_previous_runs_when_the_answer_is_malformed(tmp_path):
    store = tmp_path / "store"
    lg.nightly(store, lg.D1, lg.at(lg.D1, 9, 52))
    path = store / "kitimat" / "history" / f"prev_{lg.POOL[0]}.json"
    saved = path.read_bytes()

    def get(url, tries=8, log=print):
        if "previous-runs" in url and f"models={lg.POOL[0]}" in url:
            return {"hourly": {"time": []}}
        return lg.good_get(url)
    s = lg.nightly(store, lg.D2, lg.at(lg.D2, 9, 52), get=get)["scores"]
    assert path.read_bytes() == saved
    assert [(x["download"], x["source"], x["why"]) for x in s["downloads_stale"]] == \
        [("previous_runs", lg.POOL[0], "error")]
    assert s["downloads_stale"][0]["used"].startswith("saved copy from")


def test_nightly_keeps_the_saved_station_data_when_the_answer_is_empty(tmp_path):
    store = tmp_path / "store"
    lg.nightly(store, lg.D1, lg.at(lg.D1, 9, 52))
    path = store / "kitimat" / "history" / "eccc_daily_1064324.json"
    saved = path.read_bytes()
    sc.score(lg.PLACE, lg.CFG, store, issue=lg.D2, get=lg.good_get,
             fetch_obs=lambda *a: {"type": "FeatureCollection", "features": []},
             fetch_normal=lambda cid: [], echo=quiet, now=lg.at(lg.D2, 9, 52))
    assert path.read_bytes() == saved


@pytest.mark.parametrize("bad", ["<html>Service unavailable</html>", ["x"], {"features": "x"}])
def test_malformed_swob_answer_keeps_the_saved_block(tmp_path, bad):
    first = obs.fetch_now(to.PLACE, tmp_path, now=to.FETCHED, get=to.fake_get(to.FIXTURE), echo=quiet)
    saved = (tmp_path / "kitimat" / "now.json").read_bytes()
    assert first is not None
    assert obs.fetch_now(to.PLACE, tmp_path, now=to.FETCHED + 3600, get=to.fake_get(bad), echo=quiet) is None
    assert (tmp_path / "kitimat" / "now.json").read_bytes() == saved
    assert refusals(tmp_path)[-1]["kind"] == "malformed"


def test_malformed_swob_archive_answer_saves_nothing(tmp_path):
    def get(url, log=print):
        return "<html>Service unavailable</html>"
    assert swob_archive.archive(to.PLACE, tmp_path, now=to.FETCHED, get=get, echo=quiet) is None
    assert refusals(tmp_path)[-1]["kind"] == "malformed"


def test_bc_air_file_without_its_columns_never_replaces_saved_rows(tmp_path):
    good = tn.csv_text(tn.ALL5)
    assert bcair.fetch(tn.PLACE, tmp_path, now=tn.NOW, get=lambda log, **k: good, echo=quiet)["added"] == 6
    before = snapshot(tmp_path / "kitimat")
    # the same hour, but the file lost its temperature columns (format change or a broken export)
    lines = good.splitlines()
    head = lines[0].split(",")
    drop = [head.index("TEMP"), head.index("TEMP_UNIT")]
    broken = "\n".join(",".join(c for i, c in enumerate(x.split(",")) if i not in drop) for x in lines) + "\n"
    assert bcair.fetch(tn.PLACE, tmp_path, now=tn.NOW, get=lambda log, **k: broken, echo=quiet) is None
    assert snapshot(tmp_path / "kitimat") == before
    assert refusals(tmp_path)[-1]["kind"] == "malformed"


def test_bc_air_short_row_is_dropped(tmp_path):
    good = tn.csv_text(tn.ALL5)
    bcair.fetch(tn.PLACE, tmp_path, now=tn.NOW, get=lambda log, **k: good, echo=quiet)
    before = snapshot(tmp_path / "kitimat")
    # columns reordered so the time comes first, then the body cut inside a row
    lines = good.splitlines()
    head = lines[0].split(",")
    order = [head.index("DATE_PST"), head.index("EMS_ID")] + [i for i in range(len(head))
                                                              if head[i] not in ("DATE_PST", "EMS_ID")]
    moved = [",".join(x.split(",")[i] for i in order) for x in lines]
    cut = "\n".join(moved[:-1] + [",".join(moved[-1].split(",")[:5])])
    res = bcair.fetch(tn.PLACE, tmp_path, now=tn.NOW, get=lambda log, **k: cut, echo=quiet)
    assert res["changed"] == 0 and res["missing"] == [tn.NEAR[-1][0]]
    assert snapshot(tmp_path / "kitimat") == before


# --- 2. the ledger waits for every place file --------------------------------------

OTHER = {**tp.PLACE, "id": "otherplace", "name": "Other Place"}


def run_publish_script(tmp_path, monkeypatch, fail_other: bool):
    store = tp.make_store(tmp_path)
    for f in (store / tp.PLACE["id"]).rglob("*"):
        if f.is_file():
            dest = store / OTHER["id"] / f.relative_to(store / tp.PLACE["id"])
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(f.read_bytes().replace(tp.PLACE["id"].encode(), OTHER["id"].encode()))
    real = pb.publish
    now = int(dt.datetime(2026, 11, 25, 13, 10, tzinfo=dt.timezone.utc).timestamp())

    def publish(place, cfg, store_, out, **kw):
        if place["id"] == OTHER["id"] and fail_other:
            raise RuntimeError("disk full")
        return real(place, tp.CFG, store_, out, now=now, echo=quiet, **kw)
    monkeypatch.setattr(publish_script, "publish", publish)
    monkeypatch.setattr(publish_script, "STORE", store)
    monkeypatch.setattr(publish_script, "OUT", tmp_path / "public")
    monkeypatch.setattr(publish_script.catalogue_places, "selected", lambda pid=None: [tp.PLACE, OTHER])
    monkeypatch.setattr(sys, "argv", ["publish.py"])
    rc = publish_script.main()
    return rc, store


def ledger_lines(store, pid):
    path = store / pid / sc.LEDGER
    return path.read_text().splitlines() if path.exists() else []


def test_partial_run_leaves_no_ledger_line(tmp_path, monkeypatch, capsys):
    rc, store = run_publish_script(tmp_path, monkeypatch, fail_other=True)
    assert rc == 1
    assert (tmp_path / "public" / f"{tp.PLACE['id']}.json").exists()  # written, but the run is not served
    assert ledger_lines(store, tp.PLACE["id"]) == [] and ledger_lines(store, OTHER["id"]) == []
    assert any(x["kind"] == "ledger_held" for x in refusals(store))


def test_complete_run_records_every_place(tmp_path, monkeypatch, capsys):
    rc, store = run_publish_script(tmp_path, monkeypatch, fail_other=False)
    assert rc == 0
    assert len(ledger_lines(store, tp.PLACE["id"])) == 1 and len(ledger_lines(store, OTHER["id"])) == 1


# --- 3. no false freshness ------------------------------------------------------------

def test_refetch_of_the_same_run_does_not_move_fresh_data_at(tmp_path):
    """Metadata down for 6 hours: the fallback pull gets the run already saved."""
    api = Serving(tr.all_meta(), lambda m: good_forecast(m))
    tr.run(tmp_path, api)
    state = json.loads((tmp_path / "kitimat" / "state.json").read_text())
    files = sorted((tmp_path / "kitimat").glob("????-??-??/*.json"))

    api.meta = {}
    later = tr.NOW + rf.FALLBACK_HOURS * 3600 + 60
    r = tr.run(tmp_path, api, now=later)
    assert r["pulled"] == [] and sorted(r["unchanged"]) == ["ecmwf_ifs", "gfs_seamless", "ncep_gefs05"]
    assert sorted((tmp_path / "kitimat").glob("????-??-??/*.json")) == files
    after = json.loads((tmp_path / "kitimat" / "state.json").read_text())
    for m, s in state.items():
        assert {k: v for k, v in after[m].items() if k != "checked_unix"} == s
        assert after[m]["checked_unix"] == later
    pulls = pb.load_pulls(tmp_path, "kitimat", ["ecmwf_ifs", "gfs_seamless"])
    assert max(p["fetched_unix"] for p in pulls.values()) == tr.NOW  # fresh_data_at stays

    # the fallback waits another 6 hours from that check, not from the old pull
    assert tr.run(tmp_path, api, now=later + 3600)["new"] == []


def test_metadata_ahead_of_the_data_is_retried_not_recorded(tmp_path):
    """Metadata shows a new run but the API still serves the old one."""
    api = Serving(tr.all_meta(), lambda m: good_forecast(m))
    tr.run(tmp_path, api)
    runs = json.loads((tmp_path / "kitimat" / "state.json").read_text())["ecmwf_ifs"]["runs"]
    api.meta["ecmwf_ifs"] = tr.meta(tr.RUN + 6 * 3600, tr.NOW + 3600)
    r = tr.run(tmp_path, api, now=tr.NOW + 2 * 3600)
    assert r["unchanged"] == ["ecmwf_ifs"] and r["pulled"] == []
    assert json.loads((tmp_path / "kitimat" / "state.json").read_text())["ecmwf_ifs"]["runs"] == runs
    api.answer = lambda m: good_forecast(m, 3)
    r = tr.run(tmp_path, api, now=tr.NOW + 3 * 3600)
    assert r["pulled"] == ["ecmwf_ifs"]


def stale_publish(tmp_path, fetched):
    store = tp.make_store(tmp_path, fetched=fetched)
    return pb.publish(tp.PLACE, tp.CFG, store, tmp_path / "public", now=tp.NOW, echo=quiet)


def test_published_freshness_follows_the_saved_pull_time(tmp_path):
    doc = stale_publish(tmp_path, tp.NOW - 7 * 3600)
    assert doc["stale"] is True and doc["fresh_data_at"] == pb.iso(tp.NOW - 7 * 3600)


def older_answer(hours_back: int) -> dict:
    p = copy.deepcopy(to.FIXTURE)
    newest = max(f["properties"]["date_tm-value"] for f in p["features"])
    cut = (dt.datetime.fromisoformat(newest.replace("Z", "+00:00"))
           - dt.timedelta(hours=hours_back)).strftime("%Y-%m-%dT%H:%M:%S")
    p["features"] = [f for f in p["features"] if f["properties"]["date_tm-value"][:19] <= cut]
    return p


def test_older_station_reading_never_replaces_a_newer_one(tmp_path):
    first = obs.fetch_now(to.PLACE, tmp_path, now=to.FETCHED, get=to.fake_get(to.FIXTURE), echo=quiet)
    saved = (tmp_path / "kitimat" / "now.json").read_bytes()
    # a lagging server answers an hour later with records two hours older
    b = obs.fetch_now(to.PLACE, tmp_path, now=to.FETCHED + 3600, get=to.fake_get(older_answer(2)), echo=quiet)
    assert b is None
    assert (tmp_path / "kitimat" / "now.json").read_bytes() == saved
    assert json.loads(saved)["observed_at"] == first["observed_at"]
    assert refusals(tmp_path)[-1]["kind"] == "older_reading"


def test_same_station_reading_is_still_saved(tmp_path):
    obs.fetch_now(to.PLACE, tmp_path, now=to.FETCHED, get=to.fake_get(to.FIXTURE), echo=quiet)
    b = obs.fetch_now(to.PLACE, tmp_path, now=to.FETCHED + 600, get=to.fake_get(to.FIXTURE), echo=quiet)
    assert b is not None and b["fetched_at"] == pb.iso(to.FETCHED + 600)


# --- 4. score promotion -----------------------------------------------------------------

def healthy(tmp_path):
    return lg.nightly(tmp_path, lg.D1, lg.at(lg.D1, 9, 52))["scores"]


def test_candidate_without_precipitation_is_not_usable(tmp_path):
    s = healthy(tmp_path)
    for st in s["leads"]["3"]["pcp"]["sources"].values():
        st["mae"] = None
    del s["leads"]["6"]["pcp"]
    assert sc.why_unusable(s) == ["days 3, 6: pcp: no source with an error"]


def test_candidate_without_days_8_to_14_is_not_usable(tmp_path):
    s = healthy(tmp_path)
    for L in range(8, 15):
        del s["leads"][str(L)]
    assert sc.why_unusable(s) == ["days 8 to 14: no stats"]


def test_candidate_with_only_the_normal_on_day_12_is_not_usable(tmp_path):
    s = healthy(tmp_path)
    for var in ("tmax", "tmin", "pcp"):
        for m, st in s["leads"]["12"][var]["sources"].items():
            if m != sc.NORMAL:
                st.update(habit_fix=None, mse=None, mae=None)
    assert sc.why_unusable(s) == ["day 12: tmax: no source with a habit fix and an error",
                                  "day 12: tmin: no source with a habit fix and an error",
                                  "day 12: pcp: no source with an error"]


def test_refused_single_runs_with_an_empty_store_keep_the_last_good_scores(tmp_path):
    store = tmp_path / "store"
    lg.nightly(store, lg.D1, lg.at(lg.D1, 9, 52))
    for f in (store / "kitimat" / "single").rglob("*.json"):
        f.unlink()  # a fresh runner without the saved Single Runs
    before = (store / "kitimat" / "scores.json").read_bytes()
    with pytest.raises(sc.ScoresRejected):
        lg.nightly(store, lg.D2, lg.at(lg.D2, 9, 52), get=lg.refusing(models=[], single_too=True))
    assert (store / "kitimat" / "scores.json").read_bytes() == before


FIVE = ["scores.json", "hourly_scores.json", "live_scores.csv", "live_consensus.csv", "live_issues.csv"]


def five(store):
    return {n: (store / "kitimat" / n).read_bytes() if (store / "kitimat" / n).exists() else None for n in FIVE}


def with_hourly_inputs(store, now):
    """The station's saved hourly records, so hourly_scores.json is written too."""
    t0 = dt.datetime.fromtimestamp(now, dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    feats = []
    for k in range(24 * 40):
        t = t0 - dt.timedelta(hours=k)
        feats.append({"properties": {"date_tm-value": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                                     "clim_id-value": "1064324", "_is-minutely_obs-value": False,
                                     "data_pvdr-value": "MSC", "air_temp": 5.0, "air_temp-qa": 100},
                      "geometry": {"type": "Point", "coordinates": [-128.6, 54.05]}})
    swob_archive.save_records(store, "kitimat", feats)


@pytest.mark.parametrize("fail", ["write", "rename"])
def test_five_score_files_are_replaced_together_or_not_at_all(tmp_path, monkeypatch, fail):
    store = tmp_path / "store"
    with_hourly_inputs(store, lg.at(lg.D1, 9, 52))
    lg.nightly(store, lg.D1, lg.at(lg.D1, 9, 52))
    lg.add_pulls(store, lg.at(lg.D1, 13, 10))
    pb.publish(lg.PLACE, lg.CFG, store, tmp_path / "public", now=lg.at(lg.D1, 13, 10), echo=quiet)
    before = five(store)
    assert all(v is not None for v in before.values()), before.keys()

    calls = {"n": 0}
    if fail == "write":
        real = pd.DataFrame.to_csv

        def to_csv(self, *a, **k):
            calls["n"] += 1
            if calls["n"] == 3:
                raise OSError("no space left on device")
            return real(self, *a, **k)
        monkeypatch.setattr(pd.DataFrame, "to_csv", to_csv)
    else:
        real = os.replace

        def replace(src, dst):
            if str(dst).endswith(".csv") or str(dst).endswith("scores.json"):
                calls["n"] += 1
                if calls["n"] == 3:
                    raise OSError("no space left on device")
            return real(src, dst)
        monkeypatch.setattr(os, "replace", replace)
    with pytest.raises(OSError):
        lg.nightly(store, lg.D2, lg.at(lg.D2, 9, 52))
    monkeypatch.undo()
    assert five(store) == before
    assert not list((store / "kitimat").glob("*.tmp"))

    r = lg.nightly(store, lg.D2, lg.at(lg.D2, 9, 52))  # the next try replaces all five
    after = five(store)
    assert after["scores.json"] != before["scores.json"]
    assert json.loads(after["hourly_scores.json"])["issue_date"] == r["scores"]["issue_date"] == str(lg.D2)
    assert not list((store / "kitimat").glob("*.tmp")) and not list((store / "kitimat").glob("*.restore"))


# --- the ECCC city page (guarded since to-do #56; kept here as a regression test) ----

@pytest.mark.parametrize("cut", ["truncated", "empty", "html"])
def test_broken_city_page_file_never_replaces_the_saved_forecast(tmp_path, cut):
    import test_eccc_alert_safety as ea
    from wxc import citypage as cp
    ea.accept_warning(tmp_path)
    saved = (tmp_path / "kitimat" / cp.SAVED).read_bytes()
    later = "20261129T153012.100Z_MSC_CitypageWeather_s0000756_en.xml"
    body = {"truncated": ea.plain_file()[:5000], "empty": b"",
            "html": b"<html><body>Service unavailable</body></html>"}[cut]
    cp.fetch(ea.KITIMAT, tmp_path, now=ea.utc(2026, 11, 29, 15, 35),
             get=ea.server([later], {later: body}), echo=quiet)
    assert (tmp_path / "kitimat" / cp.SAVED).read_bytes() == saved
    b = cp.load_alerts(tmp_path, ea.KITIMAT, ea.utc(2026, 11, 29, 15, 35))
    assert [e["description"] for e in b["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL"]
