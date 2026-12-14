"""Synthetic hourly SWOB and airport observations for rule G."""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts"))
import now_rain_gauge as g  # noqa: E402


def row(**changes):
    values = dict(air_temp=0., rel_hum=100, pcpn_amt_pst1hr=.5, rnfl_amt_pst1hr=.25,
                  avg_snw_dpth_pst5mts=4)
    return values | {k + "-qa": 100 for k in values} | changes


def test_boundaries():
    assert g.gauge_rain(row(), row(air_temp=-1), row(), True).switch
    assert not g.gauge_rain(row(air_temp=-.1), row(), row(), True).switch
    assert not g.gauge_rain(row(air_temp=3), row(), row(), True).switch
    for mm, baseline in [(.19, False), (.2, True)]:
        result = g.gauge_rain(row(pcpn_amt_pst1hr=mm), row(), row(), True)
        assert result.baseline == baseline and not result.switch


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("change", [dict(pcpn_amt_pst1hr=.4), dict(rnfl_amt_pst1hr=.24)])
def test_both_hours(index, change):
    rows = [row(), row(), row()]
    rows[index].update(change)
    assert not g.gauge_rain(*rows, True).switch


def test_depth_over_two_complete_hours():
    assert not g.gauge_rain(row(), row(), row(avg_snw_dpth_pst5mts=3), True).switch
    assert g.gauge_rain(row(), row(), row(avg_snw_dpth_pst5mts=3.1), True).switch
    assert g.gauge_rain(row(avg_snw_dpth_pst5mts=None), row(), {}, False).switch


@pytest.mark.parametrize("index,key", [
    (0, "air_temp"), (0, "rel_hum"), (0, "pcpn_amt_pst1hr"), (1, "pcpn_amt_pst1hr"),
    (0, "rnfl_amt_pst1hr"), (1, "rnfl_amt_pst1hr"),
    (0, "avg_snw_dpth_pst5mts"), (2, "avg_snw_dpth_pst5mts")])
@pytest.mark.parametrize("suffix,value", [("", None), ("-qa", 0), ("-qa", None)])
def test_missing_or_untrusted(index, key, suffix, value):
    rows = [row(), row(), row()]
    rows[index][key + suffix] = value
    result = g.gauge_rain(*rows, True)
    assert result.missing and not result.switch


@pytest.mark.parametrize("look", ["2027-02-15", "2027-04-01"])
def test_early_look(look, capsys):
    with pytest.raises(SystemExit) as error:
        g.main(["--look", look], today=date(2027, 2, 14))
    assert error.value.code == 2
    assert "too early" in capsys.readouterr().err


def test_pooled_boundaries():
    assert g.marks(dict(rain=15, snow=3, base=100)) == (True, True, True)
    assert g.marks(dict(rain=14, snow=7, base=100)) == (True, False, False)
    assert g.marks(dict(rain=15, snow=8, base=300)) == (False, True, True)
    assert not g.marks(dict(rain=15, snow=0, base=0))[1]


def test_truth_and_missing_inputs():
    terms = ["Rain,Snow", "Freezing Rain", "Freezing Drizzle", "Ice Pellets", None, "Snow"]
    truth = {g.START + i * g.HOUR: term for i, term in enumerate(terms)}

    def decide(t):
        previous = {} if t == g.START + 5 * g.HOUR else row()
        return g.gauge_rain(row(), previous, row(), True)

    counts, details = g.score(decide, truth, g.START + 6 * g.HOUR, "ottawa")
    assert counts == dict(rain=3, snow=1, base=2, switch=5, unknown=1, missing=1,
                          **dict.fromkeys(g.SPECIAL, 1))
    assert not details


@pytest.mark.parametrize("look,expected", [(g.LOOKS[0], "not yet"), (g.LOOKS[1], "FAIL")])
def test_look_window_cache_and_context(tmp_path, monkeypatch, look, expected):
    monkeypatch.setattr(g, "CACHE", tmp_path / "cache")
    stop = g.datetime.combine(look, g.datetime.min.time(), g.UTC)
    calls = []

    def climate(cid, start, end):
        assert start == g.START.date() and end == (stop - g.HOUR).date()
        calls.append(cid)
        return [dict(UTC_DATE=str(t), WEATHER_ENG_DESC=term) for t, term in [
            (g.START - g.HOUR, "Snow"), (g.START, "Rain"), (stop - g.HOUR, "Drizzle"),
            (stop, "Snow")]]

    monkeypatch.setattr(g.ns, "climate", climate)
    for place in g.PAIRS | g.CONTEXT:
        records = [dict(properties=row() | {"date_tm-value": t.isoformat()})
                   for end in (g.START, stop - g.HOUR)
                   for t in (end - 2 * g.HOUR, end - g.HOUR, end)]
        g.swob_archive.save_records(tmp_path, place, records)
        for month in ("01", "02"):
            (tmp_path / place / "swob" / f"hourly-2027-{month}.jsonl").touch()

    report = "\n".join(g.look_report(tmp_path, look, True))
    assert report.startswith(f"# {expected}")
    assert "8 rain or drizzle switches vs 0 snow only" in report
    assert "| kitimat | 2026-12-15 00 | 4 [1.575] to 4 [1.575] | Rain |" in report
    assert g.weather("6106001", look)[g.START] == "Rain"
    assert calls == ["6106001", "1018621", "1108395", "1046395", "1068134"]
