"""Offline unit tests for rule W (pre-registered 14 Dec 2026, docs/ALGORITHM.md)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts"))
import now_rain_warm as w  # noqa: E402

WARM = (1.5, 0.5, 61)
COLD = (-0.5, 0.5, 61)


def switches(**changes):
    args = dict(
        falling=True,
        baseline="snow",
        air=0.0,
        models=[WARM] * 5,
        issued=8400,
        observed=7200,  # exactly 20 minutes old
        bucket_1h_mm=0.2,
        depth_change_cm=0.0,
        airport=False,
    )
    return w.warm_nose_switch(**(args | changes))


def test_air_boundary_minus_0_1_blocks_and_0_0_passes():
    assert switches(air=0.0)
    assert switches(air=0.1)
    assert not switches(air=-0.1)
    assert not switches(air=None)
    assert not switches(air=float("nan"))
    assert not switches(air=True)


@pytest.mark.parametrize("change", [
    dict(falling=False),
    dict(falling=None),
    dict(baseline="mixed"),
    dict(baseline="rain"),
    dict(baseline=None),
])
def test_falling_and_baseline_gates(change):
    assert switches()
    assert not switches(**change)


def test_four_valid_models_blocks_five_passes():
    assert not switches(models=[WARM] * 4 + [(None, 0.5, 61), (float("nan"), 0.5, 61)])
    assert switches(models=[WARM] * 5 + [(None, 0.5, 61)] * 4)


def test_median_boundary_0_9_blocks_and_1_0_passes():
    # Five positive models: median 0.9 blocks, median 1.0 passes.
    assert not switches(models=[(0.5, 0.5, 61), (0.8, 0.5, 61), (0.9, 0.5, 61), (2.0, 0.5, 61), (3.0, 0.5, 61)])
    assert switches(models=[(0.5, 0.5, 61), (0.8, 0.5, 61), (1.0, 0.5, 61), (2.0, 0.5, 61), (3.0, 0.5, 61)])
    # Even count (6): median is mean of 3rd and 4th: (0.8 + 1.0)/2 = 0.9 blocks; (1.0 + 1.0)/2 = 1.0 passes.
    assert not switches(models=[(0.2, 0.5, 61), (0.5, 0.5, 61), (0.8, 0.5, 61),
                                (1.0, 0.5, 61), (2.0, 0.5, 61), (3.0, 0.5, 61)])
    assert switches(models=[(0.2, 0.5, 61), (0.5, 0.5, 61), (1.0, 0.5, 61),
                            (1.0, 0.5, 61), (2.0, 0.5, 61), (3.0, 0.5, 61)])


@pytest.mark.parametrize("n,above,expected", [
    (5, 3, False), (5, 4, True),
    (6, 3, False), (6, 4, True),
    (7, 4, False), (7, 5, True),
    (8, 5, False), (8, 6, True),
    (9, 5, False), (9, 6, True),
])
def test_two_thirds_above_zero_rule(n, above, expected):
    # Ensure median >= 1.0 in every case so only the two-thirds gate decides.
    models = [(2.0, 0.5, 61)] * above + [(-0.2, 0.5, 61)] * (n - above)
    assert switches(models=models) is expected


def test_exactly_zero_t925_does_not_count_as_above_zero():
    # 5 valid models: 3 at +2.0, 1 at 0.0, 1 at -0.1 -> median +2.0, only 3/5 > 0 -> blocks.
    models = [(2.0, 0.5, 61)] * 3 + [(0.0, 0.5, 61), (-0.1, 0.5, 61)]
    assert not switches(models=models)
    # Bump 0.0 to 0.01 -> 4/5 > 0 -> passes.
    models[3] = (0.01, 0.5, 61)
    assert switches(models=models)


def test_live_veto_air_freshness():
    assert switches(issued=8400, observed=7200)   # 20 min exact
    assert switches(issued=8400, observed=8400)   # 0 s
    assert not switches(issued=8400, observed=7199)  # 20 min 1 s stale
    assert not switches(issued=8400, observed=8401)  # future timestamp
    assert not switches(issued=8400, observed=None)
    assert not switches(issued=None, observed=7200)


def test_live_veto_tipping_bucket_latest_hour():
    assert switches(bucket_1h_mm=0.2)
    assert switches(bucket_1h_mm=1.4)
    assert not switches(bucket_1h_mm=0.19)
    assert not switches(bucket_1h_mm=0.0)
    assert not switches(bucket_1h_mm=None)
    assert not switches(bucket_1h_mm=float("nan"))


def test_live_veto_snow_depth_rise():
    assert switches(depth_change_cm=None)   # missing depth sensor does not veto
    assert switches(depth_change_cm=-1.0)
    assert switches(depth_change_cm=0.0)
    assert switches(depth_change_cm=0.9)
    assert not switches(depth_change_cm=1.0)
    assert not switches(depth_change_cm=3.0)


@pytest.mark.parametrize("code", [56, 57, 66, 67])
def test_live_veto_wet_model_freezing_code(code):
    # Wet model (>= 0.2 mm) with freezing code blocks even when its T925 is warm or None.
    assert not switches(models=[WARM] * 5 + [(2.0, 0.2, code)])
    assert not switches(models=[WARM] * 5 + [(None, 0.2, code)])
    # Dry model (< 0.2 mm) or missing precip with freezing code does not block.
    assert switches(models=[WARM] * 5 + [(2.0, 0.19, code)])
    assert switches(models=[WARM] * 5 + [(2.0, None, code)])


@pytest.mark.parametrize("code", [None, 0, 51, 61, 65, 71, 75, 85])
def test_live_non_freezing_codes_do_not_block(code):
    assert switches(models=[WARM] * 5 + [(2.0, 1.0, code)])


def test_airport_form_omits_live_vetoes_only():
    models = [(2.0, 1.0, 66)] * 5
    assert w.warm_nose_switch(
        falling=True, baseline="snow", air=0.0, models=models,
        issued=None, observed=None, bucket_1h_mm=0.0, depth_change_cm=5.0,
        airport=True,
    )
    assert not w.warm_nose_switch(
        falling=True, baseline="snow", air=-0.1, models=models, airport=True,
    )
    assert not w.warm_nose_switch(
        falling=True, baseline="snow", air=0.0, models=models[:4], airport=True,
    )


def test_winter_gates_w_boundaries():
    # Wa: rain >= 2 * lost; Wb: lost <= 3% of baseline; Wc: rain >= 10
    assert w.winter_gates_w(10, 5, 200) == (True, True, True)
    assert w.winter_gates_w(9, 5, 200) == (False, True, False)
    assert w.winter_gates_w(10, 6, 200) == (False, True, True)
    assert w.winter_gates_w(10, 3, 100) == (True, True, True)
    assert w.winter_gates_w(10, 3, 99) == (True, False, True)
    assert w.winter_gates_w(10, 0, 0) == (True, False, True)


def test_is_mixed():
    assert w.is_mixed("Rain,Snow")
    assert w.is_mixed("Light Drizzle,Ice Pellets")
    assert not w.is_mixed("Rain,Fog")
    assert not w.is_mixed("Snow,Fog")
    assert not w.is_mixed("Freezing Rain")
    assert not w.is_mixed(None)


def test_build_report_void_when_fewer_than_three_stations_have_descriptions():
    def make_df(has_desc: bool):
        idx = pd.date_range("2024-11-01", periods=2, freq="h", tz="UTC")
        if has_desc:
            recs = [
                dict(absent=False, truth="snow", WEATHER_ENG_DESC="Snow", TEMP=-1.0, tw=-1.1,
                     baseline=True, rain=False, snow=True, mixed=False, falling=True,
                     valid_t925=8, t925_median=-2.0, t925_above_zero=0, switch=False),
                dict(absent=False, truth="precip", WEATHER_ENG_DESC="Rain", TEMP=0.1, tw=0.0,
                     baseline=True, rain=True, snow=False, mixed=False, falling=True,
                     valid_t925=8, t925_median=2.0, t925_above_zero=8, switch=True),
            ]
        else:
            recs = [
                dict(absent=False, truth=None, WEATHER_ENG_DESC="NA", TEMP=0.0, tw=0.0,
                     baseline=True, rain=False, snow=False, mixed=False, falling=False,
                     valid_t925=8, t925_median=2.0, t925_above_zero=8, switch=False),
                dict(absent=False, truth=None, WEATHER_ENG_DESC="NA", TEMP=0.0, tw=0.0,
                     baseline=True, rain=False, snow=False, mixed=False, falling=False,
                     valid_t925=8, t925_median=2.0, t925_above_zero=8, switch=False),
            ]
        return pd.DataFrame(recs, index=idx), {m: (0, 2, "2024-11-01 00:00", "none") for m in w.POOL}

    # Only 2 stations have descriptions -> VOID
    data = {
        winter: {
            cid: make_df(i < 2)
            for i, (cid, _) in enumerate(w.STATIONS)
        }
        for winter in w.WINTERS
    }
    md = w.build_report(data)
    assert md.startswith("VOID\n")
    assert "Dropped stations" in md
    assert "Victoria Int'l A" in md
    assert "Castlegar A" in md
    assert "Kamloops A" in md


def test_airport_winter_synthetic(tmp_path):
    winter = "2024-25"
    cid = "1100031"
    eccc_file = tmp_path / f"{cid}_{winter}.json"
    eccc_file.write_text(json.dumps([
        {"UTC_DATE": "2024-11-01T00:00:00", "TEMP": 0.0, "RELATIVE_HUMIDITY": 100, "WEATHER_ENG_DESC": "Rain"},
        {"UTC_DATE": "2024-11-01T01:00:00", "TEMP": -0.1, "RELATIVE_HUMIDITY": 100, "WEATHER_ENG_DESC": "Rain"},
        {"UTC_DATE": "2024-11-01T02:00:00", "TEMP": 0.0, "RELATIVE_HUMIDITY": 100, "WEATHER_ENG_DESC": "Snow"},
    ]))
    om_file = tmp_path / f"om_{cid}_{winter}.json"
    hourly_payload = {"time": ["2024-11-01T00:00", "2024-11-01T01:00", "2024-11-01T02:00"]}
    for i, m in enumerate(w.POOL):
        am = w.DOCS_IDS.get(m, m)
        if m == "ecmwf_ifs":
            hourly_payload[f"temperature_925hPa_{am}"] = [None, None, None]
        else:
            hourly_payload[f"temperature_925hPa_{am}"] = [1.5, 1.5, -1.5]
    om_file.write_text(json.dumps({"hourly": hourly_payload}))

    rows, missing = w.airport_winter(
        cid, winter,
        eccc_path_fn=lambda c, win: eccc_file,
        om_path_fn=lambda c, win: om_file,
    )
    assert bool(rows.loc["2024-11-01 00:00:00+00:00", "switch"]) is True   # air 0.0, T925 +1.5
    assert bool(rows.loc["2024-11-01 01:00:00+00:00", "switch"]) is False  # air -0.1 blocks
    assert bool(rows.loc["2024-11-01 02:00:00+00:00", "switch"]) is False  # T925 -1.5 blocks
    assert missing["ecmwf_ifs"][0] == len(rows)


def test_build_report_pass_and_fail_verdicts_and_style():
    def make_df(n_rain_sw: int, n_snow_lost: int, n_snow_keep: int):
        total = n_rain_sw + n_snow_lost + n_snow_keep
        idx = pd.date_range("2024-11-01", periods=total, freq="h", tz="UTC")
        recs = (
            [dict(absent=False, truth="precip", WEATHER_ENG_DESC="Rain", TEMP=0.1, tw=0.0,
                  baseline=True, rain=True, snow=False, mixed=False, falling=True,
                  valid_t925=8, t925_median=2.0, t925_above_zero=8, switch=True)] * n_rain_sw
            + [dict(absent=False, truth="snow", WEATHER_ENG_DESC="Snow", TEMP=0.1, tw=0.0,
                    baseline=True, rain=False, snow=True, mixed=False, falling=True,
                    valid_t925=8, t925_median=2.0, t925_above_zero=8, switch=True)] * n_snow_lost
            + [dict(absent=False, truth="snow", WEATHER_ENG_DESC="Snow", TEMP=-1.0, tw=-1.1,
                    baseline=True, rain=False, snow=True, mixed=False, falling=True,
                    valid_t925=8, t925_median=-2.0, t925_above_zero=0, switch=False)] * n_snow_keep
        )
        return pd.DataFrame(recs, index=idx), {m: (0, total, "2024-11-01 00:00", "none") for m in w.POOL}

    # Passing case across 5 stations pooled: 10 rain, 2 snow lost out of 200 baseline (1.0%).
    data_pass = {
        winter: {
            cid: make_df(2, 0 if i > 1 else 1, 39)
            for i, (cid, _) in enumerate(w.STATIONS)
        }
        for winter in w.WINTERS
    }
    md_pass = w.build_report(data_pass)
    assert md_pass.startswith("PASS\n")
    assert "\u2014" not in md_pass
    assert "--" not in md_pass.replace("--test all", "").replace("--fetch", "").replace("--test unseen", "").replace("--test kitimat", "")

    # Failing Wc: only 5 rain corrections (< 10) in 2025-26.
    data_fail = {
        "2024-25": data_pass["2024-25"],
        "2025-26": {cid: make_df(1, 0, 39) for cid, _ in w.STATIONS},
    }
    md_fail = w.build_report(data_fail)
    assert md_fail.startswith("FAIL\n")
    assert "| Wc | 2025-26 (pooled) | 5 corrected rain hours (need >= 10) | FAIL |" in md_fail

