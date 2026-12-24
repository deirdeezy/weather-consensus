"""Focused safety tests for marine publishing (R2.2, R2.3, R3.1)."""
from __future__ import annotations

import datetime as dt
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import publish_marine as pub  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc.marine import channel as ch  # noqa: E402

ERROR_LINE = "::error::Marine file could not be restored; site not deployed so the last good site stays live"


def _utc(*parts: int) -> int:
    return int(dt.datetime(*parts, tzinfo=dt.timezone.utc).timestamp())


def _iso(ts: int) -> str:
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _feature(updated_ts: int, warnings: list[dict] | None = None) -> dict:
    return {
        "id": ch.AREA["site"],
        "properties": {
            "lastUpdated": _iso(updated_ts),
            "area": {"value": {"en": "Douglas Channel"}},
            "regularForecast": {
                "issuedDatetimeUTC": "2027-01-15T07:00:00Z",
                "locations": [{"weatherCondition": {"wind": {"en": "SAMPLE wind"}}}],
            },
            "warnings": {"locations": [{"events": warnings}]} if warnings else {"locations": []},
        },
    }


def _buoy_text(ts: int, wind: float = 5.0) -> str:
    t = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    return (
        "#YY MM DD hh mm WTMP WVHT WSPD GST WDIR\n"
        "#yr mo dy hr mn degC m m/s m/s degT\n"
        f"{t:%Y %m %d %H %M} MM 0.4 {wind:.1f} MM 180\n"
    )


def _grid(ts: int) -> dict:
    return {
        "latitude": 53.83,
        "longitude": -128.83,
        "hourly_units": {**dict(zip(ch.FIELDS, ch.UNITS)), "time": "unixtime"},
        "hourly": {
            **{k: [v] * 24 for k, v in zip(ch.FIELDS, (10, 359, 20, 0, None))},
            "time": [ts + 3600 * h for h in range(24)],
        },
    }


def _refuse(*_args, **_kwargs):
    raise OSError("network disabled")


def test_official_forward_skew_59s_accepted_and_61s_rejected(tmp_path):
    """R2.2: official lastUpdated 59 s ahead is accepted; 61 s ahead is rejected."""
    now1 = _utc(2027, 1, 15, 8, 10, 0)
    now2 = _utc(2027, 1, 15, 9, 10, 0)
    now3 = _utc(2027, 1, 15, 10, 10, 0)
    state, output = tmp_path / "state", tmp_path / "public" / "marine"

    def read_at(updated_ts: int, buoy_ts: int, warning: str | None = None):
        warnings = [{"name": {"en": warning}, "status": {"en": "IN EFFECT"}}] if warning else None

        def read(url):
            if "ndbc" in url:
                return _buoy_text(buoy_ts)
            return json.dumps(_feature(updated_ts, warnings))

        return read

    first = pub.publish(state, output, now=now1, get=_refuse,
                        read_url=read_at(now1 - 300, now1 - 600), sleep=lambda _: None)
    assert first["official"]["events"] == []

    # 59 s ahead of fetch clock: accepted.
    accepted = pub.publish(
        state, output, now=now2, get=_refuse,
        read_url=read_at(now2 + 59, now2 - 600, warning="SAMPLE Gale warning"),
        sleep=lambda _: None,
    )
    assert [e["name"] for e in accepted["official"]["events"]] == ["SAMPLE Gale warning"]
    assert accepted["official"]["updated"] == now2 + 59
    assert accepted["official"]["checked"] == now2

    # 61 s ahead of fetch clock: rejected; keeps previous verified bulletin.
    rejected = pub.publish(
        state, output, now=now3, get=_refuse,
        read_url=read_at(now3 + 61, now3 - 600, warning="SAMPLE Storm warning"),
        sleep=lambda _: None,
    )
    assert rejected["official"] == accepted["official"]


def test_buoy_forward_skew_59s_accepted_and_61s_rejected(tmp_path):
    """R2.2: buoy observed time 59 s ahead is accepted; 61 s ahead is rejected."""
    buoy_1 = _utc(2027, 1, 15, 8, 0, 0)
    buoy_2 = _utc(2027, 1, 15, 9, 10, 0)
    buoy_3 = _utc(2027, 1, 15, 10, 10, 0)
    state, output = tmp_path / "state", tmp_path / "public" / "marine"

    def read_buoy(buoy_ts: int, wind: float, official_ts: int):
        def read(url):
            if "ndbc" in url:
                return _buoy_text(buoy_ts, wind=wind)
            return json.dumps(_feature(official_ts))

        return read

    first = pub.publish(state, output, now=buoy_1 + 300, get=_refuse,
                        read_url=read_buoy(buoy_1, 4.0, buoy_1), sleep=lambda _: None)
    assert first["buoy"]["observed"] == buoy_1

    # 59 s ahead of fetch clock: accepted.
    second = pub.publish(state, output, now=buoy_2 - 59, get=_refuse,
                         read_url=read_buoy(buoy_2, 7.5, buoy_2 - 300), sleep=lambda _: None)
    assert second["buoy"]["observed"] == buoy_2
    assert second["buoy"]["windMS"] == 7.5

    # 61 s ahead of fetch clock: rejected; keeps previous buoy observation.
    third = pub.publish(state, output, now=buoy_3 - 61, get=_refuse,
                        read_url=read_buoy(buoy_3, 12.0, buoy_3 - 300), sleep=lambda _: None)
    assert third["buoy"] == second["buoy"]


def test_official_refreshes_clock_after_sleep_and_records_real_checked_time(tmp_path, monkeypatch):
    """R2.2: with live clock (now=None), retries refresh the fetch clock and checked time."""
    t0 = _utc(2027, 1, 15, 9, 0, 0)
    clock = [t0]
    monkeypatch.setattr(pub.time, "time", lambda: clock[0])

    state, output = tmp_path / "state", tmp_path / "public" / "marine"
    attempts = [0]

    def fake_sleep(seconds):
        clock[0] += seconds

    def read(url):
        if "ndbc" in url:
            return _buoy_text(t0 - 600)
        attempts[0] += 1
        clock[0] += 2  # simulates the 2 s ECCC pause inside read()
        if attempts[0] == 1:
            raise OSError("temporary failure")
        # 70 s ahead of t0 (would fail against initial clock), but 56 s ahead of real fetch time t0 + 14.
        return json.dumps(_feature(
            t0 + 70,
            warnings=[{"name": {"en": "SAMPLE Gale warning"}, "status": {"en": "IN EFFECT"}}],
        ))

    doc = pub.publish(state, output, now=None, get=_refuse, read_url=read, sleep=fake_sleep)
    assert attempts[0] == 2
    assert doc["official"]["checked"] == t0 + 14
    assert doc["official"]["updated"] == t0 + 70
    assert [e["name"] for e in doc["official"]["events"]] == ["SAMPLE Gale warning"]
    assert doc["published"] >= doc["official"]["checked"]


def test_grid_availability_wait_599s_keeps_old_and_600s_accepts_new(tmp_path):
    """R2.3: grid() waits AVAILABLE_WAIT_S (600 s) from availability before accepting a new run."""
    assert pub.AVAILABLE_WAIT_S is rf.AVAILABLE_WAIT_S
    assert pub.AVAILABLE_WAIT_S == 600

    old_run = _utc(2027, 1, 15, 2, 0, 0)
    new_run = _utc(2027, 1, 15, 8, 0, 0)
    avail = new_run
    now1 = _utc(2027, 1, 15, 7, 30, 0)
    state, output = tmp_path / "state", tmp_path / "public" / "marine"

    def read(url):
        if "ndbc" in url:
            return _buoy_text(now1 - 600)
        return json.dumps(_feature(now1 - 600))

    def get_old(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": old_run, "last_run_availability_time": old_run}
        return _grid(old_run)

    first = pub.publish(state, output, now=now1, get=get_old, read_url=read, sleep=lambda _: None)
    assert {g["run"] for g in first["model"]["grids"]} == {old_run}

    forecast_calls = []

    def get_new(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": new_run, "last_run_availability_time": avail}
        forecast_calls.append(url)
        return _grid(new_run)

    # 599 s after availability: keeps old run and skips forecast fetch.
    wait_599 = pub.publish(state, output, now=avail + 599, get=get_new, read_url=read, sleep=lambda _: None)
    assert forecast_calls == []
    assert {g["run"] for g in wait_599["model"]["grids"]} == {old_run}
    for model in ch.MODELS:
        saved = json.loads((state / ch.AREA["id"] / f"{model}.json").read_text())
        assert saved["run"] == old_run

    # 600 s after availability: accepts the new run.
    wait_600 = pub.publish(state, output, now=avail + 600, get=get_new, read_url=read, sleep=lambda _: None)
    assert len(forecast_calls) == len(ch.MODELS)
    assert {g["run"] for g in wait_600["model"]["grids"]} == {new_run}
    for model in ch.MODELS:
        saved = json.loads((state / ch.AREA["id"] / f"{model}.json").read_text())
        assert saved["run"] == new_run


def test_grid_availability_wait_rejects_when_old_missing_or_expired(tmp_path):
    """R2.3: within the 600 s wait, missing or expired (>18 h) old runs are not kept."""
    old_run = _utc(2027, 1, 14, 12, 0, 0)
    new_run = _utc(2027, 1, 15, 6, 0, 0)
    avail = new_run + 1800  # 06:30 UTC; old_run is 18h 39m 59s old at avail + 599
    state, output = tmp_path / "state", tmp_path / "public" / "marine"
    forecast_calls = []

    def read(url):
        if "ndbc" in url:
            return _buoy_text(old_run)
        return json.dumps(_feature(old_run))

    def get_too_early(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": new_run, "last_run_availability_time": avail}
        forecast_calls.append(url)
        return _grid(new_run)

    # No old run yet: cannot accept within 599 s.
    cold = pub.publish(state, output, now=avail + 599, get=get_too_early, read_url=read, sleep=lambda _: None)
    assert forecast_calls == []
    assert cold["model"]["grids"] == []

    # Save an old run, then test after its 18 h limit has expired.
    def get_old(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": old_run, "last_run_availability_time": old_run}
        return _grid(old_run)

    pub.publish(state, output, now=old_run + 3600, get=get_old, read_url=read, sleep=lambda _: None)
    expired = pub.publish(state, output, now=avail + 599, get=get_too_early, read_url=read, sleep=lambda _: None)
    assert forecast_calls == []
    assert expired["model"]["grids"] == []


def _run_ci_script(tmp_path: Path, script_name: str, marine_publish_rc: int, marine_restore_rc: int):
    (tmp_path / "backend" / "ci").mkdir(parents=True, exist_ok=True)
    (tmp_path / "bin").mkdir(exist_ok=True)
    target = tmp_path / "backend" / "ci" / script_name
    if not target.exists():
        target.symlink_to(ROOT / "backend" / "ci" / script_name)
    (tmp_path / "backend" / "ci" / "runner_info.sh").write_text("#!/usr/bin/env bash\nWXC_RUNNER=test\n")
    (tmp_path / "backend" / "ci" / "save_data.sh").write_text("#!/usr/bin/env bash\nexit 0\n")

    uv_shim = tmp_path / "bin" / "uv"
    uv_shim.write_text(
        "#!/usr/bin/env bash\n"
        'case "$*" in\n'
        f"  *publish_marine.py*--restore*) exit {marine_restore_rc} ;;\n"
        f"  *publish_marine.py*) exit {marine_publish_rc} ;;\n"
        "  *) exit 0 ;;\n"
        "esac\n"
    )
    uv_shim.chmod(uv_shim.stat().st_mode | stat.S_IXUSR)

    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
    }
    return subprocess.run(
        ["bash", f"backend/ci/{script_name}"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("script_name", ["now.sh", "nightly.sh"])
def test_now_and_nightly_fail_when_marine_restore_fails(tmp_path, script_name):
    """R3.1: now.sh and nightly.sh emit an error and exit 1 when --restore fails."""
    proc = _run_ci_script(tmp_path, script_name, marine_publish_rc=0, marine_restore_rc=1)
    assert proc.returncode == 1
    assert ERROR_LINE in proc.stdout


def test_hourly_fails_when_marine_publish_and_restore_both_fail(tmp_path):
    """R3.1: hourly.sh fails with the error line if restore fails after a failed marine publish."""
    failed = _run_ci_script(tmp_path / "both_fail", "hourly.sh", marine_publish_rc=1, marine_restore_rc=1)
    assert failed.returncode == 1
    assert ERROR_LINE in failed.stdout

    recovered = _run_ci_script(tmp_path / "restored", "hourly.sh", marine_publish_rc=1, marine_restore_rc=0)
    assert recovered.returncode == 0
    assert ERROR_LINE not in recovered.stdout
