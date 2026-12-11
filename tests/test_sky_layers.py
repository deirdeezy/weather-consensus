"""ECMWF IFS cloud-layer Single Runs downloader (backend/scripts/sky_models.py)."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import sky_models as sm  # noqa: E402


EXPECTED_VARS = (
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
    "boundary_layer_height",
    "visibility",
    "sunshine_duration",
    "shortwave_radiation",
)


def test_single_run_url():
    url = sm.single_run_url(54.0536, -128.6336, 98, dt.date(2024, 6, 1))
    parsed = urllib.parse.urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == "https://single-runs-api.open-meteo.com/v1/forecast"
    q = urllib.parse.parse_qs(parsed.query)
    assert q["run"] == ["2024-06-01T00:00"]
    assert q["models"] == ["ecmwf_ifs"]
    assert q["forecast_hours"] == ["96"]
    assert q["timezone"] == ["GMT"]
    got_vars = q["hourly"][0].split(",")
    assert len(got_vars) == 8
    assert tuple(got_vars) == EXPECTED_VARS


def test_layers_jobs():
    first = dt.date(2024, 3, 14)
    last = dt.date(2024, 3, 16)
    jobs = sm.layers_jobs(first=first, last=last)
    place_ids = [p["id"] for p in sm.sb.places()]
    assert len(jobs) == 3 * len(place_ids)

    expected_dates = ["2024-03-14", "2024-03-15", "2024-03-16"]
    for pid in place_ids:
        pid_jobs = [(n, u) for n, u in jobs if n.startswith(f"{pid}/")]
        assert [n for n, _ in pid_jobs] == [f"{pid}/{d}" for d in expected_dates]
        for d, (_, u) in zip(expected_dates, pid_jobs):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
            assert q["run"] == [f"{d}T00:00"]


def test_cmd_layers_estimate_makes_no_calls(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sm, "CACHE", tmp_path)
    monkeypatch.setattr(
        sm,
        "layers_jobs",
        lambda: [
            ("kitimat/2024-03-14", sm.single_run_url(54.05, -128.63, 98, dt.date(2024, 3, 14))),
            ("kitimat/2024-03-15", sm.single_run_url(54.05, -128.63, 98, dt.date(2024, 3, 15))),
        ],
    )

    def fail_get_json(*args, **kwargs):
        raise AssertionError("get_json must not be called with --estimate")

    monkeypatch.setattr(sm.om, "get_json", fail_get_json)
    sm.cmd_layers(argparse.Namespace(refresh=False, estimate=True, max_calls=2000))
    out = capsys.readouterr().out
    assert "2 calls" in out
    assert not (tmp_path / "layers" / "kitimat" / "2024-03-14.json").exists()


def test_cmd_layers_writes_skips_stops_and_logs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sm, "CACHE", tmp_path)
    sleeps = []
    monkeypatch.setattr(sm.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(sm.om, "usage", [])

    fake_jobs = [
        ("kitimat/2024-03-14", sm.single_run_url(54.05, -128.63, 98, dt.date(2024, 3, 14))),
        ("kitimat/2024-03-15", sm.single_run_url(54.05, -128.63, 98, dt.date(2024, 3, 15))),
        ("terrace/2024-03-14", sm.single_run_url(54.51, -128.60, 68, dt.date(2024, 3, 14))),
        ("terrace/2024-03-15", sm.single_run_url(54.51, -128.60, 68, dt.date(2024, 3, 15))),
    ]
    monkeypatch.setattr(sm, "layers_jobs", lambda: fake_jobs)

    called = []

    def fake_get_json(url, log=print):
        called.append(url)
        sm.om.usage.append({
            "call": "single-runs-api.open-meteo.com/v1/forecast ecmwf_ifs",
            "cost": "1.0",
            "remaining": "9999",
            "limit": "10000",
            "window": "86400",
        })
        return {"hourly": {"time": ["2024-03-14T00:00"], "cloud_cover": [50]}}

    monkeypatch.setattr(sm.om, "get_json", fake_get_json)

    # First run: stops at --max-calls 2, writes 2 files and 2 ledger lines.
    sm.cmd_layers(argparse.Namespace(refresh=False, estimate=False, max_calls=2))
    out1 = capsys.readouterr().out
    assert len(called) == 2
    assert "2" in out1 and "remain" in out1
    f1 = tmp_path / "layers" / "kitimat" / "2024-03-14.json"
    f2 = tmp_path / "layers" / "kitimat" / "2024-03-15.json"
    f3 = tmp_path / "layers" / "terrace" / "2024-03-14.json"
    assert f1.exists() and f2.exists() and not f3.exists()
    assert json.loads(f1.read_text())["hourly"]["cloud_cover"] == [50]

    ledger = tmp_path / "layers" / "usage.jsonl"
    lines = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    assert len(lines) == 2
    assert all("at" in rec and rec["cost"] == "1.0" for rec in lines)
    assert len(sleeps) == 2
    assert all(s == pytest.approx(60.0 / sm.COST_PER_MIN) for s in sleeps)

    # Second run: skips the 2 existing files and fetches the remaining 2.
    sm.cmd_layers(argparse.Namespace(refresh=False, estimate=False, max_calls=2))
    assert len(called) == 4
    assert f3.exists() and (tmp_path / "layers" / "terrace" / "2024-03-15.json").exists()
    lines = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    assert len(lines) == 4

    # Third run: all 4 exist, skips everything.
    sm.cmd_layers(argparse.Namespace(refresh=False, estimate=False, max_calls=2))
    assert len(called) == 4
