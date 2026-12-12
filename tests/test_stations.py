"""Tests for BC ECCC SWOB station list generation (backend/scripts/stations.py)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import stations as st  # noqa: E402
from wxc import obs  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "stations" / "swob-stations-west.json"


def _fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text())


def test_stations_from_geomet_keeps_only_bc_msc_sorted_by_id():
    raw = _fixture()
    doc = st.stations_from_geomet(raw, now=1_765_497_600)

    assert doc["version"] == 1
    assert doc["source"] == "GeoMet swob-stations"
    assert doc["fetched_at"] == "2025-12-12T00:00:00Z"

    rows = doc["stations"]
    assert len(rows) >= st.MIN_STATIONS

    ids = [r["id"] for r in rows]
    assert ids == sorted(ids)
    assert len(ids) == len(set(ids))

    # Every returned station must come from BC and MSC in the fixture (no NAV CANADA or other provinces).
    by_msc = {
        str(f["properties"]["msc_id"]): f["properties"]
        for f in raw["features"]
        if f["properties"].get("msc_id") is not None
    }
    for row in rows:
        props = by_msc[row["id"]]
        assert props["province_territory"] == "British Columbia"
        assert props["data_provider"] == obs.ECCC_PROVIDER
        assert set(row.keys()) == {"id", "name", "lat", "lon", "elevation_m", "network"}

    # NAV CANADA station from the fixture must be excluded (Bella Bella Campbell Island).
    assert "1060815" not in ids

    # Smithers and Kitimat stations must be present with exact names.
    by_id = {r["id"]: r for r in rows}
    assert "1077501" in by_id
    assert by_id["1077501"]["name"] == "Smithers Airport Auto"
    assert by_id["1077501"]["elevation_m"] == 520.197
    assert by_id["1077501"]["network"] == "CA"

    assert "1064324" in by_id
    assert by_id["1064324"]["name"] == "Kitimat Forest Ave"
    assert by_id["1064324"]["elevation_m"] == 106.354
    assert by_id["1064324"]["network"] == "CA"


def test_stations_from_geomet_handles_missing_elevation():
    reply = {
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-128.604077, 54.056434]},
                "properties": {
                    "msc_id": "1064324",
                    "name": "KITIMAT FOREST AVE",
                    "province_territory": "British Columbia",
                    "data_provider": "MSC",
                    "dataset_network": "CA",
                },
            }
        ]
    }
    doc = st.stations_from_geomet(reply, now=1_765_497_600)
    assert len(doc["stations"]) == 1
    assert doc["stations"][0]["elevation_m"] is None


def test_main_writes_when_at_least_50_stations(tmp_path: Path):
    out = tmp_path / "stations" / "bc.json"
    raw = _fixture()
    rc = st.main(["--out", str(out)], get=lambda url: raw, now=1_765_497_600, echo=lambda _: None)
    assert rc == 0
    assert out.exists()
    written = json.loads(out.read_text())
    assert len(written["stations"]) >= st.MIN_STATIONS


def test_main_under_50_guard_keeps_old_file_and_exits_nonzero(tmp_path: Path):
    out = tmp_path / "stations" / "bc.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    old_content = '{"version":1,"stations":[{"id":"old"}]}\n'
    out.write_text(old_content)

    short_reply = {"features": _fixture()["features"][:10]}
    rc = st.main(["--out", str(out)], get=lambda url: short_reply, now=1_765_497_600, echo=lambda _: None)
    assert rc != 0
    assert out.read_text() == old_content


def test_main_network_failure_keeps_old_file_and_exits_nonzero(tmp_path: Path):
    out = tmp_path / "stations" / "bc.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    old_content = '{"version":1,"stations":[{"id":"old"}]}\n'
    out.write_text(old_content)

    def fail(_url: str):
        raise RuntimeError("offline")

    rc = st.main(["--out", str(out)], get=fail, now=1_765_497_600, echo=lambda _: None)
    assert rc != 0
    assert out.read_text() == old_content
