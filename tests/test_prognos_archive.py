import csv
import datetime as dt
import gzip
import json
import sys
import urllib.parse
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import prognos_archive as pa  # noqa: E402

NOW = dt.datetime(2026, 12, 25, 17, tzinfo=dt.timezone.utc)


def row(i, value=273.15, unit="K", var="AirTemp"):
    return {"id": f"r{i}", "geometry": {"coordinates": [-128.63, 54.05, 109.0]},
            "properties": {"station_network": "ca", "ade_id": f"S{i}", "variable": var, "unit": unit,
                           "forecast_leadtime": "PT024H", "forecast_value": value}}


def service(total, short=0):
    def get(url):
        q = dict(urllib.parse.parse_qsl(url.split("?")[1]))
        a = int(q["offset"])
        rows = [row(i, var=q["variable"]) for i in range(a, min(a + pa.PAGE, total - short))]
        return json.dumps({"numberMatched": total, "features": rows}).encode()
    return get


def test_only_settled_runs_the_service_still_keeps():
    runs = pa.wanted_runs(NOW)
    assert runs[-1] == dt.datetime(2026, 12, 25, 0, tzinfo=dt.timezone.utc)   # 12 UTC is still arriving
    assert runs[0] == dt.datetime(2026, 12, 19, 0, tzinfo=dt.timezone.utc)


def test_every_page_is_read_and_a_short_answer_is_refused(monkeypatch):
    monkeypatch.setattr(pa, "PAGE", 10)
    assert len(pa.pull("rdps", "AirTemp", NOW, service(23), lambda s: None)) == 23
    with pytest.raises(ValueError, match="21 of 23"):
        pa.pull("rdps", "AirTemp", NOW, service(23, short=2), lambda s: None)


def test_units():
    assert pa.value_in(row(1, 273.4)["properties"]) == 0.2
    assert pa.value_in(row(1, 10, "km/h")["properties"]) == 10
    with pytest.raises(ValueError):
        pa.value_in(row(1, 10, "kt")["properties"])


def test_a_run_is_saved_once_and_a_failed_one_is_tried_again(tmp_path):
    said = []
    assert pa.run(tmp_path, NOW, service(3, short=1), lambda s: None, said.append) == 1
    assert not list(tmp_path.glob("*/*.gz"))
    assert pa.run(tmp_path, NOW, service(3), lambda s: None, said.append) == 0
    files = list(tmp_path.glob("rdps/*.gz"))
    assert len(files) == 13
    rows = list(csv.DictReader(gzip.open(files[0], "rt")))
    assert len(rows) == 9 and rows[0] == {"var": "AirTemp", "lead_h": "24", "network": "ca", "station": "S0", "value": "0.0"}
    assert json.loads((tmp_path / "stations.json").read_text())["ca:S1"] == [-128.63, 54.05, 109.0]

    def none(url):
        raise AssertionError("asked again")
    assert pa.run(tmp_path, NOW, none, lambda s: None, said.append) == 0
