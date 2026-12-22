"""Tests for enriching published ECCC city-page alerts with full GeoMet text (WEBJ Part A).

Offline fixtures only, no network calls.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

from wxc import citypage  # noqa: E402
from wxc import geomet_alerts as ga  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc.refresh import _write_json  # noqa: E402
import test_publish as tp  # noqa: E402

SCHEMA = json.loads((ROOT / "docs" / "place-v1.schema.json").read_text())
NOW = tp.NOW
PLACE = {
    **tp.PLACE,
    "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"},
}
SQUARE = [[-129.0, 53.5], [-128.0, 53.5], [-128.0, 54.5], [-129.0, 54.5], [-129.0, 53.5]]

ISSUED = ga.iso(NOW - 3600)
EXPIRES = ga.iso(NOW + 6 * 3600)

SNOW_CITY = {
    "type": "warning",
    "priority": "high",
    "colour": "yellow",
    "description": "YELLOW WARNING - SNOWFALL",
    "issued_at": ISSUED,
    "expires_at": EXPIRES,
    "url": "https://weather.gc.ca/warnings/report_e.html?bc24#snow",
}


def _poly():
    return {"type": "Polygon", "coordinates": [SQUARE]}


def _feature(**over):
    props = {
        "alert_code": "SFW",
        "alert_type": "warning",
        "alert_name_en": "snowfall warning",
        "alert_short_name_en": "snowfall",
        "publication_datetime": ISSUED,
        "expiration_datetime": EXPIRES,
        "validity_datetime": ISSUED,
        "event_end_datetime": EXPIRES,
        "alert_text_en": "SAMPLE snowfall warning body.   \n  ",
        "risk_colour_en": "yellow",
        "confidence_en": "high  ",
        "impact_en": "moderate\t",
        "feature_name_en": "North Coast - inland sections\n",
        "province": "BC",
        "status_en": "continued",
        "feature_id": "SAMPLE-1",
    }
    props.update(over)
    return {"type": "Feature", "geometry": _poly(), "properties": props}


def _answer(*features):
    return {
        "type": "FeatureCollection",
        "features": list(features),
        "numberMatched": len(features),
        "numberReturned": len(features),
    }


def _write_city_alerts(store: Path, warnings: list[dict], checked_at: int = NOW - 30):
    sent = dt.datetime.fromtimestamp(NOW - 600, dt.timezone.utc).strftime("%Y%m%dT%H%M%S.000Z")
    saved = {
        "format": citypage.SAVED_FORMAT,
        "file": f"{sent}_MSC_CitypageWeather_s0000756_en.xml",
        "site": "s0000756",
        "name": "Kitimat",
        "issued_at": ga.iso(NOW - 1800),
        "utc_offset_h": -8.0,
        "periods": [],
        "warnings": warnings,
        "warnings_malformed": 0,
    }
    _write_json(store / PLACE["id"] / citypage.SAVED, saved)
    _write_json(store / PLACE["id"] / citypage.CHECKED, citypage.receipt(saved, checked_at))


def _publish(tmp_path: Path, warnings: list[dict], features: list[dict] | None, *,
             geomet_ok: bool = True, geomet_at: int = NOW, checked_at: int = NOW - 30,
             alerts_only: bool = False) -> dict:
    store = tp.make_store(tmp_path / "store")
    out = tmp_path / "public"
    _write_city_alerts(store, warnings, checked_at=checked_at)
    if features is not None:
        if geomet_ok:
            get = lambda url: _answer(*features)
        else:
            def get(url):
                raise RuntimeError("network error")
        ga.shadow_run([PLACE], store, get=get, echo=lambda *a: None, clock=lambda: geomet_at)
    if alerts_only:
        out.mkdir(parents=True, exist_ok=True)
        existing = {
            "schema_version": 1,
            "place": {"id": PLACE["id"], "name": PLACE["name"]},
            "issued_at": ga.iso(NOW - 300),
            "days": [],
            "alerts": {"events": [], "ended": []},
        }
        (out / f"{PLACE['id']}.json").write_text(json.dumps(existing))
    return pb.publish(PLACE, tp.CFG, store, out, now=NOW, echo=lambda *a: None, alerts_only=alerts_only)


def test_single_match_adds_full_text_fields_and_validates_schema(tmp_path):
    doc = _publish(tmp_path, [SNOW_CITY], [_feature()])
    jsonschema.validate(doc, SCHEMA)
    (ev,) = doc["alerts"]["events"]
    assert ev["description"] == "YELLOW WARNING - SNOWFALL"
    assert ev["text"] == "SAMPLE snowfall warning body."
    assert ev["impact"] == "moderate"
    assert ev["confidence"] == "high"
    assert ev["area"] == "North Coast - inland sections"
    # Credit and safety fields unchanged
    assert doc["alerts"]["credit"] == citypage.CREDIT_TEXT
    assert doc["alerts"]["check_verified"] is True
    assert doc["alerts"]["stale"] is False


def test_single_match_also_enriches_alerts_only_publish(tmp_path):
    doc = _publish(tmp_path, [SNOW_CITY], [_feature()], alerts_only=True)
    (ev,) = doc["alerts"]["events"]
    assert ev["text"] == "SAMPLE snowfall warning body."
    assert ev["impact"] == "moderate"
    assert ev["confidence"] == "high"
    assert ev["area"] == "North Coast - inland sections"


def test_no_match_adds_nothing(tmp_path):
    # Different type, different alert name, and non-overlapping times must none of them match
    non_matching = [
        _feature(alert_type="watch", alert_name_en="snowfall warning"),
        _feature(alert_type="warning", alert_name_en="wind warning"),
        _feature(
            alert_type="warning",
            alert_name_en="snowfall warning",
            publication_datetime=ga.iso(NOW + 7 * 3600),
            expiration_datetime=ga.iso(NOW + 12 * 3600),
            validity_datetime=ga.iso(NOW + 7 * 3600),
            event_end_datetime=ga.iso(NOW + 12 * 3600),
        ),
    ]
    doc = _publish(tmp_path, [SNOW_CITY], non_matching)
    jsonschema.validate(doc, SCHEMA)
    (ev,) = doc["alerts"]["events"]
    for key in ("text", "impact", "confidence", "area"):
        assert key not in ev


def test_two_matches_adds_nothing(tmp_path):
    # Two distinct GeoMet snowfall warnings overlapping the same citypage alert
    first = _feature(alert_code="SFW1", alert_text_en="First bulletin")
    second = _feature(alert_code="SFW2", alert_text_en="Second bulletin",
                      publication_datetime=ga.iso(NOW - 1800))
    doc = _publish(tmp_path, [SNOW_CITY], [first, second])
    jsonschema.validate(doc, SCHEMA)
    (ev,) = doc["alerts"]["events"]
    for key in ("text", "impact", "confidence", "area"):
        assert key not in ev


def test_missing_or_failed_or_different_run_geomet_adds_nothing(tmp_path):
    # 1. No GeoMet run saved at all
    doc_missing = _publish(tmp_path / "missing", [SNOW_CITY], None)
    jsonschema.validate(doc_missing, SCHEMA)
    (ev1,) = doc_missing["alerts"]["events"]
    for key in ("text", "impact", "confidence", "area"):
        assert key not in ev1

    # 2. Failed GeoMet run
    doc_failed = _publish(tmp_path / "failed", [SNOW_CITY], [_feature()], geomet_ok=False)
    (ev2,) = doc_failed["alerts"]["events"]
    for key in ("text", "impact", "confidence", "area"):
        assert key not in ev2

    # 3. GeoMet run from an earlier run (not the same run as the city page check)
    doc_old = _publish(tmp_path / "old", [SNOW_CITY], [_feature()], geomet_at=NOW - 3600, checked_at=NOW - 30)
    (ev3,) = doc_old["alerts"]["events"]
    for key in ("text", "impact", "confidence", "area"):
        assert key not in ev3


def test_text_with_line_breaks_kept_verbatim_except_trailing_whitespace(tmp_path):
    multiline = "  Snowfall with total amounts of 15 to 25 cm is expected.\n\nWhere:\nInland sections.\n\nWhen:\nTonight through Wednesday morning.\n   \n"
    doc = _publish(tmp_path, [SNOW_CITY], [_feature(alert_text_en=multiline)])
    jsonschema.validate(doc, SCHEMA)
    (ev,) = doc["alerts"]["events"]
    assert ev["text"] == (
        "  Snowfall with total amounts of 15 to 25 cm is expected.\n\n"
        "Where:\nInland sections.\n\n"
        "When:\nTonight through Wednesday morning."
    )
