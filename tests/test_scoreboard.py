"""backend/scripts/scoreboard.py: day and lead alignment, the window rule, no look-ahead, the same days for everyone."""
import gzip
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend" / "scripts"), str(ROOT / "backend")]
import nbe  # noqa: E402
import scoreboard as sb  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "nbe"
MODELS = ["a", "b", "c", "d"]
FIRST = pd.Timestamp("2025-08-20")


def sample(days=150, stations=("S1", "S2"), seed=0) -> sb.Data:
    """Made-up weather: high at 21 UTC, low at 13 UTC of every day, so the window rule keeps all days."""
    rng, f, t, h = np.random.default_rng(seed), [], [], []
    dates = pd.date_range(FIRST, periods=days)
    for s in stations:
        high = 10 + 8 * np.sin(np.arange(days) / 9) + rng.normal(0, 2, days)
        low = high - 7 - rng.random(days)
        t.append(pd.DataFrame({"station": s, "date": dates, "tmax": high, "tmin": low, "pcp": rng.choice([0.0, 4.0], days)}))
        for lead in sb.LEADS:
            for i, m in enumerate(MODELS):
                f.append(pd.DataFrame({"station": s, "date": dates, "model": m, "lead": lead, "pcp": rng.choice([0.0, 3.0], days),
                                       "tmax": high + i - 1 + rng.normal(0, 1 + i / 2, days), "tmin": low - i + rng.normal(0, 1 + i / 2, days)}))
        hour = pd.date_range(FIRST + pd.Timedelta(hours=7), periods=24 * days, freq="h")
        temp = np.repeat((high + low) / 2, 24)
        temp[14::24], temp[6::24] = high, low                       # 7 + 14 = 21 UTC, 7 + 6 = 13 UTC
        h.append(pd.DataFrame({"station": s, "hour_utc": hour, "obs_temp": temp}))
    return sb.Data(*(pd.concat(x, ignore_index=True) for x in (f, t, h)))


def made_up(name="Other", drop=()) -> sb.Competitor:
    """A competitor that is always 1 deg too warm, without the days in drop."""
    def forecasts(data):
        d = data.truth.merge(pd.DataFrame({"lead": sb.LEADS}), "cross").rename(columns={"date": "day"})
        d = d[~d.day.isin(drop)]
        return d.assign(high=d.tmax + 1, low=d.tmin + 1, issued=d.day - pd.to_timedelta(d.lead, unit="D"))
    return sb.Competitor(name, "made up for a test", forecasts)


SOURCES = [c for c in sb.COMPETITORS if not c.name.startswith("NBM")]


# --- day and lead ------------------------------------------------------------

@pytest.fixture(scope="module")
def bulletins(tmp_path_factory):
    folder = tmp_path_factory.mktemp("nbe")
    for p in FIXTURES.glob("*.txt"):
        (folder / f"{p.name}.gz").write_bytes(gzip.compress(p.read_bytes()))
    d, files = nbe.read_archive(folder, {"CYXT": -6})
    return sb.Data(pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), {"1068134": "CYXT"}, d, files)


def value(data, competitor, day, lead, which):
    d = sb.collect(competitor, data)
    d = d[(d.day == pd.Timestamp(day)) & (d.lead == lead) & (d.value == which)]
    return [round(x * 1.8 + 32, 6) for x in d.forecast]


def test_nbm_takes_the_evening_00z_run_for_the_high_and_18z_for_the_low(bulletins):
    """Issue day 10 January 2026, values read by hand (deg F). 00Z of 11 Jan: TXN 41 40| 42 41| 44 40| 43 32| 36.
    18Z of 10 Jan: 38| 41 40| 42 40| 43 40| 42 32. 12Z of 10 Jan: 38| 41 39| 42 40| 43 40| 42 32."""
    main, noon = sb.COMPETITORS[:2]
    assert [value(bulletins, main, f"2026-01-{10 + n}", n, "high") for n in sb.LEADS] == [[41], [42], [44], [36]]
    assert [value(bulletins, main, f"2026-01-{10 + n}", n, "low") for n in sb.LEADS] == [[38], [40], [40], [32]]
    assert [value(bulletins, noon, f"2026-01-{10 + n}", n, "high") for n in sb.LEADS] == [[41], [42], [43], [36]]
    assert [value(bulletins, noon, f"2026-01-{10 + n}", n, "low") for n in sb.LEADS] == [[38], [39], [40], [32]]


def test_nbm_across_the_year_end(bulletins):
    main, noon = sb.COMPETITORS[:2]
    assert value(bulletins, main, "2025-12-24", 1, "high") == [17]  # the 00Z run of 24 December is the evening of the 23rd
    assert value(bulletins, main, "2025-12-28", 5, "high") == [37]
    assert value(bulletins, noon, "2026-12-29", 5, "low") == [33]
    assert set(sb.collect(noon, bulletins).day.dt.year) == {2026, 2027}


def test_why_nbm_is_missing(bulletins):
    bulletins.files[pd.Timestamp("2026-01-12 18:00").to_pydatetime()] = "damaged"
    rows = pd.DataFrame({"station": ["X", "1068134", "1068134", "1068134"], "lead": 1, "value": ["high", "high", "low", "high"],
                         "day": pd.to_datetime(["2026-01-11", "2026-01-13", "2026-01-13", "2026-01-11"])})
    assert sb.COMPETITORS[0].why(bulletins, rows).tolist() == [
        "bulletin name of the station not confirmed", "bulletin not saved", "bulletin damaged", "value missing in the bulletin"]


def test_a_forecast_from_after_its_issue_day_is_refused():
    data = sample(5)
    ok = made_up()
    for bad, text in ((lambda d: ok.forecasts(d).assign(issued=lambda x: x.issued + pd.Timedelta(hours=30)), "issued later"),
                      (lambda d: pd.concat([ok.forecasts(d)] * 2), "two forecasts"),
                      (lambda d: ok.forecasts(d).drop(columns="issued"), "no column issued")):
        with pytest.raises(ValueError, match=text):
            sb.collect(sb.Competitor("Bad", "made up", bad), data)
    with pytest.raises(ValueError, match="licence"):
        sb.collect(sb.Competitor("Bad", "", ok.forecasts), data)
    assert len(sb.collect(ok, data)) == 5 * 2 * len(sb.LEADS) * 2


# --- the window rule ---------------------------------------------------------

def one_day(high=(), low=(), hours=range(7, 31)):
    """10 March 2026, 5 deg all day but for a 9 at the hours in high and a 1 at the hours in low (hours after 00 UTC)."""
    t0 = pd.Timestamp("2026-03-10")
    h = pd.DataFrame([{"station": "S", "hour_utc": t0 + pd.Timedelta(hours=x), "obs_temp": 9.0 if x in high else 1.0 if x in low else 5.0}
                      for x in hours])
    e = sb.extremes(h).set_index("day")
    return e.loc[t0]


@pytest.mark.parametrize("hour, inside", [(7, False), (11, False), (12, True), (21, True), (29, True), (30, True)])
def test_the_high_must_fall_between_12_and_06_utc(hour, inside):
    assert bool(one_day(high=[hour]).high) is inside


@pytest.mark.parametrize("hour, inside", [(7, True), (13, True), (18, True), (19, False), (30, False)])
def test_the_low_must_fall_between_00_and_18_utc(hour, inside):
    assert bool(one_day(low=[hour]).low) is inside


def test_a_tie_counts_when_one_hour_is_inside():
    assert one_day(high=[8, 14]).high and not one_day(high=[8, 9]).high


def test_the_06_utc_reading_closes_the_day_before():
    e = one_day(high=[6, 13], low=[6, 15], hours=range(6, 31))
    assert e.n == 24 and e.high and e.low


def test_reasons_for_leaving_days_out():
    data = sample(100)
    day = [FIRST + pd.Timedelta(days=n) for n in range(70, 76)]
    t, h = data.truth, data.hours
    t.loc[(t.station == "S1") & (t.date == day[0]), "tmax"] = np.nan
    data.hours = h[~((h.station == "S1") & (h.hour_utc >= day[1] + pd.Timedelta(hours=7)) & (h.hour_utc < day[1] + pd.Timedelta(hours=10)))]
    h = data.hours
    h.loc[(h.station == "S1") & (h.hour_utc == day[2] + pd.Timedelta(hours=9)), "obs_temp"] = 60.0
    d = sb.align(data, [*SOURCES, made_up(drop=[day[3]])], day[0], day[4])
    s1 = d[(d.station == "S1") & (d.lead == 2)].set_index(["day", "value"]).reason
    assert s1[day[0], "high"] == "no station value" and s1[day[0], "low"] == ""
    assert s1[day[1], "high"] == s1[day[1], "low"] == "under 22 hourly temperatures"
    assert s1[day[2], "high"] == "extreme outside NBM's window" and s1[day[2], "low"] == ""
    assert s1[day[3], "high"] == "Other: no forecast" and s1[day[4], "high"] == ""
    assert len(d) == 5 * 2 * len(sb.LEADS) * 2 and not d.duplicated(sb.KEY + ["value"]).any()


# --- no look-ahead -----------------------------------------------------------

@pytest.mark.parametrize("competitor", [sb.OURS, *SOURCES], ids=lambda c: c.name)
@pytest.mark.parametrize("lead", sb.LEADS)
def test_nothing_after_the_issue_day_is_used(competitor, lead):
    data, issue = sample(stations=("S1",)), FIRST + pd.Timedelta(days=110)
    target = issue + pd.Timedelta(days=lead)

    def forecast(d):
        x = sb.collect(competitor, d)
        return x[(x.day == target) & (x.lead == lead)].sort_values("value").forecast.to_numpy()

    before = forecast(data)
    later = sample(stations=("S1",))
    later.truth.loc[later.truth.date >= issue, ["tmax", "tmin"]] += 25.0      # the issue day itself is not over yet
    later.forecasts.loc[later.forecasts.date > target, ["tmax", "tmin"]] -= 40.0
    # 1e-8: the live guardrails stop refining all days together, once none moves by 1e-9
    assert len(before) == 2 and np.allclose(before, forecast(later), rtol=0, atol=1e-8)
    if competitor is sb.OURS:                                                  # and the last day that is over is used
        later.truth.loc[later.truth.date == issue - pd.Timedelta(days=1), ["tmax", "tmin"]] += 5.0
        assert not np.allclose(before, forecast(later))


def test_best_source_is_chosen_by_its_own_past_and_not_by_the_day():
    days = pd.date_range(FIRST, periods=80)
    obs = pd.Series(0.0, days)
    F = pd.DataFrame({"steady": 1.0, "wild": 5.0}, index=days)
    F.loc[days[70], "wild"] = 0.0                                              # perfect on the day, worse until then
    got = sb.best_source(F, obs, 1)
    assert got[days[70]] == 1.0 and got[:days[20]].isna().all() and got[days[21]] == 1.0
    F.loc[days[75], "steady"] = np.nan                                         # no forecast that day: the next best
    assert sb.best_source(F, obs, 1)[days[75]] == 5.0


def test_best_source_forgets_after_60_days():
    days = pd.date_range(FIRST, periods=140)
    F = pd.DataFrame({"early": np.r_[np.zeros(70), np.full(70, 3.0)], "late": np.r_[np.full(70, 9.0), np.ones(70)]}, index=days)
    got = sb.best_source(F, pd.Series(0.0, days), 1)
    assert got[days[70]] == 3.0 and got[days[131]] == 1.0                      # day 131 sees days 70 to 129 only


def test_the_replay_is_the_live_method_and_a_wrong_one_is_caught(monkeypatch):
    data = sample(130)
    d = sb.align(data, SOURCES, FIRST + pd.Timedelta(days=100), FIRST + pd.Timedelta(days=102))
    n, gap = sb.check_replay(data, d[d.reason == ""])
    assert n == 3 * 2 * len(sb.LEADS) * 2 and gap < 1e-6
    monkeypatch.setattr(sb.cs, "WEIGHT_DAYS", 40)
    with pytest.raises(RuntimeError, match="not the live method"):
        sb.check_replay(data, d[d.reason == ""])


def test_only_days_1_to_5():
    with pytest.raises(ValueError):
        sb.our_forecast(pd.DataFrame(), pd.Series(dtype=float), 6)


# --- the same days for everyone, and the scores --------------------------------

def test_every_competitor_is_scored_on_the_same_days():
    data, start = sample(), FIRST + pd.Timedelta(days=100)
    gone = [start, start + pd.Timedelta(days=3)]
    d = sb.align(data, [*SOURCES, made_up("One", gone[:1]), made_up("Two", gone[1:])], start)
    names = [sb.OURS.name, *(c.name for c in SOURCES), "One", "Two"]
    ok = d[d.reason == ""]
    assert ok[names].notna().all().all() and not set(gone) & set(ok.day)
    for _, g in ok.groupby(["lead", "value"]):
        r = sb.score(g, names)
        assert {(x["station_days"], x["days"]) for x in r} == {(48 * 2, 48)}
        assert r[-1]["miss"] == pytest.approx(1) and r[-1]["change"] == pytest.approx(r[0]["miss"] - 1)


def test_within_2_degrees_includes_2():
    d = pd.DataFrame({"day": pd.date_range(FIRST, periods=4), "truth": 0.1, "Ours": [2.1, -1.9, 2.2, 0.1]})
    r = sb.score(d, ["Ours"])[0]
    assert r["close"] == 75 and r["miss"] == pytest.approx(1.525)


def test_interval_draws_whole_weeks():
    day = pd.Series(pd.date_range("2026-01-05", periods=28))                  # four weeks from a Monday
    assert sb.week_interval(pd.Series(np.ones(7)), day[:7]) is None
    same = sb.week_interval(pd.Series(np.tile([3.0, -3, 1, -1, 2, -2, 0.5], 4)), day)
    assert same == pytest.approx((0.5 / 7, 0.5 / 7))                           # the days differ, the weeks do not
    low, high = sb.week_interval(pd.Series(np.repeat([-1.0, 1, -1, 1], 7)), day)
    assert low == -1 and high == 1


def test_no_win_is_named_on_few_days():
    def verdict(n, ours):
        d = pd.DataFrame({"day": pd.date_range(FIRST, periods=n), "truth": 0.0, "Ours": ours, "Other": 1.0})
        return sb.score(d, ["Ours", "Other"])[1]["verdict"]
    assert [verdict(89, 0.5), verdict(90, 0.5), verdict(90, 1.5), verdict(90, 1.0)] == ["too few days", "ours closer", "ours farther", "not certain"]


def test_report_adds_up_and_says_when_it_proves_nothing():
    data = sample(110)
    d = sb.align(data, [*SOURCES, made_up()], FIRST + pd.Timedelta(days=100))
    text = sb.report(d, [*SOURCES, made_up()], sb.rain(data, d[d.reason == ""]), (1, 0.0), sample=True)
    assert "This proves nothing" in text and "Sample data" in text and "ours closer" not in text
    left = text[text.index("## Days left out"):text.index("## Chance of a wet day")]
    for line in left.splitlines():
        if line.startswith("|") and "---" not in line and "Asked" not in line:
            asked, *parts = [int(x) for x in line.strip("| ").split(" | ")[2:]]
            assert asked == sum(parts)


def test_the_mapping_file_holds_only_what_is_confirmed():
    m = pd.read_csv(sb.STATIONS, dtype=str)
    assert m.eccc_id.is_unique and m.dropna(subset=["nbm_station"]).nbm_station.is_unique
    assert (m.nbm_station.notna() == m.evidence.notna()).all()
    assert m.set_index("eccc_id").nbm_station.to_dict()["1068134"] == "CYXT"
    said = m[m.evidence.str.contains("TC identifier", na=False)]  # bulletin names are "C" and Transport Canada's identifier
    assert ("C" + said.evidence.str.extract(r"TC identifier (\w+)")[0] == said.nbm_station).all() and len(said) == 11
