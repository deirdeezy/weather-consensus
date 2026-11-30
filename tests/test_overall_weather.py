"""Daily verification boundaries, evidence gaps and the issued-forecast archive."""
import csv
from datetime import date, datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "docs/research/overall_weather"
sys.path.insert(0, str(DIR))
spec = spec_from_file_location("overall_weather_score", DIR / "score.py")
sc = module_from_spec(spec)
spec.loader.exec_module(sc)
from wxc import publish


@pytest.mark.parametrize("mm,rain,snow,expected", [
    (0.99, None, None, None), (1, 0.8, None, "rain"), (1, None, 0.8, "snow"),
    (1, 0.3, 0.3, "mixed"), (1, 0.2, 0.4, None), (1, None, None, None)])
def test_observed_water_bounds(mm, rain, snow, expected):
    v = sc.truth(dict(precip_mm=mm, known_rain_mm=rain, known_snow_we_mm=snow))
    assert v["wet"] == (mm >= 1)
    assert v["word"] == expected


def test_exceptions_abstain_only_on_affected_field():
    v = sc.truth(dict(precip_mm=3, known_rain_mm=3, phase_excluded="1", wind_max_kmh=20))
    assert v == dict(wet=True, word=None, windy=True, snow_share=None)
    assert sc.truth(dict(wind_max_kmh=19.99))["windy"] is False
    assert sc.truth(dict(cloud_lo_pct=0, cloud_hi_pct=0))["word"] is None
    with pytest.raises(ValueError):
        sc.truth(dict(precip_mm=2, known_rain_mm=3))
    with pytest.raises(ValueError):
        sc.truth(dict(wind_max_kmh="NaN"))


@pytest.mark.parametrize("lo,hi,label", [(0, 29.9, "clear"), (30, 70, "partly"),
                                         (70.01, 100, "cloudy"), (69, 71, None)])
def test_dry_sky_needs_unambiguous_range(lo, hi, label):
    assert sc.truth(dict(precip_mm=0, cloud_lo_pct=lo, cloud_hi_pct=hi))["word"] == label


def test_utc_hour_alignment_missing_last_slot_and_unknown_phase(tmp_path):
    path = tmp_path / "hours.csv"
    start = datetime(2030, 1, 1, 6)
    rows = [dict(utc_hour_start=(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00:00Z"),
                 precip_mm=1 if i in (1, 2, 3) else 0, phase={1: "snow", 2: "mixed", 3: "rain"}.get(i),
                 cloud_lo_pct=80, cloud_hi_pct=90, wind_kmh=i) for i in range(25)]
    def write(data):
        with path.open("w") as f:
            writer = csv.DictWriter(f, rows[0])
            writer.writeheader()
            writer.writerows(data)
    write(rows)
    one, two = sc.daily_truth(path)
    assert (one["date"], one["precip_mm"], one["wind_max_kmh"]) == ("2030-01-01", 3, 23)
    assert sc.truth(one)["word"] == "mixed"
    assert two["date"] == "2030-01-02" and two["precip_mm"] is None and two["wind_max_kmh"] is None
    assert sc.truth(two)["word"] is None
    write([*rows, rows[0]])
    with pytest.raises(ValueError, match="duplicate"):
        list(sc.daily_truth(path))


def test_matched_denominators_abstentions_and_honest_baseline():
    cases = []
    for call, chance, mm, baseline in [("rain", 50, 2, 0.5), ("snow", 80, 0, 0.5),
                                        ("clear", 0, 1, None), (None, None, 0, 0.5)]:
        o = sc.truth(dict(precip_mm=mm, known_rain_mm=mm, cloud_lo_pct=0, cloud_hi_pct=0))
        cases.append((dict(condition=call, chance_pct=chance), o, dict(word="clear", wet=baseline)))
    result = sc.summary(cases)
    assert result["wet"]["events"]["wet"] == dict(hits=1, misses=1, false_alarms=1, pod=.5, far=.5)
    assert result["condition"]["accuracy"] == .25
    assert result["condition_accuracy_gain"] == -.25
    assert result["condition_skill"] == -.5
    assert result["wet_bss_n"] == 2 and result["wet_brier_n"] == 3
    assert result["wet_bss"] == pytest.approx(1-(.25 + .64)/.5)
    assert result["sky_on_observed_dry"]["matrix"]["clear"]["missing"] == 1
    assert result["phase_on_observed_wet"]["matrix"]["rain"]["other"] == 1
    assert result["wind"]["accuracy"] is None
    assert sc.skill([0], [0]) is None


def test_freezes_issued_tokens_share_and_only_complete_hourly_peaks(tmp_path):
    now = int(datetime.fromisoformat("2030-01-01T13:00:00+00:00").timestamp())
    start = datetime(2030, 1, 2, 6)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00:00Z") for i in range(48)]
    days = [dict(day=n, date=f"2030-01-0{n+1}", high=None, low=None, certainty=None,
                 precip_mm=2, precip_chance=50, condition=c, snow_share=s)
            for n, c, s in ((1, "mixed", .55), (2, "snow", None))]
    doc = dict(issue_date="2030-01-01", issued_at=publish.iso(now), weights_as_of=None, stale=False,
               days=days, hourly=dict(time=times, wind_kmh=[19]*23+[20]+[None]+[45]*23))
    line = publish.ledger_line(doc, {}, {}, now)
    assert line["weather"] == dict(condition=["mixed", "snow"], snow_share=[.55, None], wind_max_kmh=[20, None])
    assert all(len(d) == 9 for d in line["days"])
    path = tmp_path / "ledger.jsonl"
    path.write_text(json.dumps(line))
    [(d, lead, f), *rest] = sc.ledger(path, "morning")
    assert (d, lead, f["snow_share"]) == (date(2030, 1, 2), 1, .55)
    assert not list(sc.ledger(path, "evening"))
    obs = tmp_path / "daily.csv"
    obs.write_text("date,precip_mm,known_rain_mm,known_snow_we_mm,wind_max_kmh\n2030-01-02,2,1,1,20\n")
    scored = sc.score_ledger(path, obs, "morning")
    assert scored[1]["condition"]["accuracy"] == scored[1]["wind"]["accuracy"] == 1
    assert scored[1]["snow_share_mae"] == pytest.approx(.05)
    assert scored[2]["wet"]["n"] == 0
    del line["weather"]
    path.write_text(json.dumps(line))
    legacy = sc.score_ledger(path, obs, "morning")[1]
    assert legacy["weather_archive_missing"] == legacy["condition_truth_known"] == 1
    assert legacy["condition"]["n"] == 0
    assert legacy["wet"]["accuracy"] == 1
    line["issued_at"] = "2030-01-02T06:00:00Z"
    path.write_text(json.dumps(line))
    with pytest.raises(ValueError, match="late"):
        list(sc.ledger(path, "morning"))


def test_pilot_uses_only_separate_summer_dates_and_grid_occurrence(monkeypatch):
    import socket
    monkeypatch.setattr(socket.socket, "connect", lambda *a: pytest.fail("network access in replay"))
    report = sc.pilot()
    assert {row["date"] for row in report["cases"]} == {str(d) for d in sc.PILOT_DAYS}
    assert all(d.year == 2026 and d.month in (6, 7, 8) for d in sc.PILOT_DAYS)
    scores = report["scores"]
    assert scores["condition"]["n"] == scores["wind"]["n"] == 0
    assert scores["wet"]["matrix"]["dry"]["wet"] == 4
    assert scores["wet"]["matrix"]["wet"]["wet"] == 1
