"""The pilot fingerprints cover the values and missing hours that drive the original score."""
import datetime as dt
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/research/batch2"))
import annual_pilot as pilot


def test_forecast_hash_preserves_missing_values_and_normalizes_numeric_types(monkeypatch):
    times = ["2025-11-01T00:00", "2025-11-01T01:00"]
    monkeypatch.setattr(pilot, "HOURS", times)
    units = {k: "°C" if k.startswith("temperature") else "mm" for k in pilot.FIELDS}
    doc = {"hourly_units": units, "hourly": {"time": times, **{k: [1, None] for k in units}},
           "utc_offset_seconds": 0}
    original = pilot.fingerprint_model(doc)
    doc["hourly"][pilot.FIELDS[0]][0] = 1.0
    assert pilot.fingerprint_model(doc) == original
    doc["hourly"][pilot.FIELDS[0]][1] = 0
    assert pilot.fingerprint_model(doc) != original
    doc["hourly"]["time"] = list(reversed(times))
    with pytest.raises(ValueError, match="UTC"):
        pilot.fingerprint_model(doc)


def test_station_hash_detects_duplicate_days_and_another_station(monkeypatch):
    monkeypatch.setattr(pilot, "DAYS", [dt.date(2025, 11, 1)])
    feature = {"id": "1064324.2025.11.1", "properties": {
        "LOCAL_DATE": "2025-11-01 00:00:00", "MAX_TEMPERATURE": 10, "MIN_TEMPERATURE": 3.0,
        "TOTAL_PRECIPITATION": None}}
    assert pilot.fingerprint_daily({"features": [feature]}) == pilot.checksum([["2025-11-01", 10., 3., None]])
    with pytest.raises(ValueError, match="duplicated"):
        pilot.fingerprint_daily({"features": [feature, feature]})
    with pytest.raises(ValueError, match="station"):
        pilot.fingerprint_daily({"features": [feature | {"id": "other.2025.11.1"}]})
