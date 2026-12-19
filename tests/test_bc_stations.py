import datetime as dt
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts"))
import bc_stations as b

DAY = dt.date(2026, 12, 19)


def feature(**p):
    return {"geometry": {"coordinates": [-128.6, 54.0, 98.0]}, "properties": p}


def answers():
    air = ("DATE_PST,STATION_NAME,EMS_ID,LATITUDE,LONGITUDE\n" + "2026-12-19 10:00,Town,E1,54.1,-128.6\n" * 2
           + "2026-12-19 10:00,Lost,E2,,\n").encode()
    snow = b"DATE(UTC),1A01P Lake\n2026-12-19 17:00,-11.8\n"
    a = {u: (air if n.startswith("air") else snow) for n, (u, _) in b.DAILY.items()}
    bc = dict(province_territory="British Columbia", name="X")
    a[b.ECCC_STATIONS] = json.dumps({"features": [feature(msc_id="1", data_provider="MSC", **bc),
                                                  feature(msc_id="2", data_provider="NAV CANADA", **bc)]}).encode()
    a[b.AIR_STATIONS] = b"EMS_ID,HEIGHT(m)\nE1,65\n"
    snowy = dict(LOCATION_NAME="Lake", LATITUDE=53.0, LONGITUDE=-118.5, ELEVATION=1800)
    a[b.SNOW_STATIONS] = json.dumps({"features": [feature(LOCATION_ID="1A01P", **snowy),
                                                  feature(LOCATION_ID="9Z99P", **snowy)]}).encode()
    for back in range(1, 15):
        a[b.eccc_url(DAY - dt.timedelta(days=back))] = json.dumps({"numberMatched": 1, "features": [{}]}).encode()
    return a


def test_saves_as_sent_and_lists_open_stations(tmp_path):
    a = answers()
    assert b.run(tmp_path, DAY, a.__getitem__) == 0
    s = json.loads((tmp_path / "stations.json").read_text())["stations"]
    assert [x["id"] for x in s] == ["air-E1", "eccc-1", "snow-1A01P"]  # no NAV CANADA, no missing coordinates
    assert [x["elevation_m"] for x in s] == [65, 98, 1800]
    saved = tmp_path / "daily/2026-12-19/air/TEMP.csv.gz"
    assert gzip.decompress(saved.read_bytes()) == a[b.DAILY["air/TEMP.csv"][0]]
    daily = gzip.decompress((tmp_path / "daily/2026-12-19/eccc/climate-daily.json.gz").read_bytes())
    assert len(json.loads(daily)["features"]) == 14
    assert not list(tmp_path.rglob("*.part"))


def test_one_bad_file_does_not_stop_the_rest_or_drop_stations(tmp_path):
    b.run(tmp_path, DAY, answers().__getitem__)
    before = (tmp_path / "stations.json").read_bytes()
    a = answers()
    a[b.DAILY["snow/TA.csv"][0]] = b"<html>busy</html>"
    a[b.eccc_url(DAY - dt.timedelta(days=2))] = json.dumps({"numberMatched": 3, "features": [{}, {}]}).encode()
    log = []
    assert b.run(tmp_path / "x", DAY, a.__getitem__, log=log.append) == 1
    assert (tmp_path / "x/daily/2026-12-19/air/TEMP.csv.gz").exists()
    assert not (tmp_path / "x/daily/2026-12-19/snow/TA.csv.gz").exists()
    assert "incomplete answer: 2 of 3" in log[-1] and "snow/TA.csv" in log[-1]
    b.run(tmp_path, DAY, a.__getitem__)
    assert (tmp_path / "stations.json").read_bytes() == before
