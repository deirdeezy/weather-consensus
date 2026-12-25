"""backend/scripts/nbe.py against values read by hand from real bulletins (tests/fixtures/nbe: a few stations, untouched text)."""
import gzip
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend" / "scripts"), str(ROOT / "backend")]
import nbe  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "nbe"


def text(name: str) -> bytes:
    return (FIXTURES / f"{name}.txt").read_bytes()


def rows(data: bytes, station="CYXT", offset=-6.0) -> pd.DataFrame:
    return pd.DataFrame(nbe.parse(data, {station: offset})[1], columns=nbe.COLUMNS)


def said(d: pd.DataFrame, value: str) -> list[tuple]:
    """(day, lead, whole deg F) of each high or low."""
    d = d[d[value].notna()]
    return [(r.day, r.lead, round(getattr(r, value) * 1.8 + 32, 6)) for r in d.itertuples()]


def test_first_column_00_utc_and_the_month_of_december():
    """24 Dec 2025 00 UTC, CYXT: TXN 17 11| 17 13| 17 10| 23 20| 37 35| 39 36| 39 33| 37 -99-99."""
    d = rows(text("20251224_00"))
    assert (d.issued == datetime(2025, 12, 24)).all() and len(d) == 15
    # issued the evening of 23 Dec in British Columbia, so the high of the 24th is one day ahead and its low is not there
    assert said(d, "high") == [(date(2025, 12, 24 + i), 1 + i, f) for i, f in enumerate([17, 17, 17, 23, 37, 39, 39, 37])]
    assert said(d, "low") == [(date(2025, 12, 25 + i), 2 + i, f) for i, f in enumerate([11, 13, 10, 20, 35, 36, 33])]
    # P12 12 2| 1 12| 17 11| 78 92| 91 92| 90 85| 73 69| 65 47 58: the last two are climatology
    assert d.p12.tolist() == [12, 2, 1, 12, 17, 11, 78, 92, 91, 92, 90, 85, 73, 69, 65]
    # Q12 0 0| 0 0| 0 0| 21 64| 74 87| 74 72| 68 59| 44 and Q24 under 12 UTC: 0| 0| 0| 85| 161| 146| 127| -99
    assert np.allclose(d.q12 / 0.254, [0, 0, 0, 0, 0, 0, 21, 64, 74, 87, 74, 72, 68, 59, 44])
    assert np.allclose(d.q24.dropna() / 0.254, [0, 0, 0, 85, 161, 146, 127])
    assert d[d.q24.notna()].valid.map(lambda t: t.hour).eq(12).all()


def test_climatology_is_never_read_as_a_forecast():
    """C1800 has real numbers under CLIMO: TXN ... 43 18| 46 8 32. The bulletin ends with the high of 46."""
    d = rows(text("20251224_00"), "C1800")
    assert said(d, "high")[-1] == (date(2025, 12, 31), 8, 46) and said(d, "low")[-1] == (date(2025, 12, 31), 8, 18)
    assert len(said(d, "low")) == 7


def test_first_column_12_utc():
    """10 Jan 2026 12 and 18 UTC, CYXT: TXN 38| 41 40| 42 40| 43 40| 42 32| 36 26 (27 at 18 UTC)| 36 28| 37 30."""
    for name, lows in (("20260110_12", [38, 39, 40, 40, 32, 26, 28, 30]), ("20260110_18", [38, 40, 40, 40, 32, 27, 28, 30])):
        d = rows(text(name))
        assert said(d, "low") == [(date(2026, 1, 11 + i), 1 + i, f) for i, f in enumerate(lows)]
        assert said(d, "high") == [(date(2026, 1, 11 + i), 1 + i, f) for i, f in enumerate([41, 42, 43, 42, 36, 36, 37])]
    # 18 UTC: P12 99| 98 100| ...; Q24 is blank under the first column, then 117| 109| 152| 49| 0| 0| 0
    assert d.p12.tolist()[:3] == [99, 98, 100] and np.isnan(d.q24[0])
    assert np.allclose(d.q24.dropna() / 0.254, [117, 109, 152, 49, 0, 0, 0])


def test_new_header_and_the_turn_of_the_year():
    """24 Dec 2026 12 UTC, no version in the header, lines cut short: TXN 31| 36 32| 35 32| 38 34| 38 33| 36 32| 36 31| 34 29."""
    d = rows(text("20261224_12"))
    assert said(d, "low") == [(date(2026, 12, 25 + i) if i < 7 else date(2027, 1, 1), 1 + i, f)
                              for i, f in enumerate([31, 32, 32, 34, 33, 32, 31, 29])]
    assert said(d, "high")[-1] == (date(2026, 12, 31), 7, 34)
    assert d.p12.tolist() == [90, 99, 71, 36, 92, 95, 98, 91, 85, 34, 48, 39, 36, 22, 25]
    assert np.allclose(d.q24.dropna() / 0.254, [7, 4, 25, 109, 30, 1, 0, 0])


def test_missing_stays_missing():
    d = rows(text("20261224_12"), "CZRP")  # a station without TXN, P12, Q12 and Q24 rows
    assert len(d) == 15 and d[["high", "low", "p12", "q12", "q24"]].isna().all().all()
    d = rows(text("20260110_12").replace(b" TXN    38| 41  39|", b" TXN   -99| 41 -99|"))
    assert said(d, "low")[0] == (date(2026, 1, 13), 3, 40) and said(d, "high")[0] == (date(2026, 1, 11), 1, 41)


def test_celsius():
    d = rows(text("20260110_12").replace(b" TXN    38| 41  39|", b" TXN   -40| 32 -13|"))
    assert np.allclose([d.low[0], d.high[1], d.low[2]], [-40, 0, -25])


@pytest.mark.parametrize("offset", [-2.5, -3.5, -5, -6, -8, -9, -10, -11])
def test_day_and_lead_from_newfoundland_to_samoa(offset):
    d = rows(text("20260110_12"), offset=offset)
    assert said(d, "low")[0] == (date(2026, 1, 11), 1, 38) and said(d, "high")[0] == (date(2026, 1, 11), 1, 41)
    d = rows(text("20260111_00"), offset=offset)  # 11 Jan 00 UTC is still the 10th in all of them
    assert said(d, "high")[0] == (date(2026, 1, 11), 1, 41) and said(d, "low")[0] == (date(2026, 1, 12), 2, 40)


def test_guam_has_its_high_under_12_utc():
    data = text("20260111_00").replace(b" CYXT ", b" PGUM ")  # the text card's exception; no Guam station is in the sample
    d = rows(data, "PGUM", 10)
    assert said(d, "low")[0] == (date(2026, 1, 12), 1, 41) and said(d, "high")[0] == (date(2026, 1, 12), 1, 40)


def test_other_far_east_stations_are_refused():
    with pytest.raises(nbe.BulletinError, match="no window for this time zone"):
        rows(text("20260110_12"), offset=9)


def test_a_leap_day():
    data = text("20260110_12").replace(b" 1/10/2026", b" 2/28/2028").replace(
        b"SUN 11 |MON 12 |TUE 13 |WED 14 |THU 15 |FRI 16 |SAT 17 |SUN 18", b"TUE 29 |WED 01 |THU 02 |FRI 03 |SAT 04 |SUN 05 |MON 06 |TUE 07")
    assert [x[0] for x in said(rows(data), "low")[:3]] == [date(2028, 2, 29), date(2028, 3, 1), date(2028, 3, 2)]


def test_only_wanted_stations():
    assert {r[0] for r in nbe.parse(text("20251224_00"), {"C1800": -7, "NONE": -8})[1]} == {"C1800"}


@pytest.mark.parametrize("old, new", [
    (b"SUN 11 |", b"MON 11 |"), (b"SUN 11 |", b"SUN 12 |"),       # dates that do not fit the forecast hours
    (b" FHR    24|", b" FHR    18|"), (b" UTC    12|", b" UTC    00|"),
    (b" TXN    38| 41", b" TXN    38| 4x"), (b" TXN    38| 41", b" TXN    38|   "), (b" TXN    38| 41", b" TXN   38 | 41"),
    (b" TXN    38|", b" TXN   -99999|"), (b" P12    99|", b" P12   101|"), (b" XND ", b" TXN "),
    (b"NBE GUIDANCE", b"NBS GUIDANCE"), (b" 1/10/2026", b"13/10/2026")])
def test_a_bulletin_that_does_not_fit_is_refused(old, new):
    data = text("20260110_12")
    assert old in data
    with pytest.raises(nbe.BulletinError):
        rows(data.replace(old, new, 1))


def test_cut_or_doubled_bulletins_are_refused():
    data = text("20260110_12")
    block = data[data.index(b" CYXT"):]
    for bad in (data[:len(data) // 2], data.rstrip(), data + block, data + text("20260110_18"), b""):
        with pytest.raises(nbe.BulletinError):
            rows(bad)


def test_archive_both_file_names_and_damaged_files(tmp_path):
    (tmp_path / "00").mkdir()
    (tmp_path / "19").mkdir()
    whole = gzip.compress(text("20260111_00"))
    (tmp_path / "00" / "20260111.txt.gz").write_bytes(whole)
    (tmp_path / "20260110_12.txt.gz").write_bytes(gzip.compress(text("20260110_12")))
    (tmp_path / "00" / "20260112.txt.gz").write_bytes(whole)                 # another day's bulletin inside
    (tmp_path / "20260110_18.txt.gz").write_bytes(whole[:300])               # download cut off
    (tmp_path / "19" / "20260110.txt.gz").write_bytes(b"not asked for")
    d, files = nbe.read_archive(tmp_path, {"CYXT": -6})
    assert set(d.issued) == {pd.Timestamp("2026-01-11 00:00"), pd.Timestamp("2026-01-10 12:00")} and list(d.columns) == nbe.COLUMNS
    assert files[datetime(2026, 1, 11)] == "" and "2026-01-11 00 UTC" in files[datetime(2026, 1, 12)]
    assert "not a whole gzip file" in files[datetime(2026, 1, 10, 18)] and len(files) == 4
    (tmp_path / "20260111_00.txt.gz").write_bytes(whole)
    with pytest.raises(nbe.BulletinError, match="saved twice"):
        nbe.read_archive(tmp_path, {"CYXT": -6})


def test_version_5_files_end_with_one_empty_line():
    """Every 00, 12 and 18 UTC file since 5 May 2026 ends "...6\\n\\n", without the older line of spaces."""
    data = (FIXTURES / "20261224_12.txt").read_bytes().rstrip()
    assert nbe.parse(data + b"\n\n", {"CYXT": -6.0})[1]
    for cut in (data, data + b"\n", data[:-40], data[:-40] + b"\n"):
        with pytest.raises(nbe.BulletinError, match="cut off"):
            nbe.parse(cut, {"CYXT": -6.0})
