"""backtest.py --place (to-do #71): Kitimat's defaults are unchanged and the
pass rule for a new truth station does what docs/research/terrace_station/REPORT.md says."""
import importlib
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import backtest as bt  # noqa: E402


def fresh():
    return importlib.reload(bt)


def test_kitimat_defaults_unchanged():
    b = fresh()
    assert b.PLACE == "kitimat"
    assert b.DAILY == b.CACHE / "daily_1064324.json" and b.PREV == b.CACHE / "prev"
    assert b.RESULTS == ROOT / "data" / "backtest" / "kitimat.json"
    assert b.STATION == {"network": "ECCC", "id": "1064324", "name": "Kitimat Forest Ave"}
    assert b.SCORES_CSV == "backtest_scores.csv"


def test_use_place_terrace_points_at_its_own_files():
    b = fresh()
    b.use_place("terrace")
    assert b.PLACE == "terrace" and b.STATION["id"] == "1068134"
    assert b.DAILY == b.CACHE / "terrace" / "daily_1068134.json"
    assert b.PREV == b.CACHE / "terrace" / "prev"
    assert b.RESULTS == ROOT / "data" / "backtest" / "terrace.json"
    assert b.SCORES_CSV == "backtest_scores_terrace.csv"
    assert b.PLACES["terrace"]["point"] == (54.4686, -128.5783, 217)
    fresh()


def _tables(consensus, plain, said, hit, days=120):
    R = pd.DataFrame([{"var": v, "lead": L, "consensus": consensus, "equal_weights": plain}
                      for v in ("tmax", "tmin") for L in range(1, 8)])
    A = pd.DataFrame({"var": ["tmax"] * days + ["tmin"] * days, "p": [said] * (2 * days),
                      "hit": ([1.0] * round(hit * days) + [0.0] * (days - round(hit * days))) * 2})
    return R, A


def test_pass_rule_passes_better_and_reliable():
    ok, lines = bt.pass_rule(*_tables(1.0, 1.1, 0.75, 0.75))
    assert ok and all(x.endswith("ok") for x in lines)


def test_pass_rule_fails_when_any_lead_is_worse_than_the_plain_average():
    ok, lines = bt.pass_rule(*_tables(1.2, 1.1, 0.75, 0.75))
    assert not ok and any("WORSE" in x for x in lines)


def test_pass_rule_fails_outside_kitimat_gap_both_ways():
    assert not bt.pass_rule(*_tables(1.0, 1.1, 0.75, 0.65))[0]  # overconfident
    assert not bt.pass_rule(*_tables(1.0, 1.1, 0.55, 0.70))[0]  # underconfident


def test_pass_rule_ignores_small_bins():
    ok, _ = bt.pass_rule(*_tables(1.0, 1.1, 0.75, 0.40, days=bt.RELIABILITY_MIN_DAYS - 1))
    assert ok
