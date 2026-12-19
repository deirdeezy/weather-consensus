import importlib.util
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from wxc.daily import hourly_to_daily

_SPEC = importlib.util.spec_from_file_location(
    "rainmap_score", Path(__file__).resolve().parents[1] / "backend/scripts/rainmap_score.py")
rs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rs)


def test_day_end_matches_daily_across_year():
    start = datetime(2026, 12, 31, 6)
    times = [start + timedelta(hours=i) for i in range(24)]
    daily = hourly_to_daily(times, [0]*24, [1]*24)
    target = rs.target("20270101T06Z", 24)
    assert target == date(2026, 12, 31)
    assert daily.loc[target, "pcp"] == 24
    assert rs.target("20270101T12Z", 24) is None
    assert rs.target("20270101T06Z", 6) is None


def test_metrics():
    result = rs.metrics([50, 100, 0, 49, 0]*2, [.2, 0, 1, 0, 0]*2, .2)
    assert result["hit"] == result["far"] == .5
    assert result["brier"] == pytest.approx((.25+1+1+.49**2)/5)
    assert result["wet_brier"] == .6
    assert result["dry_brier"] == .4


def test_small_and_undefined():
    assert rs.metrics([100]*9, [1]*9, 1)["hit"] == "too few"
    assert rs.metrics([0]*10, [.2]*10, 1)["far"] == "n/a"


def test_neighbours():
    assert rs.cells(12, 5, 5) == [6,7,8,11,12,13,16,17,18]
    assert rs.cells(0, 5, 5) == [0,1,5,6]


def test_ledger_uses_only_morning_and_requested_leads(monkeypatch):
    from io import StringIO
    import json

    def issue(slot, chance):
        return json.dumps(dict(slot=slot, issue_date="2026-11-30",
                               days=[[i, None, None, 99, chance, 80] for i in range(1, 9)]))

    data = issue("morning", 50) + "\n" + issue("evening", 10)
    monkeypatch.setattr(rs.Path, "open", lambda *args: StringIO(data))
    assert rs.forecasts("test") == {i: {date(2026, 12, i): 50} for i in range(1, 8)}


def test_reversed_fields_and_range(monkeypatch):
    import sys
    from io import BytesIO
    from types import SimpleNamespace

    messages = iter([193, 8, None])
    keys = dict(discipline=0, parameterCategory=1, md5GridSection="grid",
                validityDate=20261217, validityTime=600, missingValue=9999)
    fake = SimpleNamespace(
        codes_grib_new_from_file=lambda stream: next(messages),
        codes_get=lambda g, k: g if k == "parameterNumber" else keys[k],
        codes_get_values=lambda g: [0.5]*9 if g == 193 else [*range(8), 9999],
        codes_release=lambda g: None,
    )
    path = rs.Path("20261217T06Z_MSC_HRDPA_APCP-Accum24h_Sfc_RLatLon0.0225_PT0H.grib2")
    monkeypatch.setitem(sys.modules, "eccodes", fake)
    monkeypatch.setattr(rs.Path, "open", lambda *args: BytesIO())
    monkeypatch.setattr(rs, "locate", lambda *args: [("test", 4, range(9), 0, 0)])
    row, = rs.extract(SimpleNamespace(glob=lambda pattern: [path]))
    assert row["field_0_1_193"] == .5
    assert (row["min_mm"], row["mm"], row["max_mm"]) == (0, 4, 7)
