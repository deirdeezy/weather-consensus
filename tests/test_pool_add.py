"""backend/scripts/pool_add.py: the AI-GFS and HGEFS pool test (no network).

Checks the parts the verdict rests on: the call budget, merging the cached
files, identical days for every method, the shipped consensus as the scorer,
the sky word per method and the pre-registered pass rule.
"""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    sys.path.insert(0, str(p))

import pool_add as pa  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc import openmeteo as om  # noqa: E402

D = lambda s: dt.date.fromisoformat(s)  # noqa: E731


# --- budget -------------------------------------------------------------------

def test_cost_estimate_matches_open_meteo_cost_headers():
    # measured headers: 3 variables over 1,073 days 22.99; 14 over 344 days 34.40; 14 over 40 days 4.0
    assert pa.est_units(3, D("2024-01-01"), D("2026-12-08")) == pytest.approx(22.992857, abs=1e-4)
    assert pa.est_units(14, D("2026-01-01"), D("2026-12-10")) == pytest.approx(34.4)
    assert pa.est_units(14, D("2026-11-01"), D("2026-12-10")) == pytest.approx(4.0)
    assert pa.est_units(1, D("2026-01-15"), D("2026-01-28")) == 1.0   # at least 1
    assert pa.est_units(2, D("2026-04-02"), D("2026-04-17")) == 1.0   # one 16-day Single Run


def test_capped_get_refuses_a_call_past_the_cap_and_logs_costs(tmp_path, monkeypatch):
    ledger = tmp_path / "usage.jsonl"
    ledger.write_text(json.dumps({"call": "x", "cost": "790.0"}) + "\n")
    calls = []

    def fake(url, log=None):
        calls.append(url)
        om.usage.append({"call": "previous-runs-api.open-meteo.com/v1/forecast m", "cost": "4.0",
                         "remaining": "1", "limit": "600", "window": "60"})
        return {"hourly": {}}

    with pytest.raises(pa.BudgetExceeded):
        pa.capped_get("u", 10.5, ledger=ledger, cap=800, get=fake)
    assert calls == []
    pa.capped_get("u", 4.0, ledger=ledger, cap=800, get=fake)
    assert calls == ["u"] and pa.spent(ledger) == pytest.approx(794.0)


def test_run_jobs_marks_unavailable_runs_but_stops_on_a_refusal(tmp_path, monkeypatch):
    monkeypatch.setattr(pa, "LEDGER", tmp_path / "usage.jsonl")
    answers = iter([RuntimeError("open-meteo error: The requested model run is not available"),
                    om.LimitRefused("Hourly API request limit exceeded", limit=True)])

    def fake(url, est):
        raise next(answers)

    monkeypatch.setattr(pa, "capped_get", fake)
    jobs = [(tmp_path / "a.json", "ua", 1.0), (tmp_path / "b.json", "ub", 1.0), (tmp_path / "c.json", "uc", 1.0)]
    assert pa.run_jobs(jobs, "t") is False
    assert (tmp_path / "a.missing").exists()            # never asked for again
    assert not (tmp_path / "b.missing").exists()        # a refusal is asked for again later
    assert not (tmp_path / "c.json").exists()


# --- inputs -------------------------------------------------------------------

def test_merged_payload_joins_files_and_the_later_file_wins(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps({"hourly": {"time": ["t1", "t2"], "x": [1.0, 2.0], "y": [5.0, None]}}))
    b.write_text(json.dumps({"hourly": {"time": ["t2", "t3"], "x": [20.0, 30.0], "y": [None, 7.0]}}))
    m = pa.merged_payload([a, b, tmp_path / "missing.json"])["hourly"]
    assert m["time"] == ["t1", "t2", "t3"]
    assert m["x"] == [1.0, 20.0, 30.0]
    assert m["y"] == [5.0, None, 7.0]
    assert pa.merged_payload([tmp_path / "none.json"]) is None


def test_kitimat_reuses_the_backtest_cache_and_adds_only_the_new_months():
    assert pa.prev_files("kitimat", "ecmwf_ifs") == [pa.CACHE / "prev" / "ecmwf_ifs.json",
                                                     pa.WORK / "kitimat" / "prev_ext" / "ecmwf_ifs.json"]
    assert pa.prev_files("kitimat", pa.H) == [pa.WORK / "kitimat" / "prev" / f"{pa.H}.json"]
    assert pa.prev_files("terrace", pa.A) == [pa.WORK / "terrace" / "prev" / f"{pa.A}.json"]


def test_methods_are_the_shipped_pool_plus_one_source():
    assert pa.METHODS == {"P": [], "P+A": ["ncep_aigfs025"], "P+H": ["ncep_hgefs025_ensemble_mean"]}
    assert len(pa.POOL) == 9 and pa.A not in pa.POOL and pa.H not in pa.POOL


# --- scoring ------------------------------------------------------------------

def synthetic(days=150, seed=1):
    """Three pool-like sources, one new source, station truth (SAMPLE numbers, not weather)."""
    rng = np.random.default_rng(seed)
    dates = pd.Index(pd.date_range("2026-01-01", periods=days, freq="D").date)
    truth = pd.Series(5 + 3 * np.sin(np.arange(days) / 9), index=dates)
    obs = pd.DataFrame({"tmax": truth, "tmin": truth - 4, "pcp": np.abs(rng.normal(3, 2, days))})
    models = {}
    for i, m in enumerate(["m1", "m2", "m3", "new"]):
        d = {}
        for L in range(1, 3):
            noise = rng.normal(0.5 * i, 1 + 0.2 * L, days)
            d[L] = pd.DataFrame({"tmax": obs.tmax + noise, "tmin": obs.tmin + noise,
                                 "pcp": np.abs(obs.pcp + noise)}, index=dates)
        models[m] = d
    models["new"][1].iloc[100:110] = np.nan  # the new source is missing some days
    return obs, models


def test_score_frames_uses_the_shipped_consensus_on_identical_days(monkeypatch):
    obs, models = synthetic()
    monkeypatch.setattr(pa, "POOL", ["m1", "m2", "m3"])
    monkeypatch.setattr(pa, "WARM_FROM", D("2026-01-01"))
    R = pa.score_frames("x", obs, models, range(1, 3), D("2026-03-01"), D("2026-05-30"),
                        {"P": [], "P+N": ["new"]})
    assert R.date.min() >= D("2026-03-01") and R.date.max() <= D("2026-05-30")
    assert R[["err_P", "err_P+N"]].notna().all().all()  # every row scores both methods
    # P's errors are exactly the shipped temperature consensus against the station
    dates = pd.Index(pd.date_range("2026-01-01", "2026-05-30", freq="D").date)
    F = pd.DataFrame({m: models[m][1]["tmax"] for m in ("m1", "m2", "m3")}).reindex(dates)
    o = obs.tmax.reindex(dates)
    ref = (cs.temperature_consensus(F, o, 1, guardrails=True).consensus - o).abs()
    got = R[(R["var"] == "tmax") & (R.lead == 1)].set_index("date").err_P
    assert np.allclose(got.to_numpy(), ref.reindex(got.index).to_numpy())
    # on days the new source is missing it is not there, and the method falls back to the pool
    lead1 = R[(R["var"] == "tmax") & (R.lead == 1)].set_index("date")
    gap = [d for d in obs.index[100:110] if d in lead1.index]
    assert gap and not lead1.loc[gap, "has_new"].any()
    assert np.allclose(lead1.loc[gap, "err_P"], lead1.loc[gap, "err_P+N"])
    # precipitation uses the shipped precipitation consensus
    Fp = pd.DataFrame({m: models[m][2]["pcp"] for m in ("m1", "m2", "m3")}).reindex(dates)
    op = obs.pcp.reindex(dates)
    refp = (cs.precip_consensus(Fp, op, 2).consensus - op).abs()
    gotp = R[(R["var"] == "pcp") & (R.lead == 2)].set_index("date").err_P
    assert np.allclose(gotp.to_numpy(), refp.reindex(gotp.index).to_numpy())


def test_normal_joins_as_shipped_in_days_8_to_14(monkeypatch):
    obs, models = synthetic()
    monkeypatch.setattr(pa, "POOL", ["m1", "m2", "m3"])
    seen = []

    def extra(var, lead, dates):
        seen.append((var, lead))
        return pd.Series(4.0, index=dates)

    pa.score_frames("x", obs, models, range(1, 2), D("2026-03-01"), D("2026-05-30"), {"P": []}, extra)
    assert {("tmax", 1), ("tmin", 1), ("pcp", 1)} <= set(seen)


def test_compare_gives_difference_percent_and_week_interval():
    dates = [D("2026-03-02") + dt.timedelta(days=i) for i in range(28)]
    rows = pd.DataFrame({"date": dates, "err_P": [2.0] * 28, "err_X": [1.0] * 28})
    c = pa.compare(rows, "X")
    assert c["n"] == 28 and c["diff"] == -1.0 and c["pct"] == -50.0
    assert c["lo"] == c["hi"] == -1.0


# --- sky ----------------------------------------------------------------------

def test_method_word_uses_only_the_methods_models_and_falls_back_under_five():
    C = {f"m{i}": 80.0 for i in range(5)} | {"new": 0.0}
    b = {j: 0.0 for j in C}
    five = [f"m{i}" for i in range(5)]
    assert pa.method_word(C, b, five, 2, "sunny") == ("cloudy", False)         # mean 80%: the new model ignored
    assert pa.method_word(C, b, five + ["new"], 2, "sunny") == ("partly", False)  # mean 66.7% with it
    assert pa.method_word(C, b, ["m0", "m1", "m2", "m3"], 2, "partly") == ("partly", True)


# --- pass rule ----------------------------------------------------------------

def short_table(pct_kit, pct_ter, pooled_hi):
    rows = []
    for var in pa.VARS:
        rows.append({"method": "P+X", "place": "kitimat", "var": var, "pct": pct_kit.get(var, 0.0)})
        rows.append({"method": "P+X", "place": "terrace", "var": var, "pct": pct_ter.get(var, 0.0)})
        rows.append({"method": "P+X", "place": "pooled", "var": var, "pct": 0.0, "pct_lo": -1.0,
                     "pct_hi": 0.5, "hi": pooled_hi.get(var, 0.1)})
    return pd.DataFrame(rows)


def long_table(pct):
    return pd.DataFrame([{"method": "P+X", "place": p, "var": v, "pct": pct.get(v, 0.0)}
                         for p in ("kitimat", "terrace", "pooled") for v in pa.VARS])


def sky_t(diff):
    return pd.DataFrame([{"place": "pooled", "diff_P+X": diff}])


def test_pass_needs_all_four_criteria():
    v = pa.verdict("P+X", short_table({}, {}, {"tmin": -0.01}), long_table({}), sky_t(-1.0))
    assert v["verdict"] == "pass" and v["d"] is True  # exactly 1 point lower still passes


def test_one_place_worse_than_one_percent_fails_a():
    v = pa.verdict("P+X", short_table({"pcp": 1.01}, {}, {"tmin": -0.01}), long_table({}), sky_t(0.0))
    assert v["verdict"] == "fail" and v["a"] is False


def test_no_variable_clearly_better_fails_b():
    v = pa.verdict("P+X", short_table({}, {}, {}), long_table({}), sky_t(0.0))
    assert v["verdict"] == "fail" and v["b"] is False


def test_days_8_to_14_worse_than_two_percent_fails_c():
    v = pa.verdict("P+X", short_table({}, {}, {"tmin": -0.01}), long_table({"tmax": 2.01}), sky_t(0.0))
    assert v["verdict"] == "fail" and v["c"] is False


def test_sky_more_than_one_point_lower_fails_d():
    v = pa.verdict("P+X", short_table({}, {}, {"tmin": -0.01}), long_table({}), sky_t(-1.01))
    assert v["verdict"] == "fail" and v["d"] is False


def test_unmeasured_criterion_leaves_a_passing_source_undecided():
    v = pa.verdict("P+X", short_table({}, {}, {"tmin": -0.01}), None, sky_t(0.0))
    assert v["verdict"] == "not decided" and v["c"] is None
    kit = long_table({})
    kit = kit[kit.place == "kitimat"]
    v = pa.verdict("P+X", short_table({}, {}, {"tmin": -0.01}), kit, sky_t(0.0))
    assert v["verdict"] == "not decided" and "terrace" in v["reasons"][2]
