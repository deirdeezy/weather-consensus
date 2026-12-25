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
import rain_regime
import test_hourly as hours
from test_publish import PLACE, scores
from wxc import consensus, publish, score

ON = {"rain_trim": True}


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
        amount = consensus.rain_consensus(x, obs.pcp, L).consensus
        expected = rain_regime.rule_w(amount, temp, obs.pcp, L)[target]
        dry = doc["days"][L-1]["precip_chance"] < 50  # rule Z (25 Dec 2026): no amount on a day called dry
        assert doc["days"][L-1]["precip_mm"] == pytest.approx(0 if dry else max(expected, 0), abs=.0501)
        changed += int(expected != amount[target])
        trim = stats["leads"][str(L)]["pcp"]["trim"]
        for name, kind, low, high in (("mild", temp > 1, .5, 1), ("cold", temp <= 1, 1, 1.5)):
            assert trim[name] == pytest.approx(rain_regime.factor(amount, obs.pcp, kind, L, low, high)[target])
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
            stats["leads"][str(L)]["pcp"]["trim"] = {"mild": .5, "mild_days": 80, "cold": 1.0, "cold_days": 0}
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
    assert line["precip_before_trim_mm"] == [4.8, 15.0, 4.8, 4.8, 4.8] + [None]*9
    assert all(len(d) == 9 for d in line["days"])
    assert line.keys() - old.keys() == {"precip_before_trim_mm"}
    (tmp_path / "test").mkdir()
    (tmp_path / "test" / score.LEDGER).write_text(json.dumps(line) + "\n")
    obs = pd.DataFrame(dict(tmax=[4], tmin=[2], pcp=[3]), index=[hours.ISSUE + dt.timedelta(days=1)])
    assert score.ledger_scores(tmp_path, "test", obs).precip_mm.tolist() == [2.4]
    for d, before in zip(doc["days"], raw["days"]):
        assert d == {**before, "precip_mm": 7.5 if d["day"] == 2 else 2.4 if d["day"] < 6 else before["precip_mm"]}
    assert doc["today"] == raw["today"]
    for key in ("hourly", "blocks"):
        assert doc[key] == {**raw[key], "precip_mm": doc[key]["precip_mm"]}
    strip = doc["hourly"]["precip_mm"]
    assert strip[:2] == [.2, .2]
    assert sum(strip[2:26]) / sum(raw["hourly"]["precip_mm"][2:26]) == pytest.approx(.5)
    assert strip[26:] == [.1]*22
    assert doc["blocks"]["precip_mm"][:2] == [.3, .3]


TRIM = {"mild": .6, "cold": 1.3}


@pytest.mark.parametrize("a,t,expected", [(-1, 4, 1), (0, 5, 1), (3, np.nan, 1), (40, 2, .6), (40, 9, .6), (5, 0, 1.3),
                                          (5, -8, 1.3), (5, 1, .95)])
def test_multiplier(a, t, expected):
    assert consensus.rain_multiplier(a, t, TRIM) == pytest.approx(expected)


def test_multiplier_reads_scores_saved_before_the_change():
    assert consensus.rain_multiplier(4, 5, {"f": .7, "days": 80}) == pytest.approx(.7)
    assert consensus.rain_multiplier(4, -5, {"f": .7, "days": 80}) == 1


@pytest.mark.parametrize("days, temp, gauge, mild, cold", [
    (14, 3., 0, 1., 1.), (60, 3., 0, .5, 1.), (60, 3., 12, 1., 1.), (60, -3., 12, 1., 1.5), (60, -3., 0, 1., 1.)])
def test_limits(days, temp, gauge, mild, cold):
    dates = pd.date_range("2026-01-01", periods=days+1).date
    amount, truth = pd.Series(4., index=dates), pd.Series(float(gauge), index=dates)
    stats = consensus.rain_trim_stats(amount, pd.Series(temp, index=dates), truth, dates[-1])
    assert (stats["mild"], stats["cold"]) == (mild, cold)
    assert stats["mild_days"] + stats["cold_days"] == days
