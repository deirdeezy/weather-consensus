"""Tests for ALERT1 fast alerts publish, obs --alerts-only, conflict-safe ECCC sync, and workflows."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage, publish as pub  # noqa: E402
from scripts import obs as obs_script  # noqa: E402
from scripts import sync_eccc_alerts as sync_alerts  # noqa: E402

PLACE = {
    "id": "kitimat",
    "name": "Kitimat",
    "lat": 54.0536,
    "lon": -128.6336,
    "elevation_m": 98,
    "timezone": "America/Vancouver",
    "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"},
    "obs_station": {"network": "ECCC", "climate_id": "1064324", "name": "Kitimat Forest Ave",
                    "lat": 54.0564, "lon": -128.6041, "elevation_m": 106},
    "nearby_stations": {"network": "BC-ENV-AQ", "stations": [{"id": "E223615", "name": "Whitesail"}]},
    "status": "catalogue",
    "truth": None,
}
NOW = 1_797_225_600  # 2026-12-14T05:20:00Z


def _write_alert_state(store: Path, file_name: str, warnings: list[dict], checked_at: str):
    folder = store / "kitimat"
    folder.mkdir(parents=True, exist_ok=True)
    saved = {
        "format": citypage.SAVED_FORMAT,
        "site": "s0000756",
        "name": "Kitimat",
        "file": file_name,
        "fetched_at": checked_at,
        "issued_at": "2026-12-14T05:00:00Z",
        "utc_offset_h": -8.0,
        "periods": [],
        "warnings": warnings,
        "warnings_malformed": 0,
    }
    checked = {
        "checked_at": checked_at,
        "site": "s0000756",
        "file": file_name,
        "file_sent_at": citypage._name_iso(file_name),
        "binding": citypage.binding(saved),
    }
    (folder / citypage.SAVED).write_text(json.dumps(saved))
    (folder / citypage.CHECKED).write_text(json.dumps(checked))


def test_publish_alerts_only_in_place_rewrites_only_alerts(tmp_path):
    store, out = tmp_path / "store", tmp_path / "public"
    out.mkdir()
    existing = {
        "schema_version": 1,
        "place": {"id": "kitimat", "name": "Kitimat"},
        "issued_at": "2026-12-14T04:55:00Z",
        "fresh_data_at": "2026-12-14T04:10:00Z",
        "days": [{"date": "2026-12-14", "high": 2.0, "low": -1.0}],
        "alerts": {"events": [], "ended": [], "checked_at": "2026-12-14T04:55:00Z"},
    }
    (out / "kitimat.json").write_text(json.dumps(existing))
    warning = {
        "type": "warning",
        "priority": "urgent",
        "colour": "yellow",
        "description": "YELLOW WARNING - SNOWFALL",
        "issued_at": "2026-12-14T05:18:00Z",
        "expires_at": "2026-12-15T05:00:00Z",
        "url": "https://weather.gc.ca/warnings/report_e.html?bc24#snow1",
    }
    _write_alert_state(
        store,
        "20261214T051830.000Z_MSC_CitypageWeather_s0000756_en.xml",
        [warning],
        "2026-12-14T05:19:00Z",
    )

    cfg = {"deterministic_pool": ["ecmwf_ifs"]}
    doc = pub.publish(PLACE, cfg, store, out, now=NOW, alerts_only=True)

    written = json.loads((out / "kitimat.json").read_text())
    assert written == doc
    # Everything except alerts is preserved verbatim
    for k in ("schema_version", "place", "issued_at", "fresh_data_at", "days"):
        assert written[k] == existing[k]
    assert len(written["alerts"]["events"]) == 1
    assert written["alerts"]["events"][0]["description"] == "YELLOW WARNING - SNOWFALL"
    assert written["alerts"]["credit"] == citypage.CREDIT_TEXT
    assert "Weather Consensus is not Environment Canada" in written["alerts"]["note"]
    # No log files created
    assert not (store / "kitimat" / "now_log.jsonl").exists()
    assert not (store / "kitimat" / "consensus_log.jsonl").exists()
    assert not (store / "kitimat" / "issue_ledger.jsonl").exists()


def test_obs_alerts_only_skips_stations_and_bcair(tmp_path, monkeypatch):
    fetched_sites = []

    def fake_citypage(place, store, cache=None):
        fetched_sites.append(place["id"])
        return {"file": "20261214T051830.000Z_MSC_CitypageWeather_s0000756_en.xml",
                "new": True, "issued_at": "2026-12-14T05:00:00Z", "logged": False}

    monkeypatch.setattr(obs_script, "STORE", tmp_path)
    monkeypatch.setattr(obs_script.catalogue_places, "selected", lambda req: [PLACE])
    monkeypatch.setattr(obs_script.citypage, "fetch", fake_citypage)
    monkeypatch.setattr(obs_script, "fetch_now", lambda *a, **kw: pytest.fail("fetch_now called"))
    monkeypatch.setattr(obs_script, "archive", lambda *a, **kw: pytest.fail("archive called"))
    monkeypatch.setattr(obs_script.bcair, "fetch", lambda *a, **kw: pytest.fail("bcair called"))
    monkeypatch.setattr(obs_script, "alerts_shadow", lambda places: None)  # no network in tests
    monkeypatch.setattr(sys, "argv", ["obs.py", "--alerts-only"])

    assert obs_script.main() == 0
    assert fetched_sites == ["kitimat"]


def test_prefer_record_is_monotonic():
    older = {"site": "s0000756", "file": "20261214T045500.000Z_MSC_CitypageWeather_s0000756_en.xml",
             "checked_at": "2026-12-14T04:56:00Z", "binding": "aaa"}
    newer = {"site": "s0000756", "file": "20261214T052730.000Z_MSC_CitypageWeather_s0000756_en.xml",
             "checked_at": "2026-12-14T05:28:00Z", "binding": "bbb"}
    same_file_unverified = {**newer, "binding": None, "checked_at": "2026-12-14T05:29:00Z"}
    same_file_later_check = {**newer, "checked_at": "2026-12-14T05:30:00Z"}

    assert citypage.prefer_record(older, newer) is newer
    assert citypage.prefer_record(newer, older) is newer
    assert citypage.prefer_record(same_file_unverified, newer) is newer
    assert citypage.prefer_record(newer, same_file_later_check) is same_file_later_check


def _git(cwd: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(cwd), *args], stderr=subprocess.STDOUT).decode().strip()


def test_sync_from_ref_and_save_data_conflict_resolution(tmp_path):
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-b", "data", str(bare)], check=True, stdout=subprocess.DEVNULL)

    c1 = tmp_path / "clone1"
    subprocess.run(["git", "clone", str(bare), str(c1)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _git(c1, "config", "user.name", "test")
    _git(c1, "config", "user.email", "test@example.invalid")
    _write_alert_state(c1, "20261214T040000.000Z_MSC_CitypageWeather_s0000756_en.xml", [], "2026-12-14T04:01:00Z")
    _git(c1, "add", "-A")
    _git(c1, "commit", "-m", "seed")
    _git(c1, "push", "-u", "origin", "HEAD:data")

    # Clone 2 represents a long-running nightly or concurrent refresh checkout
    c2 = tmp_path / "clone2"
    subprocess.run(["git", "clone", "-b", "data", str(bare), str(c2)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _git(c2, "config", "user.name", "test")
    _git(c2, "config", "user.email", "test@example.invalid")

    # Clone 1 (alerts.yml) pushes a brand-new snowfall warning
    warn = [{"type": "warning", "colour": "yellow", "description": "YELLOW WARNING - SNOWFALL",
             "issued_at": "2026-12-14T05:27:00Z", "expires_at": "2026-12-15T05:00:00Z", "url": "https://weather.gc.ca/x"}]
    newer_file = "20261214T052730.000Z_MSC_CitypageWeather_s0000756_en.xml"
    _write_alert_state(c1, newer_file, warn, "2026-12-14T05:28:00Z")
    _git(c1, "add", "-A")
    _git(c1, "commit", "-m", "alerts fast")
    _git(c1, "push", "origin", "HEAD:data")

    # 1. Nightly pre-publish sync adopts the newer warning from origin/data
    _git(c2, "fetch", "origin", "data")
    assert sync_alerts.sync_from_ref(c2, "origin/data") == 2
    assert json.loads((c2 / "kitimat" / citypage.SAVED).read_text())["file"] == newer_file

    # 2. Concurrent older edit on clone2 + save_data.sh rebase keeps the newer file without failing
    c3 = tmp_path / "clone3"
    subprocess.run(["git", "clone", "-b", "data", str(bare), str(c3)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _git(c3, "checkout", "HEAD~1")
    _git(c3, "checkout", "-B", "data")
    older_file = "20261214T051000.000Z_MSC_CitypageWeather_s0000756_en.xml"
    _write_alert_state(c3, older_file, [], "2026-12-14T05:11:00Z")
    (c3 / "kitimat" / "other.txt").write_text("from refresh\n")

    env = {"PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin", "DATA_DIR": str(c3), "DATA_BRANCH": "data"}
    res = subprocess.run(["bash", str(ROOT / "backend/ci/save_data.sh"), "Concurrent refresh"],
                         cwd=ROOT, env={**subprocess.os.environ, **env}, capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr

    # Verify origin/data kept BOTH the newer warning and refresh's other.txt
    _git(c1, "pull", "--ff-only", "origin", "data")
    assert json.loads((c1 / "kitimat" / citypage.SAVED).read_text())["file"] == newer_file
    assert (c1 / "kitimat" / "other.txt").read_text() == "from refresh\n"


def test_workflows_queueing_and_timeouts():
    alerts_yml = (ROOT / ".github/workflows/alerts.yml").read_text()
    refresh_yml = (ROOT / ".github/workflows/refresh.yml").read_text()
    now_yml = (ROOT / ".github/workflows/now.yml").read_text()
    nightly_yml = (ROOT / ".github/workflows/nightly.yml").read_text()
    push_yml = (ROOT / ".github/workflows/warning-push.yml").read_text()

    assert "workflow_dispatch:" in alerts_yml
    assert "schedule:" not in alerts_yml
    assert "group: alerts-fast" in alerts_yml
    assert "group: data-branch" not in alerts_yml
    assert "group: pages-deploy" in alerts_yml
    assert "publisher: alerts" in alerts_yml
    assert "timeout-minutes: 5" in alerts_yml

    assert "group: warning-push" in push_yml
    assert "hourly|now|alerts" in push_yml

    assert "timeout-minutes: 12" in refresh_yml
    assert "timeout-minutes: 8" in now_yml
    assert "timeout-minutes: 25" in nightly_yml
    for text in (refresh_yml, now_yml, nightly_yml):
        assert "group: pages-deploy" in text
