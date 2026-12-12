"""Snow depth test (docs/ALGORITHM.md, pre-registered 12 Dec 2026):
backend/scripts/snow_depth.py. No network: every test runs on made-up inputs."""
import datetime as dt
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

import snow_depth as sd  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import publish as pub  # noqa: E402

NB = " "


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("network used in a test")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)


# --- S0 reproduces the app (ValueText.swift DayRowText.amount and snowDepth) -----

def day(mm, cond, share=None):
    return {"precip_mm": mm, "condition": cond, "snow_share": share}


@pytest.mark.parametrize("d,expected", [
    # NextDayTests.dayAmountsByType
    (day(0, "cloudy"), ("dry", "Dry", None)),
    (day(0.3, "cloudy"), ("rain", f"<1{NB}mm", None)),
    (day(6.4, "rain"), ("rain", f"6{NB}mm", None)),
    (day(11.3, "snow"), ("snow", f"≈11{NB}cm", None)),
    (day(0.3, "snow"), ("snow", f"<1{NB}cm", None)),
    (day(10.1, "mixed"), ("mixed", f"10{NB}mm", None)),
    # NextDayTests.rainAndSnowDaySplitsWithTheSnowShare (11 Dec 2026: 9.5 mm, 0.35 snow)
    (day(9.5, "mixed", 0.35), ("mixed", f"6{NB}mm", f"≈3{NB}cm")),
    (day(11.3, "snow", 0.9), ("snow", f"≈11{NB}cm", None)),
    (day(9.5, "mixed", 1.4), ("mixed", f"10{NB}mm", None)),
    # WidgetTests.betaSnowSplitAndMissingCertainty
    (day(4, "mixed", 0.5), ("mixed", f"2{NB}mm", f"≈2{NB}cm")),
    (day(None, "snow"), ("unknown", "\u2013", None)),
])
def test_app_amount_matches_valuetext_cases(d, expected):
    assert sd.app_amount(d) == expected


def test_snow_depth_in_inches_matches_valuetext():
    assert sd.app_amount(day(25.4, "snow"), "in")[1] == f"≈10.0{NB}in"
    assert sd.app_amount(day(9.5, "mixed", 0.35), "in")[2] == f"≈1.3{NB}in"
    assert sd.snow_depth_text(0.1, "in") == f"<0.1{NB}in"


@pytest.mark.parametrize("d,water", [
    (day(11.3, "snow"), 11.3),            # snow day: the whole amount, 1 mm = 1 cm
    (day(11.3, "snow", 0.9), 11.3),       # the share is ignored on a snow day
    (day(9.5, "mixed", 0.35), 9.5 * 0.35),
    (day(9.5, "mixed", None), 0.0),       # mixed with no share: water only, no depth shown
    (day(9.5, "mixed", 1.4), 0.0),        # a share outside 0 to 1 is not used
    (day(6.4, "rain", 0.1), 0.0),
    (day(3.0, "dry"), 0.0),               # a dry word (chance under 50%): no depth
    (day(0.0, "snow"), 0.0),
    (day(None, "snow"), None),
])
def test_s0_is_the_depth_the_app_shows(d, water):
    got = sd.app_snow_water(d)
    assert got == pytest.approx(water) if water is not None else got is None
    kind, text, snow = sd.app_amount(d)
    if got:  # the number behind the app's text
        assert (snow or text) == sd.snow_depth_text(got)


def test_swift_rounding_halves_away_from_zero():
    assert sd.snow_depth_text(2.5) == f"≈3{NB}cm"
    assert sd.snow_depth_text(0.5) == f"≈1{NB}cm"
    assert sd.snow_depth_text(0.49) == f"<1{NB}cm"


def test_shipped_day_rules():
    # chance 50% or more: the median share of the wet models picks the word
    d = sd.shipped_day(9.54, 50, [0.1, 0.35, 0.9], 1.0, -1.0)
    assert d == {"precip_mm": 9.5, "condition": "mixed", "snow_share": 0.35}
    assert sd.shipped_day(5.0, 80, [0.85, 0.9], None, None)["condition"] == "snow"
    assert sd.shipped_day(5.0, 80, [0.1, 0.2], None, None)["condition"] == "rain"
    # under 50%: a dry word, no share
    assert sd.shipped_day(5.0, 49, [0.9], None, None) == {"precip_mm": 5.0, "condition": "dry", "snow_share": None}
    # no snowfall data: the mean of the high and low (0 or below snow, 2 or above rain)
    assert sd.shipped_day(5.0, 60, [], 1.0, -1.5)["condition"] == "snow"
    assert sd.shipped_day(5.0, 60, [np.nan], 3.0, 1.0)["condition"] == "rain"
    assert sd.shipped_day(5.0, 60, [], 2.0, 1.0)["condition"] == "mixed"
    assert sd.shipped_day(5.0, 60, [], None, None)["condition"] is None
    # negative amounts publish as 0
    assert sd.shipped_day(-0.04, 0, [], None, None)["precip_mm"] == 0.0


def test_shares_and_word_match_hourly_day_condition():
    """model_daily's share and shipped_day's word equal backend/wxc/hourly.py day_condition."""
    date = dt.date(2026, 1, 10)
    start = dt.datetime(2026, 1, 10, 6)
    hours = [start + dt.timedelta(hours=k) for k in range(-6, 30)]
    rng = np.random.default_rng(3)
    sources, payloads = {}, {}
    for i, m in enumerate(["a", "b", "c", "d"]):
        p = rng.uniform(0, 1.2, len(hours)) * (i + 1) / 3
        s = p * rng.uniform(0.0, 1.0) * 0.7 * (1.5 if i == 3 else 1)
        sources[m] = {"cloud": {t.strftime("%Y-%m-%dT%H:00"): 50.0 for t in hours},
                      "precip": {t.strftime("%Y-%m-%dT%H:00"): float(x) for t, x in zip(hours, p)},
                      "snowfall": {t.strftime("%Y-%m-%dT%H:00"): float(x) for t, x in zip(hours, s)}}
        payloads[m] = {"hourly": {"time": [t.strftime("%Y-%m-%dT%H:00") for t in hours],
                                  "precipitation_previous_day1": list(p), "snowfall_previous_day1": list(s),
                                  "temperature_2m_previous_day1": [0.0] * len(hours)}}
    daily = {m: sd.model_daily(pl, leads=[1])[1] for m, pl in payloads.items()}
    pcp = pd.Series({m: d.at[date, "pcp"] for m, d in daily.items()})
    chance = int(round(100 * float((pcp >= cs.WET_MM).mean())))
    want = hr.day_condition(sources, date, chance, None, None)
    got = sd.shipped_day(float(pcp.mean()), chance, [d.at[date, "share"] for d in daily.values()], None, None)
    assert got["condition"] == want["class"]
    assert got["snow_share"] == want["snow_share"]


def test_model_daily_uses_the_06_utc_climate_day_and_22_hours():
    t0 = dt.datetime(2026, 1, 1, 0)
    times = [t0 + dt.timedelta(hours=k) for k in range(72)]
    p = [1.0 if t.hour == 6 and t.day == 2 else 0.1 for t in times]
    s = [0.07] * 72
    pl = {"hourly": {"time": [t.strftime("%Y-%m-%dT%H:00") for t in times],
                     "precipitation_previous_day2": p, "snowfall_previous_day2": s,
                     "temperature_2m_previous_day2": [float(t.hour) for t in times]}}
    d = sd.model_daily(pl, leads=[2])[2]
    jan2 = dt.date(2026, 1, 2)  # 06 UTC 2 Jan to 05 UTC 3 Jan
    assert d.at[jan2, "pcp"] == pytest.approx(1.0 + 23 * 0.1)
    assert d.at[jan2, "snow"] == pytest.approx(24 * 0.07)
    assert d.at[jan2, "share"] == pytest.approx(24 * 0.07 / 0.7 / 3.3)
    # 31 Dec has only 6 hours (00 to 05 UTC 1 Jan): no daily values
    assert np.isnan(d.at[dt.date(2025, 12, 31), "pcp"])
    assert np.isnan(d.at[dt.date(2025, 12, 31), "share"])


def test_share_needs_one_mm_and_is_capped_at_one():
    t0 = dt.datetime(2026, 1, 1, 6)
    times = [t0 + dt.timedelta(hours=k) for k in range(24)]
    mk = lambda p, s: {"hourly": {"time": [t.strftime("%Y-%m-%dT%H:00") for t in times],
                                  "precipitation_previous_day1": [p] * 24, "snowfall_previous_day1": [s] * 24}}
    d = sd.model_daily(mk(0.03, 0.03), leads=[1])[1]  # 0.72 mm: under 1 mm
    assert np.isnan(d.at[dt.date(2026, 1, 1), "share"])
    d = sd.model_daily(mk(0.1, 0.2), leads=[1])[1]    # more snow than water x 0.7: capped
    assert d.at[dt.date(2026, 1, 1), "share"] == 1.0


# --- weights, S1, S2 ---------------------------------------------------------------

def frame(n=120, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.Index(pd.date_range("2025-09-01", periods=n, freq="D").date)
    obs = pd.Series(rng.gamma(1.0, 4.0, n), index=idx)
    P = pd.DataFrame({m: (obs * f + rng.normal(0, s, n)).clip(lower=0)
                      for m, f, s in (("a", 1.0, 1), ("b", 1.3, 3), ("c", 0.8, 2))}, index=idx)
    return P, obs


def test_precip_weights_match_the_shipped_amount():
    P, obs = frame()
    L = 3
    w = sd.precip_weights(P, obs, L)
    amount = sd.weighted(P, w)
    ref = cs.precip_consensus(P, obs, L).consensus
    ok = ref.notna()
    assert ok.sum() > 50
    assert np.allclose(amount[ok], ref[ok])
    # publish._precip on one day with the same MAE
    d = P.index[-1]
    mae = cs._trailing((P.sub(obs, axis=0)).abs(), L, cs.WEIGHT_DAYS, 20).loc[d]
    mm, _ = pub._precip(P.loc[d], {m: {"mae": mae[m]} for m in P.columns})
    assert mm == pytest.approx(amount.loc[d])


def test_precip_weights_use_no_look_ahead():
    P, obs = frame()
    L = 4
    target = P.index[100]
    w1 = sd.precip_weights(P, obs, L).loc[target]
    obs2 = obs.copy()
    later = obs2.index >= P.index[100 - L]  # the issue date and after
    obs2[later] = obs2[later] + 50
    w2 = sd.precip_weights(P, obs2, L).loc[target]
    assert np.allclose(w1, w2)


def test_s1_renormalises_over_models_with_snowfall():
    idx = [dt.date(2026, 1, 1)]
    S = pd.DataFrame({"a": [4.0], "b": [np.nan], "c": [10.0]}, index=idx)
    w = pd.DataFrame({"a": [0.5], "b": [0.3], "c": [0.2]}, index=idx)
    assert sd.weighted(S, w).iloc[0] == pytest.approx((4 * 0.5 + 10 * 0.2) / 0.7)
    S2 = pd.DataFrame({"a": [np.nan], "b": [np.nan], "c": [np.nan]}, index=idx)
    assert np.isnan(sd.weighted(S2, w).iloc[0])


@pytest.mark.parametrize("t,r", [(0.0, 5.0), (3.0, 5.0), (-5.0, 10.0), (-9.0, 10.0), (-2.5, 7.5), (-1.0, 6.0)])
def test_s2_ratio(t, r):
    assert sd.ratio_s2(t) == pytest.approx(r)


def test_station_methods_end_to_end():
    """S0 from the shipped fields, S1 from snowfall with the same weights, S2 = S0 x ratio / 10."""
    rng = np.random.default_rng(5)
    days = pd.date_range("2025-09-01", "2025-12-31", freq="D")
    hours = pd.date_range(days[0], days[-1] + pd.Timedelta(hours=29), freq="h")
    obs = pd.DataFrame(index=days.date)
    obs["pcp"] = rng.gamma(1.0, 5.0, len(days))
    obs["tmax"] = rng.normal(2, 2, len(days))
    obs["tmin"] = obs["tmax"] - 5
    models = {}
    for i, m in enumerate(("a", "b", "c")):
        p = rng.gamma(0.5, 0.5, len(hours)) * (1 + i / 4)
        t = rng.normal(-1, 3, len(hours))
        s = np.where(t < 0, p / 0.7 * 0.7, 0.0)  # snowfall cm = water mm when cold (1 cm per 1.43 mm x 0.7)
        pl = {"hourly": {"time": [x.strftime("%Y-%m-%dT%H:00") for x in hours]}}
        for L in sd.LEADS:
            pl["hourly"][f"precipitation_previous_day{L}"] = list(p)
            pl["hourly"][f"snowfall_previous_day{L}"] = list(s)
            pl["hourly"][f"temperature_2m_previous_day{L}"] = list(t)
        models[m] = sd.model_daily(pl)
    out = sd.station_methods(obs, models)
    late = out[(out["date"] >= dt.date(2025, 11, 15)) & out["S0"].notna() & out["S1"].notna()]
    assert len(late) > 100
    for x in late.itertuples():
        assert x.S0 == pytest.approx(sd.app_snow_water({"precip_mm": x.precip_mm, "condition": x.condition,
                                                        "snow_share": x.snow_share}))
        if x.high is not None and x.low is not None:
            assert x.S2 == pytest.approx(x.S0 * sd.ratio_s2((x.high + x.low) / 2) / 10)
        assert x.S1 >= 0


# --- scoring and the pass rule ---------------------------------------------------

def rows(stations=("x", "y"), n_weeks=10, s1_bonus=1.0, seed=1):
    rng = np.random.default_rng(seed)
    out = []
    for st in stations:
        for w, (a, _) in sd.WINTERS.items():
            for k in range(n_weeks * 7):
                d = a + dt.timedelta(days=k)
                truth = float(rng.choice([0, 0, 2, 5, 12]))
                for lead in sd.LEADS:
                    s0 = max(truth + rng.normal(0, 3), 0)
                    s1 = max(truth + rng.normal(0, 3) * max(1 - s1_bonus / 3, 0.05), 0)
                    out.append({"station": st, "winter": w, "date": d, "lead": lead, "truth": truth,
                                "S0": s0, "S1": s1, "S2": s0})
    return pd.DataFrame(out)


def test_scored_days_rule():
    r = pd.DataFrame([
        {"truth": 0.0, "S0": 0.0, "S1": 0.5, "S2": 0.0},   # nothing at 1 cm: not scored
        {"truth": 1.0, "S0": 0.0, "S1": 0.0, "S2": 0.0},   # truth 1 cm
        {"truth": 0.0, "S0": 1.2, "S1": 0.0, "S2": 0.0},   # S0 1 cm
        {"truth": 0.0, "S0": 0.0, "S1": 3.0, "S2": 0.0},   # S1 1 cm
        {"truth": np.nan, "S0": 5.0, "S1": 3.0, "S2": 0.0},  # no truth
        {"truth": 4.0, "S0": 5.0, "S1": np.nan, "S2": 0.0},  # no S1
        {"truth": 0.0, "S0": 0.0, "S1": 0.0, "S2": 9.0},   # S2 does not pick days
    ])
    assert len(sd.scored(r)) == 3


def test_bootstrap_is_seeded_and_zero_for_identical_methods():
    r = sd.scored(rows())
    a = sd.bootstrap_diff(r)
    assert a == sd.bootstrap_diff(r)
    assert a[1] <= a[0] <= a[2]
    same = r.assign(err_S1=r["err_S0"])
    assert sd.bootstrap_diff(same) == (0.0, 0.0, 0.0)


def test_week_blocks():
    assert sd.week_of(dt.date(2024, 11, 1)) == 0
    assert sd.week_of(dt.date(2024, 11, 8)) == 1
    assert sd.week_of(dt.date(2025, 11, 7)) == 0
    assert sd.winter_of(dt.date(2025, 4, 1)) is None


def test_verdict_pass_and_each_way_to_fail():
    r = sd.scored(rows(s1_bonus=2.5))
    v = sd.verdict(r)
    assert v["pass"] and all(v["parts"].values())
    # S1 worse: interval not below 0
    v = sd.verdict(sd.scored(rows(s1_bonus=-3)))
    assert not v["pass"] and not v["parts"]["interval_below_0"]
    # one station-winter worse by more than 0.5 cm fails the rule even when the pool wins
    r = sd.scored(rows(stations=("x", "y", "z", "q"), s1_bonus=2.5))
    bad = (r["station"] == "z") & (r["winter"] == "2025-26")
    r.loc[bad, "err_S1"] = r.loc[bad, "err_S0"].abs() + 0.6
    v = sd.verdict(r)
    assert not v["parts"]["no_station_worse_by_0_5"] and not v["pass"]
    assert v["worst_station"]["station"] == "z"


def test_big_miss_and_snow_days_shown():
    r = sd.scored(pd.DataFrame([
        {"truth": 10.0, "S0": 4.0, "S1": 9.0, "S2": 4.0},
        {"truth": 2.0, "S0": 2.0, "S1": 0.0, "S2": 2.0},
        {"truth": 0.0, "S0": 6.0, "S1": 0.0, "S2": 6.0},
    ]))
    s = sd.summary(r)
    assert s["S0"]["big_miss"] == pytest.approx(2 / 3)
    assert s["S1"]["big_miss"] == 0
    assert s["S0"]["snow_days_shown"] == 1.0
    assert s["S1"]["snow_days_shown"] == 0.5


# --- truth, stations, cost ------------------------------------------------------------

def test_qualifies_on_80_percent_of_winter_days():
    days = sd.winter_days()
    assert len(days) == 302
    obs = pd.DataFrame({"snow": np.nan}, index=days)
    obs.iloc[: int(0.8 * 302) + 1, 0] = 0.0
    assert sd.qualifies(obs)
    obs.iloc[: int(0.8 * 302) - 1, 0] = 0.0
    obs.iloc[int(0.8 * 302) - 1:, 0] = np.nan
    assert not sd.qualifies(obs)


def test_candidates_screen():
    samples = {d: [{"CLIMATE_IDENTIFIER": "A", "TOTAL_SNOW": 0}, {"CLIMATE_IDENTIFIER": "B", "TOTAL_SNOW": None}]
               for d in sd.SAMPLE_DAYS[:6]}
    samples[sd.SAMPLE_DAYS[6]] = [{"CLIMATE_IDENTIFIER": "B", "TOTAL_SNOW": 1}]
    assert sd.candidates(samples) == ["A"]


def test_parse_station_and_dms():
    payload = {"features": [{"properties": {"LOCAL_DATE": "2025-01-02 00:00:00", "TOTAL_SNOW": 4,
                                            "TOTAL_PRECIPITATION": 3.2, "MAX_TEMPERATURE": -1,
                                            "MIN_TEMPERATURE": -6, "SNOW_ON_GROUND": 20}}]}
    o = sd.parse_station(payload)
    assert o.loc[dt.date(2025, 1, 2)].to_dict() == {"snow": 4, "pcp": 3.2, "tmax": -1, "tmin": -6, "sog": 20}
    lat, lon, elev = sd.station_coords({"LATITUDE": 542807000, "LONGITUDE": -1283442000, "ELEVATION": "217.30"})
    assert (round(lat, 4), round(lon, 4), elev) == (54.4686, -128.5783, 217.3)


def test_weighted_cost_matches_open_meteo_headers():
    a, b = dt.date(2024, 8, 28), dt.date(2025, 4, 1)
    assert sd.weighted_cost(15, a, b) == pytest.approx(23.25)
    assert sd.weighted_cost(5, a, b) == pytest.approx(7.75)
    assert sd.weighted_cost(4, dt.date(2024, 12, 1), dt.date(2024, 12, 3)) == 1.0


def test_fetch_spans_cover_the_warm_up():
    for w, (a, b) in sd.fetch_spans().items():
        start, end = sd.WINTERS[w]
        assert (start - a).days == sd.WARMUP_DAYS - 1 == cs.WEIGHT_DAYS + max(sd.LEADS)
        assert b == end + dt.timedelta(days=1)
    assert sd.model_span("ecmwf_ifs", sd.fetch_spans()["2024-25"]) is None
    assert sd.model_span("ecmwf_aifs025_single", sd.fetch_spans()["2024-25"])[0] == dt.date(2025, 2, 17)


def test_fetch_refuses_over_budget(monkeypatch, tmp_path):
    monkeypatch.setattr(sd, "CACHE", tmp_path)
    meta = {"X": {"LATITUDE": 542807000, "LONGITUDE": -1283442000, "ELEVATION": "217"}}
    with pytest.raises(SystemExit):
        sd.fetch_models(["X"], meta, budget=100)


def test_throttle_keeps_a_minute_under_budget():
    t = [0.0]
    waits = []
    clock = lambda: t[0]

    def pause(s):
        waits.append(s)
        t[0] += s
    recent = []
    for _ in range(25):
        sd.throttle(recent, 23.25, clock, pause)
    assert waits and sum(c for _, c in recent) <= sd.MINUTE_BUDGET


# --- report only ------------------------------------------------------------------------

def test_precip_misses():
    r = pd.DataFrame([
        {"winter": "2025-26", "lead": 3, "precip_mm": 25.0, "truth_pcp": 12.0},   # over by 13
        {"winter": "2025-26", "lead": 4, "precip_mm": 2.0, "truth_pcp": 14.0},    # under by 12
        {"winter": "2025-26", "lead": 5, "precip_mm": 6.0, "truth_pcp": 5.0},
        {"winter": "2025-26", "lead": 5, "precip_mm": 9.0, "truth_pcp": 0.4},     # dry at the station: left out
        {"winter": "2025-26", "lead": 2, "precip_mm": 40.0, "truth_pcp": 5.0},    # day 2: left out
    ])
    big, bias = sd.precip_misses(r)
    tot = big[big["lead"] == "3-5"].iloc[0]
    assert tot["days"] == 3
    assert tot["miss_10mm"] == pytest.approx(2 / 3)
    assert tot["over_10mm"] == pytest.approx(1 / 3) and tot["under_10mm"] == pytest.approx(1 / 3)
    t = bias[(bias["binned_by"] == "truth") & (bias["amount_mm"] == "10-20")].iloc[0]
    assert t["days"] == 2 and t["mean_error"] == pytest.approx(0.5)


def test_sog_rise():
    sog = pd.Series([10, 14, 12, np.nan, 20], index=pd.date_range("2026-01-01", periods=5).date, dtype=float)
    nxt = sd.sog_rise(sog, "next")
    same = sd.sog_rise(sog, "same")
    assert list(nxt.iloc[:2]) == [4, 0] and np.isnan(nxt.iloc[2])
    assert np.isnan(same.iloc[0]) and list(same.iloc[1:3]) == [4, 0]


def test_kitimat_case_waits_for_truth():
    obs = pd.DataFrame({"pcp": [1.0], "sog": [5.0], "snow": [np.nan]}, index=[dt.date(2026, 12, 12)])
    lines = sd.kitimat_case(None, None, obs, obs)
    assert any("No station truth for 2026-12-16" in x for x in lines)
    obs.loc[dt.date(2026, 12, 16)] = [3.0, 9.0, np.nan]
    lines = sd.kitimat_case(None, None, obs, obs)
    assert any("no 12 Dec store" in x for x in lines)


def test_merge_hourly_takes_snowfall_from_the_download():
    cached = [{"hourly": {"time": ["2026-01-01T00:00", "2026-01-01T01:00"],
                          "precipitation_previous_day1": [1.0, 2.0], "temperature_2m_previous_day1": [0.0, -1.0],
                          "precipitation_previous_day7": [9.0, 9.0]}}]
    snow = {"hourly": {"time": ["2026-01-01T01:00"], "snowfall_previous_day1": [0.5]}}
    m = sd.merge_hourly(cached, snow)["hourly"]
    assert m["time"] == ["2026-01-01T01:00"]
    assert m["precipitation_previous_day1"] == [2.0] and m["snowfall_previous_day1"] == [0.5]


# --- amendment (lead, 12 Dec 2026): stations on the 06 to 06 UTC day ----------

def test_winter_hours():
    assert sd.winter_hours("2024-25") == 151 * 24 == 3624
    assert sd.winter_hours("2025-26") == 3624


def test_count_readings_counts_hours_with_a_measured_value():
    f = lambda t, **v: {"properties": {"LOCAL_DATE": t, **v}}
    feats = [f("2024-11-01 00:00:00", TEMP=1.0),
             f("2024-11-01 01:00:00", TEMP=None, PRECIP_AMOUNT=0.0),
             f("2024-11-01 01:00:00", TEMP=2.0),                 # same hour twice: once
             f("2024-11-01 02:00:00", TEMP=None, WIND_SPEED=None),  # a record with nothing measured
             f("2025-04-01 00:00:00", TEMP=3.0)]                 # outside the winter
    assert sd.count_readings(feats, "2024-25") == 2


def test_keeps_hourly_needs_both_winters():
    assert sd.keeps_hourly({"2024-25": 0.8, "2025-26": 0.95})
    assert not sd.keeps_hourly({"2024-25": 0.79, "2025-26": 1.0})
    assert not sd.keeps_hourly({"2025-26": 1.0})


def test_hourly_coverage_skips_the_full_download_when_the_count_is_short(monkeypatch, tmp_path):
    monkeypatch.setattr(sd, "CACHE", tmp_path)
    calls = []

    def fake(url):
        calls.append(url)
        return {"numberMatched": 1000, "features": []}
    monkeypatch.setattr(sd, "eccc_get", fake)
    assert sd.hourly_coverage("X", "2024-25") == pytest.approx(1000 / 3624)
    assert len(calls) == 1 and "limit=1" in calls[0]
    assert sd.hourly_coverage("X", "2024-25") == pytest.approx(1000 / 3624)  # cached
    assert len(calls) == 1


def test_pacer_hour_and_day_budgets():
    t = [dt.datetime(2026, 12, 12, 5, 50, tzinfo=dt.timezone.utc)]
    waits = []

    def pause(s):
        waits.append(s)
        t[0] += dt.timedelta(seconds=s)
    p = sd.Pacer({"2026-12-12T05": 4400.0}, now=lambda: t[0], pause=pause)
    p.take(23.25)                       # 4423.25: fits
    p.take(23.25)                       # 4446.5
    p.take(23.25)                       # 4469.75
    p.take(23.25)                       # 4493.0
    assert not waits
    p.take(23.25)                       # would pass 4,500: waits for 06 UTC
    assert waits and t[0].hour == 6 and p.spent["2026-12-12T06"] == 23.25
    q = sd.Pacer({"2026-12-12T01": 4500.0, "2026-12-12T02": 4490.0}, now=lambda: t[0], pause=pause)
    with pytest.raises(SystemExit):
        q.take(23.25)                   # the UTC day would pass 9,000


def test_without_mf_pairs_on_the_registered_days():
    r = sd.scored(pd.DataFrame([
        {"station": "x", "date": dt.date(2025, 1, 1), "lead": 1, "truth": 10.0, "S0": 4.0, "S1": 6.0, "S2": 4.0,
         "condition": "mixed"},
        {"station": "x", "date": dt.date(2025, 1, 2), "lead": 1, "truth": 0.0, "S0": 2.0, "S1": 0.0, "S2": 2.0,
         "condition": "mixed"},
    ]))
    nomf = pd.DataFrame([
        {"station": "x", "date": dt.date(2025, 1, 1), "lead": 1, "S0": 10.0, "S1": 8.0, "condition": "snow"},
        {"station": "x", "date": dt.date(2025, 1, 2), "lead": 1, "S0": 2.0, "S1": 0.0, "condition": "mixed"},
    ])
    m = sd.without_mf(r, nomf)
    assert m["days"] == 2 and m["word_changed"] == 0.5
    assert m["S0_with"]["mae"] == pytest.approx(4.0) and m["S0_without"]["mae"] == pytest.approx(1.0)
    assert m["S1_minus_S0_with"] == pytest.approx((4 - 6 + 0 - 2) / 2)
    assert m["S1_minus_S0_without"] == pytest.approx((2 - 0 + 0 - 2) / 2)
