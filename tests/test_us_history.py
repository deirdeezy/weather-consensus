"""Offline NOAA excerpts (docs/US_STATIONS.md) and explicit fault injections."""
import datetime as dt
import gzip
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from scripts import us_history as job
from wxc import noaa

STATIONS = json.loads((ROOT / "config/us_stations.json").read_text())
SEA = next(s for s in STATIONS if s["icao"] == "KSEA")
SID = SEA["ghcn_id"]
DAILY = b"""USW00024233,20240111,PRCP,0,T,,W,2400
USW00024233,20240310,TMAX,100,,,W,2400
USW00024233,20240310,TMIN,61,,,W,2400
USW00024233,20240310,PRCP,53,,,W,2400
"""
HOURLY = b"""STATION|DATE|temperature|temperature_Measurement_Code|temperature_Quality_Code|temperature_Report_Type|temperature_Source_Code
USW00024233|2024-03-10T07:53:00|9.4||5|FM15|343
USW00024233|2024-03-10T08:53:00|8.9||5|FM15|343
USW00024233|2024-03-10T09:00:00|8.9||1|FM12|223
USW00024233|2024-03-10T09:53:00|10.0||5|FM15|343
USW00024233|2024-12-26T09:53:00|6.7||6|FM15|343
"""


def test_catalog():
    assert len(STATIONS) == len({s["icao"] for s in STATIONS}) == 40
    assert len({s["ghcn_id"] for s in STATIONS}) == len(STATIONS)
    for s in STATIONS:
        for month in (1, 7):
            t = dt.datetime(2024, month, 1, tzinfo=ZoneInfo(s["timezone"]))
            assert t.utcoffset() - t.dst() == dt.timedelta(hours=s["standard_offset_h"])


def test_daily():
    def parse(data):
        return noaa.read_daily(gzip.compress(data), SID, "2024-01-11", "2024-03-10")

    obs = parse(DAILY)
    assert list(obs) == ["tmax", "tmin", "pcp"]
    assert obs.index.name == "date" and type(obs.index[0]) is dt.date
    assert obs.iloc[-1].tolist() == [10, 6.1, 5.3]
    assert obs.iloc[0].pcp == 0 and obs.iloc[1:-1].isna().all().all()
    bad = DAILY.replace(b"100,,,", b"100,,X,").replace(b"61,,,", b"-9999,,,")
    assert parse(bad.replace(b"53,,,", b"53,I,,")).iloc[-1].isna().all()
    assert parse(DAILY.replace(b"2400", b"0700")).isna().all().all()
    assert parse(DAILY.replace(b",W,", b",S,")).isna().all().all()


def test_metric_attributes():
    assert "includeAttributes=true" in noaa.daily_url(SID, "2024-03-10", "2024-03-10")
    row = {"DATE": "2024-03-10", "TMAX": "10.0", "TMIN": "6.1", "PRCP": "5.3",
           "TMAX_ATTRIBUTES": ",X,W,2400", "TMIN_ATTRIBUTES": ",,W,2400",
           "PRCP_ATTRIBUTES": "T,,W,2400"}
    d = noaa.parse_daily([row]).iloc[0]
    assert pd.isna(d.tmax) and d.tmin == 6.1 and d.pcp == 0
    row["PRCP_ATTRIBUTES"] = "T,X,W,2400"
    assert pd.isna(noaa.parse_daily([row]).iloc[0].pcp)


def test_hourly():
    h = noaa.read_hourly(HOURLY, SID, 2024)
    assert str(h.index.tz) == "UTC" and len(h) == 4
    assert h.temp.iloc[:3].tolist() == [9.4, 8.9, 10]
    assert pd.isna(h.temp.iloc[-1])
    assert noaa.read_hourly(HOURLY.replace(b"343", b"223"), SID, 2024).temp.isna().all()
    with pytest.raises(ValueError):
        noaa.read_hourly(HOURLY, SID, 2025)


@pytest.mark.parametrize("day", ["2024-03-10", "2024-11-03"])
def test_airport_model_day(day):
    # Synthetic boundary impulses, not station measurements.
    times = pd.date_range(day + " 08:00", periods=25, freq="h", tz="UTC")
    payload = {"hourly": {"time": times, "temperature_2m_previous_day1": list(range(25)),
                          "precipitation_previous_day1": list(range(25))}}
    result = noaa.airport_runs_daily(payload, SEA)[1].loc[dt.date.fromisoformat(day)]
    assert (result.tmin, result.tmax, result.pcp) == (0, 23, sum(range(1, 25)))


def test_restart_and_utc_edges(tmp_path, monkeypatch):
    calls = []

    def download(url):
        calls.append(url)
        if url.endswith(".gz"):
            return gzip.compress(DAILY)
        if len(calls) == 3:
            raise TimeoutError
        # Shift the excerpt's year to exercise partitions, not as real observations.
        return HOURLY.replace(b"2024", url.split("/")[-3].encode())

    monkeypatch.setattr(job, "download", download)
    with pytest.raises(TimeoutError):
        job.history(tmp_path, SEA, 2024)
    job.history(tmp_path, SEA, 2024)
    assert calls.count(noaa.daily_file(SID)) == calls.count(noaa.hourly_file(SID, 2024)) == 1
    path = tmp_path / "2024-2025/KSEA/hourly.csv"
    data = pd.read_csv(path, index_col=0, parse_dates=True)
    assert data.index[0] == pd.Timestamp("2024-01-01 08:00Z")
    assert data.index[-1] == pd.Timestamp("2026-01-01 07:00Z")
    for day in ("2024-03-10", "2024-11-03"):
        assert ((data.index - pd.Timedelta(hours=8)).date == dt.date.fromisoformat(day)).sum() == 24
    before = calls.copy()
    job.history(tmp_path, SEA, 2024)
    assert calls == before
    (tmp_path / "raw" / f"{SID}.csv.gz").write_bytes(b"broken")
    job.history(tmp_path, SEA, 2024)
    assert calls == before + [noaa.daily_file(SID)]
