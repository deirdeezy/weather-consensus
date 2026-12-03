import datetime as dt
import json
import runpy
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import score as sc
from wxc.daily import hourly_to_daily


def test_rain_at_closing_boundary_and_temperature_at_opening_boundary():
    times = pd.date_range("2026-03-07 06:00", periods=49, freq="h")
    # UTC climate dates stay 24 hours long across the Pacific DST transition.
    temp = [0.0] * 49
    rain = [0.0] * 49
    temp[24], rain[24] = 10.0, 2.0
    day, next_day = dt.date(2026, 3, 7), dt.date(2026, 3, 8)
    old = hourly_to_daily(times, temp, rain)
    fixed = hourly_to_daily(times, temp, rain, hour_ending_rain=True)
    assert list(old.loc[[day, next_day], "pcp"]) == [0, 2]
    assert list(fixed.loc[[day, next_day], "pcp"]) == [2, 0]
    assert list(fixed.loc[[day, next_day], "tmax"]) == [0, 10]


@pytest.mark.parametrize("freshest, expected", [(False, "2026-11-24"), (True, "2026-11-25")])
def test_last_training_day_request_and_guard(tmp_path, freshest, expected):
    place = {"id": "test", "lat": 0, "lon": 0, "elevation_m": 0, "truth": {"climate_id": "station"}}
    cfg = {"deterministic_pool": ["gfs"], "freshest_day": freshest}
    issue = dt.date(2026, 11, 25)
    urls = []
    def download(url, **_):
        urls.append(url)
        return {"hourly": {}}
    sc.fetch_history(place, cfg, tmp_path, issue, get=download, fetch_obs=lambda *_: {},
                     log=lambda *_: None)  # the stub answers are malformed (to-do #57): logged, not saved
    assert parse_qs(urlparse(urls[0]).query)["end_date"] == [expected]
    (tmp_path / "test").mkdir(parents=True, exist_ok=True)
    (tmp_path / "test/scores.json").write_text(json.dumps({
        "issue_date": issue.isoformat(), "obs_through": "2026-11-24", "format": sc.SCORES_FORMAT,
        "method": {"freshest_day": True} if freshest else {},
    }))
    assert sc.already_scored(tmp_path, "test", issue, freshest_day=freshest)
    assert not sc.already_scored(tmp_path, "test", issue, freshest_day=not freshest)
    # the two switches are independent: a rain-boundary change also forces a rescore
    assert not sc.already_scored(tmp_path, "test", issue, freshest_day=freshest, hour_ending_rain=True)


def test_build_scores_records_each_switch_only_when_on():
    fixture = runpy.run_path(str(ROOT / "tests/test_score.py"))
    obs = sc.eccc.parse_daily(fixture["obs_payload"]())
    prev = {m: fixture["prev_payload"](m) for m in ("steady", "wild")}
    args = (obs, prev, list(prev), fixture["ISSUE"])
    default = sc.build_scores(*args)
    assert "freshest_day" not in default["method"] and "hour_ending_rain" not in default["method"]
    both = sc.build_scores(*args, freshest_day=True, hour_ending_rain=True)
    assert both["method"]["freshest_day"] is True and both["method"]["hour_ending_rain"] is True


def test_comparisons_use_pairwise_dates_and_withhold_sparse_intervals():
    compare = runpy.run_path(str(ROOT / "docs/research/batch2/batch2.py"))["compare"]
    obs = pd.Series([1.0, 2.0, 3.0])
    fixed = pd.Series([1.0, None, 2.0])
    other = pd.Series([2.0, 0.0, None])
    result = compare(obs, fixed, other)
    assert result["days"] == 1
    assert result["obs_days"] == 3
    assert result["blend_days"] == result["source_days"] == 2
    assert result["consensus"] == 0 and result["comparator"] == 1
    assert result["lower"] is result["upper"] is None


def test_moving_blocks_share_the_paired_errors():
    interval = runpy.run_path(str(ROOT / "docs/research/batch2/batch2.py"))["block_interval"]
    assert interval(pd.Series([2.5] * 35)) == pytest.approx((2.5, 2.5))


def test_publish_reads_the_boundary_convention_from_its_scores(tmp_path):
    from wxc import publish

    fixture = runpy.run_path(str(ROOT / "tests/test_publish.py"))
    store = fixture["make_store"](tmp_path)
    pid = fixture["PLACE"]["id"]
    for file in (store / pid / "2026-11-25").glob("*.json"):
        record = json.loads(file.read_text())
        hourly = record["response"]["hourly"]
        hourly["precipitation"] = [3 if t == "2026-11-27T06:00" else 0 for t in hourly["time"]]
        file.write_text(json.dumps(record))
    out = tmp_path / "public"
    def published_rain():
        publish.publish(fixture["PLACE"], fixture["CFG"], store, out, now=fixture["NOW"])
        return json.loads((out / f"{pid}.json").read_text())["days"][0]["precip_mm"]
    assert published_rain() == 0
    score_path = store / pid / "scores.json"
    scores = json.loads(score_path.read_text())
    scores["method"] = {"hour_ending_rain": True}
    score_path.write_text(json.dumps(scores))
    assert published_rain() == 3
