import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "cold_lows", Path(__file__).parents[1] / "backend/scripts/cold_lows.py"
)
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)


def test_ease_k_curve_and_beyond():
    # B = R - S = 2.0 on every point:
    # R = +2.0 -> k = 1.0 -> S = 0.0
    # R =  0.0 -> k = 1.0 -> S = -2.0
    # R = -2.5 -> k = 0.5 -> R - 0.5 * 2.0 = -3.5
    # R = -5.0 -> k = 0.0 -> R = -5.0
    # R = -8.0 -> k = 0.0 -> R = -8.0
    raw = pd.Series([2.0, 0.0, -2.5, -5.0, -8.0])
    shipped = raw - 2.0
    got = cl.ease(raw, shipped)
    np.testing.assert_allclose(got, [0.0, -2.0, -3.5, -5.0, -8.0])


def test_ease_non_positive_b_unchanged():
    raw = pd.Series([2.0, 0.0, -2.5, -5.0, -8.0, -4.0])
    shipped = pd.Series([2.0, 1.0, -1.0, -5.0, -6.0, -2.0])  # B <= 0 everywhere
    got = cl.ease(raw, shipped)
    np.testing.assert_allclose(got, shipped)


def test_ease_nan_in_nan_out():
    raw = pd.Series([np.nan, -3.0, np.nan, -3.0])
    shipped = pd.Series([-5.0, np.nan, np.nan, -5.0])
    got = cl.ease(raw, shipped)
    assert got.iloc[:3].isna().all()
    assert got.iloc[3] == pytest.approx(-3.0 - 0.4 * 2.0)

    assert np.isnan(cl.ease(np.nan, -5.0))
    assert np.isnan(cl.ease(-3.0, np.nan))
    assert np.isnan(cl.ease(np.nan, np.nan))
    assert cl.ease(-2.5, -4.5) == pytest.approx(-3.5)


def test_raw_weighted_sum_with_missing_source():
    dates = pd.date_range("2024-08-28", "2024-11-20")
    n = len(dates)
    idx = dates.date
    rng = np.random.default_rng(7)
    obs = pd.DataFrame({"tmin": np.linspace(-2.0, -6.0, n) + rng.normal(0, 0.3, n)}, index=idx)
    a_tmin = obs["tmin"] + 2.0 + rng.normal(0, 0.2, n)
    b_tmin = obs["tmin"] + 1.0 + rng.normal(0, 0.4, n)
    c_tmin = obs["tmin"] + 3.0 + rng.normal(0, 0.3, n)
    # Drop source c on several November target dates
    c_tmin.iloc[-10:-5] = np.nan
    models = {
        "m_a": {L: pd.DataFrame({"tmin": a_tmin}, index=idx) for L in cl.v2.sd.LEADS},
        "m_b": {L: pd.DataFrame({"tmin": b_tmin}, index=idx) for L in cl.v2.sd.LEADS},
        "m_c": {L: pd.DataFrame({"tmin": c_tmin}, index=idx) for L in cl.v2.sd.LEADS},
    }
    df = cl.rows("syn", obs, models, dates, pd.Timestamp("2024-11-01"), winter="2024-25")
    assert list(df.columns) == cl.ROW_COLS

    # Check lead 1 on dates where m_c is missing: R must equal w_a * a + w_b * b
    F = cl.v2.v1.bt.frame(models, 1, "tmin", obs.index)
    tc = cl.temperature_consensus(F, obs.tmin, 1)
    l1 = df[df["lead"] == 1].set_index(pd.to_datetime(df.loc[df["lead"] == 1, "date"]).dt.date)
    missing_dates = idx[-10:-5]
    for d in missing_dates:
        assert pd.isna(tc.loc[d, "w_m_c"])
        expected_r = tc.loc[d, "w_m_a"] * F.loc[d, "m_a"] + tc.loc[d, "w_m_b"] * F.loc[d, "m_b"]
        assert l1.loc[d, "raw"] == pytest.approx(expected_r)
        assert l1.loc[d, "shipped"] == pytest.approx(tc.loc[d, "consensus"])
        assert l1.loc[d, "eased"] == pytest.approx(cl.ease(expected_r, tc.loc[d, "consensus"]))


def test_no_future_data_used():
    dates = pd.date_range("2024-08-28", "2024-11-25")
    n = len(dates)
    idx = dates.date
    obs = pd.DataFrame({"tmin": -4.0 + np.sin(np.arange(n) / 5.0)}, index=idx)
    models = {
        "m_a": {L: pd.DataFrame({"tmin": obs["tmin"] + 2.5}, index=idx) for L in cl.v2.sd.LEADS},
        "m_b": {L: pd.DataFrame({"tmin": obs["tmin"] + 1.5 + 0.2 * (np.arange(n) % 3)}, index=idx)
                for L in cl.v2.sd.LEADS},
    }
    base = cl.rows("syn", obs, models, dates, pd.Timestamp("2024-11-01"), winter="2024-25")
    cutoff = pd.Timestamp("2024-11-15")

    # Mutate observations on and after cutoff (2024-11-15); earlier rows (before cutoff) must be identical.
    # For lead L, a target date t uses observations up to t - (L + 1) < t < cutoff.
    obs_later = obs.copy()
    obs_later.loc[obs_later.index >= cutoff.date(), "tmin"] = 40.0
    changed = cl.rows("syn", obs_later, models, dates, pd.Timestamp("2024-11-01"), winter="2024-25")

    b_early = base[base["date"] < cutoff].reset_index(drop=True)
    c_early = changed[changed["date"] < cutoff].reset_index(drop=True)
    pd.testing.assert_frame_equal(b_early, c_early)


def _base_frame(days_per_winter=28, n_stations=6, leads=(1, 2)):
    records = []
    for s in range(n_stations):
        for w, (start, _) in cl.v2.sd.WINTERS.items():
            for d in pd.date_range(start, periods=days_per_winter):
                for lead in leads:
                    records.append((f"st{s}", w, d, lead, -4.0, -4.0, -6.0, -4.4))
    return pd.DataFrame(records, columns=cl.ROW_COLS)


def _mark_map(result):
    return {m["number"]: m["pass"] for m in result["marks"]}


def test_all_marks_pass_on_base_frame():
    res = cl.marks(_base_frame())
    assert res["verdict"] == "PASS"
    assert all(m["pass"] for m in res["marks"])


def test_mark_0_too_little_data():
    # Fewer than 300 freezing rows with B > 0 (42 dates, 6 stations, 1 lead = 252 rows)
    df_few_rows = _base_frame(days_per_winter=21, n_stations=6, leads=(1,))
    res = cl.marks(df_few_rows)
    assert res["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res)[0]

    # Fewer than 40 dates (19 dates per winter = 38 dates, 6 stations, 2 leads = 456 rows)
    df_few_dates = _base_frame(days_per_winter=19, n_stations=6, leads=(1, 2))
    res = cl.marks(df_few_dates)
    assert res["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res)[0]

    # Fewer than 6 stations (28 dates per winter = 56 dates, 5 stations, 2 leads = 560 rows)
    df_few_stations = _base_frame(days_per_winter=28, n_stations=5, leads=(1, 2))
    res = cl.marks(df_few_stations)
    assert res["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res)[0]

    # Freezing rows with B <= 0 do not count toward mark 0
    df_no_b = _base_frame()
    df_no_b["shipped"] = df_no_b["raw"]  # B = 0 everywhere
    res = cl.marks(df_no_b)
    assert res["verdict"] == "TOO LITTLE DATA"
    assert not _mark_map(res)[0]
    assert res["marks"][0]["numbers"]["rows"] == 0


def test_each_mark_1_to_7_failing_alone():
    # Mark 1 fails alone: only 1% improvement (needs >= 2%)
    df1 = _base_frame()
    df1["eased"] = -5.98  # MAE 1.98 vs 2.00 = -1%
    res1 = cl.marks(df1)
    assert res1["verdict"] == "FAIL"
    assert _mark_map(res1) == {0: True, 1: False, 2: True, 3: True, 4: True, 5: True, 6: True, 7: True}

    # Mark 2 fails alone: second winter not lower (eased == shipped in 2025-26)
    df2 = _base_frame()
    df2.loc[df2["winter"] == "2025-26", "eased"] = -6.0
    res2 = cl.marks(df2)
    assert res2["verdict"] == "FAIL"
    assert _mark_map(res2) == {0: True, 1: True, 2: False, 3: True, 4: True, 5: True, 6: True, 7: True}

    # Mark 3 fails alone: on S <= -2.0, eased bias farther from 0 than shipped bias
    df3 = _base_frame()
    df3["low"] = -1.0
    df3["raw"] = -1.0
    df3["shipped"] = -1.9
    df3["eased"] = -1.1
    extra3 = pd.DataFrame([
        ("st0", "2024-25", pd.Timestamp("2024-11-01"), 3, -5.0, -3.0, -4.0, -3.5),
        ("st0", "2024-25", pd.Timestamp("2024-11-02"), 3, -3.0, -3.0, -4.0, -3.5),
    ], columns=cl.ROW_COLS)
    df3 = pd.concat([df3, extra3], ignore_index=True)
    res3 = cl.marks(df3)
    assert res3["verdict"] == "FAIL"
    assert _mark_map(res3) == {0: True, 1: True, 2: True, 3: False, 4: True, 5: True, 6: True, 7: True}

    # Mark 4 fails alone: on station low <= -2.0, eased MAE worse than shipped MAE
    df4 = _base_frame()
    df4["low"] = -1.0
    df4["raw"] = -1.0
    df4["shipped"] = -1.9
    df4["eased"] = -1.1
    extra4 = pd.DataFrame([
        ("st0", "2024-25", pd.Timestamp("2024-11-01"), 3, -5.0, -3.0, -4.0, -3.5),
        ("st0", "2024-25", pd.Timestamp("2024-11-02"), 3, -1.5, -1.0, -3.0, -2.0),
        ("st0", "2024-25", pd.Timestamp("2024-11-03"), 3, -1.5, -1.0, -3.0, -2.0),
    ], columns=cl.ROW_COLS)
    df4 = pd.concat([df4, extra4], ignore_index=True)
    res4 = cl.marks(df4)
    assert res4["verdict"] == "FAIL"
    assert _mark_map(res4) == {0: True, 1: True, 2: True, 3: True, 4: False, 5: True, 6: True, 7: True}

    # Mark 5 fails alone: frost share drops by more than 2 points
    df5 = _base_frame()
    idx5 = df5.index[:30]  # 30 / 672 = 4.46 points drop
    df5.loc[idx5, "low"] = 0.0
    df5.loc[idx5, "raw"] = -0.1
    df5.loc[idx5, "shipped"] = -0.5
    df5.loc[idx5, "eased"] = 0.05
    res5 = cl.marks(df5)
    assert res5["verdict"] == "FAIL"
    assert _mark_map(res5) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: False, 6: True, 7: True}

    # Mark 6 fails alone: one station with >= 30 freezing rows is > 3% worse
    df6 = _base_frame()
    df6.loc[df6["place"] == "st5", "eased"] = -6.1  # +5% worse
    res6 = cl.marks(df6)
    assert res6["verdict"] == "FAIL"
    assert _mark_map(res6) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: True, 6: False, 7: True}

    # Mark 7 fails alone: lower MAE everywhere, higher RMS via one large miss per station
    df7 = _base_frame()
    for s in range(6):
        first_idx = df7.index[df7["place"] == f"st{s}"][0]
        df7.loc[first_idx, "eased"] = -26.0  # err -22, sq 484 -> raises RMS above 2.0
    res7 = cl.marks(df7)
    assert res7["verdict"] == "FAIL"
    assert _mark_map(res7) == {0: True, 1: True, 2: True, 3: True, 4: True, 5: True, 6: True, 7: False}


def test_block_bootstrap_is_repeatable():
    df = _base_frame()
    # Vary errors across dates so the interval is non-degenerate
    rng = np.random.default_rng(123)
    df["eased"] = df["low"] - rng.uniform(0.1, 1.2, size=len(df))
    ci1 = cl.interval(df)
    ci2 = cl.interval(df)
    np.testing.assert_array_equal(ci1, ci2)
    assert ci1[0] < ci1[1] < 0
    # 7-day blocks from 1 Nov: 28 days per winter x 2 winters = 8 blocks, one block per date
    b = cl.v2.blocks(df)
    assert b.nunique() == 8
    assert b.groupby(df["date"]).nunique().max() == 1


def test_run_modes_and_opened_marker(tmp_path, monkeypatch):
    out_dir = tmp_path / "docs"
    cache_dir = tmp_path / "cache"
    reg_file = out_dir / "PREREGISTRATION.md"
    out_dir.mkdir(parents=True)
    reg_file.write_text("fixed rules")

    monkeypatch.setattr(cl, "OUT", out_dir)
    monkeypatch.setattr(cl, "REG", reg_file)
    monkeypatch.setattr(cl, "RESULT", out_dir / "results.md")
    monkeypatch.setattr(cl, "STATE", out_dir / "verdict.json")
    monkeypatch.setattr(cl, "CACHE", cache_dir)

    df = _base_frame()
    monkeypatch.setattr(cl, "seen", lambda: df.assign(place="kitimat", winter=""))
    calls = []
    monkeypatch.setattr(cl, "fresh", lambda: calls.append(1) or df)

    cl.run_seen()
    assert (cache_dir / "seen.csv").exists()
    assert not (cache_dir / "opened").exists()

    cl.run_fresh(again=False)
    assert calls == [1]
    assert (cache_dir / "fresh.csv").exists()
    assert (cache_dir / "opened").exists()
    assert (out_dir / "verdict.json").exists()
    assert (out_dir / "results.md").exists()

    verdict_json = json.loads((out_dir / "verdict.json").read_text())
    assert verdict_json["verdict"] == "PASS"
    assert len(verdict_json["marks"]) == 8

    md = (out_dir / "results.md").read_text()
    assert md.startswith("# Verdict: PASS")
    assert "Report only: seen places (seen, not evidence)" in md
    assert "kitimat" in md
    assert "Report only: nights of -10.0 C (14.0 F) or lower" in md
    assert "Report only: rule activity" in md
    assert "Report only: each station" in md
    assert "Report only: each lead" in md
    assert "## Limits" in md
    assert "\u2014" not in md
    assert all("--" not in line for line in md.splitlines() if not line.startswith(":---"))
    assert "blend" not in md.lower()

    # Second run refused without --again
    with pytest.raises(SystemExit):
        cl.run_fresh(again=False)
    assert calls == [1]

    # Allowed with --again
    cl.run_fresh(again=True)
    assert calls == [1, 1]
