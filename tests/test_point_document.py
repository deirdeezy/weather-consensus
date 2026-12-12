"""Tests for plain point full document parity fixtures and schema validation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import parity_fixtures as pf  # noqa: E402
from wxc import hourly as hr  # noqa: E402

SCHEMA = json.loads((ROOT / "docs" / "place-v1.schema.json").read_text())


def test_document_expected_files_match_fresh_run():
    cfg = pf.load_sources_config()
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        meta = json.loads(pf.meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        fresh = pf.build_document_expected(reply, meta, cfg)
        expected_path = pf.document_expected_path_for(reply_path)
        raw = expected_path.read_text()
        assert len(raw.splitlines()) == 1, f"{expected_path.name} must be compact JSON"
        on_disk = json.loads(raw)
        assert on_disk == fresh, f"drift in {expected_path.name}"


def test_document_expected_files_validate_against_place_schema():
    replies = pf.reply_files(pf.PARITY_DIR)
    assert len(replies) >= 3

    for reply_path in replies:
        expected_path = pf.document_expected_path_for(reply_path)
        doc = json.loads(expected_path.read_text())
        jsonschema.validate(doc, SCHEMA)
        assert doc["schema_version"] == 1
        assert doc["place"]["id"] == "point"
        assert doc["place"]["truth_station"] is None
        assert doc["place"]["consensus_only"] is True
        assert doc["place"]["verification_note"] == "local track record unavailable"
        assert doc["weights_as_of"] is None
        assert doc["scores_computed_at"] is None
        assert len(doc["days"]) == 14
        assert all(d["certainty"] is None and d["tier"] is None for d in doc["days"])
        assert len(doc["hourly"]["time"]) == hr.HOURS
        assert doc["hourly"]["method"] == hr.PLAIN_METHOD
        assert doc["hourly"]["verified"] is False
        assert "blocks" in doc
        assert len(doc["blocks"]["time"]) == (hr.BLOCKS_TO_H - hr.HOURS) // hr.BLOCK_H
        assert "today" in doc and doc["today"]["verified"] is False
        assert "now" not in doc
        assert "alerts" not in doc
        assert "track_record" not in doc
        assert "normals" not in doc
        assert "verification" in doc
        assert "now.condition" not in doc["verification"]["unverified"]
