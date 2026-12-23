import json
from pathlib import Path

import pytest

import test_publish as fixture
from wxc import places, publish


def test_flag_and_archive_gate(monkeypatch, tmp_path):
    source = Path("config/places.json").read_text()
    (tmp_path / "places.json").write_text(source)
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    assert [p["id"] for p in places.selected(config=tmp_path)] == ["kitimat"]
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    (tmp_path / "catalogue-archive.json").write_text("{}")
    with pytest.raises(ValueError, match="verified archive"):
        places.selected(config=tmp_path)
    records = {p["id"]: {"start": "2024-01-01", "point": [p["lat"], p["lon"], p["elevation_m"]]}
               for p in json.loads(source)["places"]}
    (tmp_path / "catalogue-archive.json").write_text(json.dumps(records))
    catalogue = places.catalogue(places.selected(config=tmp_path))
    assert [p["id"] for p in catalogue["places"]] == [
        "kitimat", "terrace", "lakelse-lake", "mk-bay-marina",
        "victoria", "powell-river", "squamish", "burnaby",
        "vancouver", "tsawwassen", "ottawa", "yuma",
    ]
    assert [p["station_checked"] for p in catalogue["places"]] == [
        True, True, False, True,
        True, True, True, True,
        True, False, True, True,
    ]  # Terrace: Terrace A since to-do #71; MK Bay: Haisla Village (23 Dec 2026); Tsawwassen: plain (no truth)


@pytest.mark.parametrize("now_only", [False, True])
def test_plain_forecast_without_scores(tmp_path, now_only):
    store = fixture.make_store(tmp_path)
    place = {**fixture.PLACE, "status": "catalogue", "truth": None}
    (store / place["id"] / "scores.json").unlink()
    doc = publish.publish(place, fixture.CFG, store, tmp_path / "out", now=fixture.NOW, now_only=now_only)
    fixture.validate(doc, fixture.strict(fixture.SCHEMA))
    pulls = publish.load_pulls(store, place["id"], fixture.POOL)
    from datetime import date
    for day in doc["days"]:
        assert day["certainty"] is None and day["tier"] is None
        for key, var in [("high", "tmax"), ("low", "tmin"), ("precip_mm", "pcp")]:
            series = [p["daily"][var].get(date.fromisoformat(day["date"])) for p in pulls.values()]
            values = [x for x in series if x is not None and x == x]
            assert day[key] == (round(sum(values) / len(values), 1) if values else None)
    assert doc["place"]["verification_note"] == places.UNVERIFIED
    assert "track_record" not in doc
