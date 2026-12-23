"""Offline parity with the approved rain amount replay and the previous publisher."""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/scripts"))
import rain_amount_v2 as replay
import test_hourly as hours
from test_publish import PLACE, scores
from wxc import consensus, publish, score

ON = {"rain_trim": True}
KEY = "5/15 ordinary"


@pytest.fixture(autouse=True)
def adaptive_amounts(monkeypatch):
    # The live correction sits on the adaptive amount since 23 Dec 2026.
    monkeypatch.setattr(replay.v1, "precip_consensus", consensus.rain_consensus)


def check_replay(obs, prev, issue):
    pool = list(prev)
    models = {m: score.previous_runs_daily(p) for m, p in prev.items()}
    stats = score.build_scores(obs, prev, pool, issue, freshest_day=True, rain_trim=True)
    now = int(dt.datetime.combine(issue, dt.time(12), dt.timezone.utc).timestamp())
    pulls = {m: {"run_unix": now, "fetched_unix": now,
                 "daily": pd.DataFrame([frame.loc[issue + dt.timedelta(days=L)]
                                        for L, frame in daily.items()])}
             for m, daily in models.items()}
    doc = publish.build(PLACE, dict(ON, deterministic_pool=pool), stats, pulls, None, now)
    changed = 0
    for L in range(1, 6):
        target = issue + dt.timedelta(days=L)
        x, hi, lo = [replay.v1.bt.frame(models, L, v, obs.index) for v in ("pcp", "tmax", "tmin")]
        temp = ((hi + lo) / 2).median(axis=1)
        pred = replay.predict(x, temp, obs.pcp, L)
        expected = pred.at[target, KEY]
        assert doc["days"][L-1]["precip_mm"] == pytest.approx(max(expected, 0), abs=.0501)
        changed += int(expected < pred.at[target, "shipped"])
        trim = stats["leads"][str(L)]["pcp"]["trim"]
        assert trim["f"] == pytest.approx(replay.trim(pred.shipped, temp, obs.pcp, L, 15, True)[target])
        paired = (pred.shipped < 15) & (temp > 1) & obs.pcp.notna()
        assert trim["days"] == paired[paired.index < issue].tail(120).sum()
    assert changed
    return stats


@pytest.mark.parametrize("i", [90, 158, 200])
def test_replay_and_future_gauges(i):
    dates = pd.date_range("2025-01-01", periods=210).date
    n = np.arange(len(dates))
    obs = pd.DataFrame(dict(tmax=n % 9, tmin=n % 5, pcp=2 + n % 4), index=dates)
    prev = {}
    for j in range(3):
        h = {"time": pd.date_range("2025-01-01 06:00", periods=24*len(n), freq="h").astype(str)}
        for L in range(1, 6):
            h[f"temperature_2m_previous_day{L}"] = np.repeat(np.where(n % 13 == 0, 1, j + L), 24)
            h[f"precipitation_previous_day{L}"] = np.repeat(np.where(n % 17 == 0, 20, 3+j+L)/24, 24)
        prev[str(j)] = {"hourly": h}
    issue = dates[i]
    stats = check_replay(obs, prev, issue)
    if i == 200:
        original = score.build_scores(obs, prev, list(prev), issue, freshest_day=True)
        disabled = score.build_scores(obs, prev, list(prev), issue, freshest_day=True, rain_trim=False)
        assert json.dumps(original) == json.dumps(disabled)
        for lead, entry in original["leads"].items():
            assert "trim" not in entry["pcp"]
            assert entry["pcp"]["consensus_mae"] == stats["leads"][lead]["pcp"]["consensus_mae"]
    obs.loc[issue:, "pcp"] = 500
    assert score.build_scores(obs, prev, list(prev), issue, freshest_day=True, rain_trim=True) == stats


def test_cached_replay():
    cache = ROOT / "data/cache"
    if not (cache / "daily_1064324.json").exists():
        pytest.skip("No Kitimat cache")
    obs = score.eccc.parse_daily(json.loads((cache / "daily_1064324.json").read_text()))
    prev = {m: json.loads((cache / "prev" / f"{m}.json").read_text()) for m in replay.v1.bt.POOL}
    check_replay(obs, prev, dt.date(2026, 9, 14))


def forecast(cfg, place=PLACE, old=False):
    stats = scores()
    if not old:
        for L in range(1, 6):
            stats["leads"][str(L)]["pcp"]["trim"] = {"f": .5, "days": 80}
    dates = pd.date_range(hours.ISSUE, periods=15).date
    daily = pd.DataFrame(dict(tmax=6., tmin=2., pcp=4.8), index=dates)
    daily.loc[dates[2], "pcp"] = 15
    pulls = {"steady": dict(run_unix=hours.NOW, fetched_unix=hours.NOW, daily=daily)}
    used = {}
    doc = publish.build(place, dict(cfg, deterministic_pool=list(pulls)), stats, pulls, None,
                        hours.NOW, used_out=used, hourly_inputs={"sources": {"steady": hours.source(precip=.2)}})
    return doc, publish.ledger_line(doc, used, pulls, hours.NOW)


def test_off_and_old_scores():
    # Captured from the unchanged publisher and ledger before adding the switch.
    original = forecast({}, old=True)
    baseline = json.dumps(original).encode()
    # Keep the original fingerprint, excluding only the display fields added since.
    for day in original[0]["days"]:
        day.pop("high_by_source", None)
        day.pop("snow_cm", None)
    for block in ("hourly", "blocks"):
        for field in ("snow_share", "snow_cm"):
            original[0][block].pop(field, None)
    original[0]["verification"]["unverified"].remove("days.snow_cm")
    assert hashlib.sha256(json.dumps(original).encode()).hexdigest() == "d4d976d53af68ff4b91acadff6ca9dd2dc1de8e304d3430495da86102c5cf034"
    for result in (forecast({}), forecast({"rain_trim": False}), forecast(ON, old=True)):
        assert json.dumps(result).encode() == baseline


def test_exclusions():
    town = {"town_station": {"network": "test", "id": "test", "name": "Test"}}
    for extra in (dict(status="catalogue", truth=None), dict(light=True), dict(town_blend=town)):
        assert forecast(ON, dict(PLACE, **extra)) == forecast({}, dict(PLACE, **extra))


def test_strip_blocks_and_ledger(tmp_path):
    doc, line = forecast(ON)
    raw, old = forecast({})
    assert "rain amounts" in doc["credits"][-1]["text"]
    assert line["precip_before_trim_mm"] == [4.8, None, 4.8, 4.8, 4.8] + [None]*9
    assert all(len(d) == 9 for d in line["days"])
    assert line.keys() - old.keys() == {"precip_before_trim_mm"}
    (tmp_path / "test").mkdir()
    (tmp_path / "test" / score.LEDGER).write_text(json.dumps(line) + "\n")
    obs = pd.DataFrame(dict(tmax=[4], tmin=[2], pcp=[3]), index=[hours.ISSUE + dt.timedelta(days=1)])
    assert score.ledger_scores(tmp_path, "test", obs).precip_mm.tolist() == [2.4]
    for d, before in zip(doc["days"], raw["days"]):
        assert d == {**before, "precip_mm": 2.4 if d["day"] in (1, 3, 4, 5) else before["precip_mm"]}
    assert doc["today"] == raw["today"]
    for key in ("hourly", "blocks"):
        assert doc[key] == {**raw[key], "precip_mm": doc[key]["precip_mm"]}
    strip = doc["hourly"]["precip_mm"]
    assert strip[:2] == [.2, .2]
    assert sum(strip[2:26]) / sum(raw["hourly"]["precip_mm"][2:26]) == pytest.approx(.5)
    assert strip[26:] == [.2]*22
    assert doc["blocks"]["precip_mm"][:2] == [.5, .3]


@pytest.mark.parametrize("a,t", [(-1, 4), (0, 5), (15, 4), (4, 1), (3, np.nan)])
def test_no_change(a, t):
    assert consensus.rain_multiplier(a, t, .5) == 1


@pytest.mark.parametrize("days, gauge, expected", [(19, 0, 1.), (20, 0, .5), (20, 12, 1.)])
def test_limits(days, gauge, expected):
    dates = pd.date_range("2026-01-01", periods=days+1).date
    amount = pd.Series(4., index=dates)
    temp = pd.Series(3., index=dates)
    truth = pd.Series(gauge, index=dates)
    stats = consensus.rain_trim_stats(amount, temp, truth, dates[-1])
    assert stats == {"days": days, "f": expected}
    for a in (-2, 0, 1, 5, 10, 15, 20):
        assert a * consensus.rain_multiplier(a, 3, stats["f"]) <= a
