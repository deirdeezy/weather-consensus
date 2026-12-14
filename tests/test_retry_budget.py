"""Tests for Open-Meteo per-request timeout, retry cap, call budget, and run deadline."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import openmeteo as om  # noqa: E402
from wxc import refresh as rf  # noqa: E402

PLACE = {"id": "kitimat", "lat": 54.05, "lon": -128.63, "elevation_m": 98}
CFG = {
    "deterministic_pool": ["ecmwf_ifs", "gfs_seamless", "gem_seamless"],
    "meta_paths": {
        "ecmwf_ifs": ["ecmwf_ifs"],
        "gfs_seamless": ["ncep_gfs013"],
        "gem_seamless": ["cmc_gem_gdps"],
    },
    "ensembles": {},
}
NOW = 1_800_000_000
RUN = NOW - 6 * 3600


def test_network_timeout_uses_capped_timeout_and_stops_at_network_tries(monkeypatch):
    timeouts = []
    sleeps = []

    def hanging_urlopen(url, timeout):
        timeouts.append(timeout)
        raise TimeoutError("_ssl.c:983: The handshake operation timed out")

    monkeypatch.setattr(om.urllib.request, "urlopen", hanging_urlopen)
    monkeypatch.setattr(om, "clock", lambda: 1000.0)
    monkeypatch.setattr(om, "pause", lambda s: None)

    with pytest.raises(om.LimitRefused) as exc:
        om.get_json("https://api.open-meteo.com/v1/forecast?models=cmc_gem_seamless",
                    tries=8, log=lambda k, d: None, sleep=sleeps.append)

    assert not exc.value.limit
    assert len(timeouts) == om.NETWORK_MAX_TRIES  # 3, not 8
    assert all(t == om.REQUEST_TIMEOUT_S for t in timeouts)  # 20 s, not 120 s
    # Never sleeps after the final failed try
    assert sleeps == [3, 5]


def test_meta_url_uses_shorter_timeout(monkeypatch):
    timeouts = []

    def failing_urlopen(url, timeout):
        timeouts.append(timeout)
        raise TimeoutError("timed out")

    monkeypatch.setattr(om.urllib.request, "urlopen", failing_urlopen)
    monkeypatch.setattr(om, "clock", lambda: 1000.0)

    with pytest.raises(om.LimitRefused):
        om.get_json("https://api.open-meteo.com/data/cmc_gem_gdps/static/meta.json",
                    tries=3, log=lambda k, d: None, sleep=lambda s: None)

    assert timeouts == [om.META_TIMEOUT_S] * 3


def test_call_budget_caps_slow_tls_hangs(monkeypatch):
    now = [0.0]
    timeouts = []
    sleeps = []

    def slow_tls_urlopen(url, timeout):
        timeouts.append(timeout)
        now[0] += timeout  # simulate a full socket/TLS timeout taking the whole timeout window
        raise TimeoutError("_ssl.c:983: The handshake operation timed out")

    def advance_sleep(s):
        sleeps.append(s)
        now[0] += s

    monkeypatch.setattr(om.urllib.request, "urlopen", slow_tls_urlopen)
    monkeypatch.setattr(om, "clock", lambda: now[0])
    monkeypatch.setattr(om, "pause", lambda s: None)

    with pytest.raises(om.LimitRefused):
        om.get_json("https://api.open-meteo.com/v1/forecast?models=cmc_gem_seamless",
                    tries=8, log=lambda k, d: None, sleep=advance_sleep,
                    timeout=20.0, budget_s=45.0, network_tries=3)

    # Try 1: 20s + 3s sleep = 23s; Try 2: 20s -> elapsed 43s, 43 + 5 >= 45 so stops before Try 3!
    assert len(timeouts) == 2
    assert timeouts == [20.0, 20.0]
    assert sleeps == [3]
    assert now[0] <= 45.0


def test_refresh_respects_run_level_deadline_and_keeps_going(tmp_path):
    now = [0.0]
    pulled_urls = []

    def fake_get(url, tries=8, log=print):
        if "/static/meta.json" in url:
            return {"last_run_initialisation_time": RUN, "last_run_availability_time": NOW - 3600}
        pulled_urls.append(url)
        now[0] += 30.0  # each pull takes 30s
        if "ecmwf_ifs" in url:
            return {"hourly": {"time": ["2026-12-14T00:00"], "temperature_2m": [1.5]}}
        raise om.LimitRefused("The handshake operation timed out", limit=False)

    # Deadline = 40 s: ecmwf_ifs succeeds (30 s), extra hourly skipped or second source exceeds deadline
    res = rf.refresh(PLACE, CFG, tmp_path, now=NOW, get=fake_get, echo=lambda *a: None,
                     deadline=40.0, clock=lambda: now[0])

    assert res["pulled"] == ["ecmwf_ifs"]
    assert "gfs_seamless" in res["failed"]
    assert "gem_seamless" in res["failed"]
    # gem_seamless was skipped without calling fake_get because the budget was already spent
    assert not any("cmc_gem_gdps" in u or "gem_seamless" in u for u in pulled_urls)
    refusals = (tmp_path / "refusals.jsonl").read_text()
    assert "refresh time budget exhausted" in refusals
