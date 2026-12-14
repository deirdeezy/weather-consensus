"""Tests for backend/scripts/backfill_long.py (job 32: paced Single Runs backfill, no network)."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

from wxc import horizon as hz  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import score as sc  # noqa: E402


ISSUE = dt.date(2026, 12, 12)
SMALL_CFG = {
    "deterministic_pool": ["ecmwf_ifs", "gfs_seamless"],
    "docs_ids": {"gfs_seamless": "ncep_gfs_seamless"},
}
SMALL_PLACES = {
    "places": [
        {"id": "victoria", "name": "Victoria", "lat": 48.4284, "lon": -123.3656,
         "elevation_m": 21, "timezone": "America/Vancouver",
         "truth": {"network": "ECCC", "climate_id": "1018611", "station": "Victoria Gonzales CS"},
         "status": "catalogue"},
        {"id": "yuma", "name": "Yuma", "lat": 32.6927, "lon": -114.6277,
         "elevation_m": 63, "timezone": "America/Phoenix",
         "truth": {"network": "NOAA", "station_id": "USW00003145", "station": "Yuma MCAS"},
         "status": "catalogue"},
    ]
}
SAMPLE_PAYLOAD = {
    "hourly": {
        "time": ["2026-12-01T00:00"],
        "temperature_2m": [5.0],
        "precipitation": [0.0],
    }
}


def _seed_saved(store: Path, place_id: str, model: str, day: dt.date, *, missing_marker: bool = False) -> Path:
    path = hz.single_run_path(store, place_id, model, day)
    if missing_marker:
        path = path.with_suffix(".missing")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("not available")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(SAMPLE_PAYLOAD))
    return path


def test_long_days_matches_score_fetch_long():
    import backfill_long as bl

    days = bl.long_days(ISSUE)
    expected_first = max(hz.SINGLE_RUNS_FROM, ISSUE - dt.timedelta(days=sc.HISTORY_DAYS))
    expected = [expected_first + dt.timedelta(days=i) for i in range((ISSUE - expected_first).days)]
    assert days == expected
    assert len(days) == sc.HISTORY_DAYS
    assert days[0] == dt.date(2026, 5, 26)
    assert days[-1] == dt.date(2026, 12, 11)


def test_dry_run_reports_missing_and_weighted_cost_without_calls_or_writes(tmp_path, monkeypatch, capsys):
    import backfill_long as bl

    store = tmp_path / "store"
    days = [dt.date(2026, 12, 9), dt.date(2026, 12, 10), dt.date(2026, 12, 11)]
    # Pre-seed 1 saved json and 1 .missing gap for victoria -> 4 missing of 6; yuma -> 6 missing of 6
    _seed_saved(store, "victoria", "ecmwf_ifs", days[0])
    _seed_saved(store, "victoria", "gfs_seamless", days[1], missing_marker=True)

    called = []

    def fail_get(url, **kw):
        called.append(url)
        raise AssertionError("dry-run must make no network calls")

    monkeypatch.setattr(bl, "load_config", lambda: (SMALL_PLACES["places"], SMALL_CFG))
    monkeypatch.setattr(bl, "long_days", lambda issue: list(days))
    monkeypatch.setattr(om, "usage", [])

    rc = bl.main(["--store", str(store), "--places", "victoria,yuma", "--dry-run", "--issue", ISSUE.isoformat()],
                 get=fail_get)
    out = capsys.readouterr().out
    assert rc == 0
    assert called == []
    assert "victoria:" in out and "missing 4" in out and "already there 2" in out and "left 4" in out
    assert "4.0" in out
    assert "yuma:" in out and "missing 6" in out and "already there 0" in out and "left 6" in out
    assert "10.0" in out
    assert not (store / "yuma").exists()
    assert not (store / "refusals.jsonl").exists()


def test_dry_run_on_nonexistent_store_writes_nothing(tmp_path, monkeypatch, capsys):
    import backfill_long as bl

    store = tmp_path / "does_not_exist"
    days = [dt.date(2026, 12, 10), dt.date(2026, 12, 11)]
    monkeypatch.setattr(bl, "load_config", lambda: (SMALL_PLACES["places"], SMALL_CFG))
    monkeypatch.setattr(bl, "long_days", lambda issue: list(days))

    rc = bl.main(["--store", str(store), "--places", "victoria", "--dry-run", "--issue", ISSUE.isoformat()],
                 get=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no calls")))
    assert rc == 0
    assert not store.exists()
    assert "victoria:" in capsys.readouterr().out


def test_backfill_skips_saved_reuses_fetch_single_runs_and_stops_at_max_calls(tmp_path, monkeypatch, capsys):
    import backfill_long as bl

    store = tmp_path / "store"
    days = [dt.date(2026, 12, 9), dt.date(2026, 12, 10), dt.date(2026, 12, 11)]
    # Victoria already has 2 of 6 (1 json + 1 .missing) -> 4 missing; Yuma has 0 of 6 -> 6 missing.
    _seed_saved(store, "victoria", "ecmwf_ifs", days[0])
    _seed_saved(store, "victoria", "gfs_seamless", days[1], missing_marker=True)

    urls = []

    def fake_get(url, **kw):
        urls.append(url)
        return SAMPLE_PAYLOAD

    fetch_spy = []
    real_fetch = hz.fetch_single_runs

    def spy_fetch(*a, **kw):
        fetch_spy.append((a[0]["id"], list(a[1]), list(a[2])))
        return real_fetch(*a, **kw)

    monkeypatch.setattr(bl, "load_config", lambda: (SMALL_PLACES["places"], SMALL_CFG))
    monkeypatch.setattr(bl, "long_days", lambda issue: list(days))
    monkeypatch.setattr(bl.hz, "fetch_single_runs", spy_fetch)
    monkeypatch.setattr(om, "pause", lambda s: None)
    monkeypatch.setattr(om, "usage", [])

    # First run: --max-calls 6 -> finishes victoria (4) + fetches 2 of yuma (4 left)
    rc1 = bl.main(["--store", str(store), "--places", "victoria,yuma", "--max-calls", "6",
                   "--issue", ISSUE.isoformat()], get=fake_get)
    out1 = capsys.readouterr().out
    assert rc1 == 0
    assert len(urls) == 6
    assert len(fetch_spy) == 6
    # Verify docs_ids mapping was passed through hz.fetch_single_runs
    assert any("models=ncep_gfs_seamless" in u for u in urls)
    assert "victoria: saved 4, already there 2, left 0" in out1
    assert "yuma: saved 2, already there 0, left 4" in out1
    # Verify nothing written outside --store
    assert list(tmp_path.iterdir()) == [store]

    # Second run: resumes cleanly, skips the 8 already there, fetches remaining 4
    urls.clear()
    rc2 = bl.main(["--store", str(store), "--places", "victoria,yuma", "--max-calls", "10",
                   "--issue", ISSUE.isoformat()], get=fake_get)
    out2 = capsys.readouterr().out
    assert rc2 == 0
    assert len(urls) == 4
    assert "victoria: saved 0, already there 6, left 0" in out2
    assert "yuma: saved 4, already there 2, left 0" in out2
    assert list(tmp_path.iterdir()) == [store]


def test_backfill_stops_immediately_on_rate_limit_refusal_and_reports_left(tmp_path, monkeypatch, capsys):
    import backfill_long as bl

    store = tmp_path / "store"
    days = [dt.date(2026, 12, 9), dt.date(2026, 12, 10), dt.date(2026, 12, 11)]
    calls = []

    def limited_get(url, **kw):
        calls.append(url)
        if len(calls) == 3:
            raise om.LimitRefused("Hourly API request limit exceeded", limit=True)
        return SAMPLE_PAYLOAD

    monkeypatch.setattr(bl, "load_config", lambda: (SMALL_PLACES["places"], SMALL_CFG))
    monkeypatch.setattr(bl, "long_days", lambda issue: list(days))
    monkeypatch.setattr(om, "pause", lambda s: None)
    monkeypatch.setattr(om, "usage", [])

    rc = bl.main(["--store", str(store), "--places", "victoria,yuma", "--issue", ISSUE.isoformat()],
                 get=limited_get)
    out = capsys.readouterr().out
    assert rc == 2
    assert len(calls) == 3  # stopped right after the refusal
    assert "victoria: saved 2, already there 0, left 4" in out
    assert "yuma: saved 0, already there 0, left 6" in out
    assert "rate-limit" in out.lower() or "limit" in out.lower()
    # Refusal logged inside --store only, and failed day was NOT marked .missing
    assert (store / "refusals.jsonl").exists()
    assert list(tmp_path.iterdir()) == [store]


def test_backfill_continues_past_expected_gap_and_marks_missing(tmp_path, monkeypatch, capsys):
    import backfill_long as bl

    store = tmp_path / "store"
    days = [dt.date(2026, 12, 1), dt.date(2026, 12, 2)]

    def gap_get(url, **kw):
        if "2026-12-01" in url and "ecmwf_ifs" in url:
            raise RuntimeError("open-meteo error: The requested model run is not available")
        return SAMPLE_PAYLOAD

    monkeypatch.setattr(bl, "load_config", lambda: (SMALL_PLACES["places"], SMALL_CFG))
    monkeypatch.setattr(bl, "long_days", lambda issue: list(days))
    monkeypatch.setattr(bl.hz, "utc_today", lambda: ISSUE)
    monkeypatch.setattr(om, "pause", lambda s: None)
    monkeypatch.setattr(om, "usage", [])

    rc = bl.main(["--store", str(store), "--places", "victoria", "--issue", ISSUE.isoformat()],
                 get=gap_get)
    out = capsys.readouterr().out
    assert rc == 0
    assert hz.single_run_path(store, "victoria", "ecmwf_ifs", days[0]).with_suffix(".missing").exists()
    assert "victoria: saved 3, already there 0, left 0" in out


def test_pacer_enforces_minute_and_hour_limits():
    import backfill_long as bl

    now = [0.0]

    def fake_clock():
        return now[0]

    def fake_pause(s):
        assert s >= 0
        now[0] += s

    pacer = bl.Pacer(max_per_minute=550, max_per_hour=4500, clock=fake_clock, pause=fake_pause)
    stamps = []
    for _ in range(4600):
        pacer.wait()
        stamps.append(now[0])

    # Every 60-second window has strictly fewer than 550 calls (at most 550, and with spacing well under).
    assert max(
        sum(1 for t in stamps if s <= t < s + 60.0)
        for s in stamps[::500]
    ) < 550
    # Over 4,500 calls must take more than 3,600 seconds (staying under 4,500 calls/hour).
    assert stamps[4500] - stamps[0] >= 3600.0
    # Minimum spacing is at least om.MIN_GAP_S
    assert all(b - a >= om.MIN_GAP_S - 1e-9 for a, b in zip(stamps, stamps[1:]))
