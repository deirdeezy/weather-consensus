"""missing.py must check every place selected by wxc.places (to-do #99)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import missing  # noqa: E402

ISSUE = "2026-11-25"


def _write_scores(store: Path, place_id: str, why: str) -> None:
    path = store / place_id / "scores.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "issue_date": ISSUE,
        "downloads_stale": [
            {
                "download": "previous_runs",
                "source": "ecmwf",
                "why": why,
                "used": "saved copy",
            }
        ],
    }
    path.write_text(json.dumps(payload))


def test_catalogue_place_limit_loss_detected_when_enabled(tmp_path, monkeypatch):
    _write_scores(tmp_path, "terrace", "limit")
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    assert missing.main(["--store", str(tmp_path), "--issue", ISSUE, "--status"]) == 3


def test_catalogue_place_ignored_when_catalogue_unset(tmp_path, monkeypatch):
    _write_scores(tmp_path, "terrace", "limit")
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    assert missing.main(["--store", str(tmp_path), "--issue", ISSUE, "--status"]) == 0


def test_stage1_place_limit_loss_detected_when_catalogue_unset(tmp_path, monkeypatch):
    _write_scores(tmp_path, "kitimat", "limit")
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    assert missing.main(["--store", str(tmp_path), "--issue", ISSUE, "--status"]) == 3


def test_non_limit_stale_entry_returns_zero(tmp_path, monkeypatch):
    _write_scores(tmp_path, "kitimat", "network")
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    assert missing.main(["--store", str(tmp_path), "--issue", ISSUE, "--status"]) == 0
