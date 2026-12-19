import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location(
    "experiment", Path(__file__).parents[1] / "backend/scripts/rain_amount_v2.py")
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def test_tapers():
    a = pd.Series([4, 5, 10, 15, 16, 5, 5, 5, 5])
    t = pd.Series([4, 3, 2, 3, 3, 1, 0, 2, np.nan])
    np.testing.assert_allclose(r.multiplier(a, t, .5, 5, 15),
                               [.5, .5, .875, 1, 1, 1, 1, .75, 1])


def test_history():
    a = pd.Series([4.] * 20 + [15., 5., 4., 4.])
    t = pd.Series([4.] * 21 + [1., 4., 4.])
    y = pd.Series([3.] * 20 + [50.] * 4)
    f = r.trim(a, t, y, 1, 15, True)
    assert f.iloc[20] == 1
    assert f.iloc[-1] == pytest.approx(90 / 110)
    assert r.trim(a, t, y, 1, 15, False).iloc[-1] == 1


def test_timing_and_shipped():
    x = pd.DataFrame({"a": np.arange(90) % 9 + 3., "b": np.arange(90) % 5 + 2.})
    y = pd.Series(np.arange(90) % 4 + .5)
    t = y * 0 + 4
    p = r.predict(x, t, y, 5)
    pd.testing.assert_series_equal(p.shipped, r.v1.precip_consensus(x, y, 5).consensus,
                                   check_names=False)
    for start in [84, 89]:
        changed = y.copy()
        changed.iloc[start:] = 90
        pd.testing.assert_frame_equal(p, r.predict(x, t, changed, 5))
    for k in r.CANDIDATES:
        assert (p[k].dropna() <= p.shipped.dropna()).all()


def test_winter_reset():
    dates = pd.date_range("2024-08-28", "2026-03-31").date
    obs = pd.DataFrame({"pcp": 2., "temp": 3.}, index=dates)
    models = {"a": {i: obs.assign(pcp=6., tmin=2., tmax=6.) for i in r.sd.LEADS}}
    a = r.winters("test", obs, models)
    obs.loc[:pd.Timestamp("2025-03-31").date(), "pcp"] = 8
    b = r.winters("test", obs, models)
    pd.testing.assert_frame_equal(a[a.winter == "2025-26"], b[b.winter == "2025-26"])
    assert len(a) == 302 * 5


def test_stations():
    assert len(r.stations()) == 11
    assert "1068134" not in r.stations()


@pytest.mark.parametrize("new,expected", [(21., True), (5., False)])
def test_marks(new, expected):
    a = pd.DataFrame([(str(i), w, d, lead) for i in range(11)
                      for w, (start, end) in r.sd.WINTERS.items()
                      for d in pd.date_range(start, periods=14) for lead in (1, 2)],
                     columns=["place", "winter", "date", "lead"])
    a = a.assign(gauge=20., shipped=22., trial=new, temp=1.)
    assert r.blocks(a).nunique() == 4
    assert r.blocks(a).groupby(a.date).nunique().max() == 1
    marks = r.marks(a, "trial")
    assert len(marks) == 7
    assert all(m["pass"] == expected for m in marks)


def test_open_once(tmp_path, monkeypatch):
    for key in ("SCRIPT", "REG", "STATE", "RESULT", "CACHE"):
        monkeypatch.setattr(r, key, tmp_path / key)
    r.SCRIPT.write_text("code")
    r.REG.write_text("rules")
    rows = pd.DataFrame([(place, w, d, 1) for place in r.v1.MAIN + ["ottawa", "yuma"]
                         for w, (start, _) in r.sd.WINTERS.items()
                         for d in pd.date_range(start, periods=14)],
                        columns=["place", "winter", "date", "lead"])
    rows = rows.assign(gauge=20., shipped=22., temp=1., T120=21.)
    for k in r.CANDIDATES:
        rows[k] = 21.
        rows["g " + k] = 21 / 22
    monkeypatch.setattr(r, "development", lambda: rows)
    calls = []
    monkeypatch.setattr(r, "fresh", lambda: calls.append(1) or rows)
    with pytest.raises(SystemExit):
        r.run(False)
    r.run(True)
    for file in (r.SCRIPT, r.REG):
        original = file.read_text()
        file.write_text("changed")
        with pytest.raises(SystemExit):
            r.run(False)
        file.write_text(original)
    assert not calls
    r.run(False)
    assert len(r.RESULT.read_text().splitlines()) < 110
    with pytest.raises(SystemExit):
        r.run(False)
    with pytest.raises(SystemExit):
        r.run(True)
    assert calls == [1]


def test_amounts_of_zero_or_less_are_left_alone():
    module = next(v for v in globals().values() if hasattr(v, "multiplier"))
    s = module.pd.Series
    g = module.multiplier(s([-1.5, 0., 2.]), s([8., 8., 8.]), s([.5, .5, .5]), 5, 15)
    assert g.tolist() == [1., 1., .5]
