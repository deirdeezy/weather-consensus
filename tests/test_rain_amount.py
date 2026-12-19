import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "rain_amount", Path(__file__).resolve().parents[1] / "backend/scripts/rain_amount.py"
)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


@pytest.mark.parametrize("forecast,gauge,expected", [(2, 3, 90/70), (10, 0, .5), (0, 10, 1.5)])
def test_pairs(forecast, gauge, expected):
    x = pd.Series([float(forecast)] * 24)
    y = pd.Series([float(gauge)] * 24)
    y[1] = np.nan
    x[1] = 500
    f = r.factor(x, y, 2, 60)
    assert f[22] == 1
    assert f[23] == pytest.approx(expected)
    if forecast == 0:
        assert x[23] * f[23] == 0


@pytest.mark.parametrize("lead", range(1, 8))
def test_issue(lead):
    x = pd.Series(np.arange(150) % 7 + 1.)
    y = x + 1
    for days in (60, 120):
        changed = y.copy()
        changed.iloc[149-lead:] = 500
        pd.testing.assert_series_equal(r.factor(x, y, lead, days),
                                       r.factor(x, changed, lead, days))


def test_weights():
    from wxc.consensus import precip_consensus
    x = pd.DataFrame({"a": [2.] * 150, "b": [7.] * 150})
    y = pd.Series([4.] * 150)
    out = r.predict(x, y, 1)
    pd.testing.assert_series_equal(out.shipped, precip_consensus(x, y, 1).consensus,
                                   check_names=False, check_exact=True)
    for days in (60, 120):
        scaled = x.apply(lambda s: s * r.factor(s, y, 1, days))
        actual = out[f"S{days}"]
        pd.testing.assert_series_equal(actual, precip_consensus(scaled, y, 1).consensus,
                                       check_names=False)
        assert actual.iloc[-1] != pytest.approx(scaled.iloc[-1] @ [.6, .4])


def test_cut():
    raw = {"hourly": {"time": ["2025-10-01T05:00", "2025-10-01T06:00"], "p": [1, 2]}}
    assert r.cut(raw)["hourly"] == {"time": ["2025-10-01T05:00"], "p": [1]}
    features = [{"properties": {"LOCAL_DATE": d}} for d in ["2025-10-01", "2025-09-30"]]
    assert r.cut({"features": features})["features"] == features[1:]


def sample(value):
    return pd.DataFrame([(p, d, lead, 20., 1., 23., value)
                         for p in r.ALL for d in pd.date_range("2025-10-01", periods=14)
                         for lead in range(1, 8)],
                        columns="place date lead gauge temp shipped T60".split())


def test_blocks():
    a = sample(20.)
    a.loc[a.place == "kitimat", "T60"] = 26.
    a.loc[a.lead == 2, "T60"] += 2
    assert r.interval(a, "T60") == pytest.approx([-3 + 6/9 + 2/7] * 2)
    a.T60 = 23.
    a.loc[a.date.dt.day <= 7, "T60"] = 20.
    assert r.interval(a, "T60") == pytest.approx([-3, 0])


@pytest.mark.parametrize("number", range(7))
def test_marks(number):
    assert r.marks(sample(20.), "T60")[number]["pass"]
    assert not r.marks(sample(8.), "T60")[number]["pass"]


def test_scope():
    a = sample(20.)
    a.loc[(a.lead > 5) | (a.place == "burnaby"), "T60"] = 999
    a.loc[a.place == "yuma", "T60"] = 999
    assert [m["pass"] for m in r.marks(a, "T60")] == [True]*5 + [False, True]
    a = a[(a.place != "yuma") | (a.date.dt.day <= 9)]
    assert all(m["pass"] for m in r.marks(a, "T60"))


def test_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "OUT", tmp_path)
    monkeypatch.setattr(r, "STORE", tmp_path)
    reg = tmp_path / "PREREGISTRATION.md"
    reg.write_text("original")
    script = tmp_path / "script"
    script.write_text("first")
    monkeypatch.setattr(r, "SCRIPT", script)
    (tmp_path / "kitimat").mkdir()
    (tmp_path / "kitimat/live_issues.csv").write_text(
        "target_date,slot,lead,precip_mm,obs_precip\n2026-12-04,morning,1,3,2\n")
    calls = []

    def collect(dev):
        calls.append(dev)
        a = sample(20.)
        if dev:
            a = a[a.place.isin(r.DEV)].copy()
            a.date -= pd.Timedelta(days=30)
        return a.assign(T120=22., S60=22., S120=22.), dict.fromkeys(r.ALL, 0)

    monkeypatch.setattr(r, "collect", collect)
    with pytest.raises(SystemExit):
        r.run(False)
    r.run(True)
    for f in (reg, script):
        old = f.read_text()
        f.write_text("changed")
        with pytest.raises(SystemExit):
            r.run(False)
        f.write_text(old)
    r.run(False)
    assert json.loads((tmp_path / "verdict.json").read_text())["verdict"] == "PASS"
    assert len((tmp_path / "results.md").read_text().splitlines()) < 110
    for dev in (True, False):
        with pytest.raises(SystemExit):
            r.run(dev)
    assert calls == [True, False]


def test_no_choice():
    assert r.choose(sample(8.).assign(T120=30., S60=22.99, S120=28.))[0] == "S60"
    assert r.choose(sample(8.).assign(T120=30., S60=23., S120=28.))[0] is None


@pytest.mark.parametrize("place", ["kitimat", "terrace"])
def test_closed(place):
    with pytest.raises(ValueError):
        r.inputs(place, True)


def test_calendar_and_missing_day(monkeypatch):
    dates = pd.date_range("2025-07-01", "2025-09-30").date
    obs = pd.DataFrame({"pcp": 4.}, index=dates).drop(dates[64])
    model = pd.DataFrame({"pcp": 3.}, index=dates)
    models = {"a": dict.fromkeys(range(1, 8), model)}
    monkeypatch.setattr(r, "inputs", lambda place, dev: (obs, models))
    rows, missing = r.collect(True)
    assert rows.date.min().date() == dates[60]
    assert rows.date.max().date() == dates[-1]
    assert dates[64] not in rows.date.dt.date.values
    assert missing == dict.fromkeys(r.DEV, 1)
    assert len(rows) == (len(dates) - 61) * 7 * 4
