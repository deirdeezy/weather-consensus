"""Focused proof tests for high and medium findings from review batch P1.

Each test asserts the safe behaviour: it FAILS when the reported bug is real
and PASSES if the bug is not present. No product code is modified.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import missing  # noqa: E402
import publish_marine as pub_marine  # noqa: E402
from wxc import citypage as cp  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import refresh as rf  # noqa: E402
from wxc.marine import channel as marine_ch  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "eccc_citypage"
KITIMAT = {
    "id": "kitimat",
    "name": "Kitimat",
    "lat": 54.0536,
    "lon": -128.6336,
    "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"},
}
WARNING = (
    b'<warnings>'
    b'<event type="warning" priority="high" alertColourLevel="orange" '
    b'description="SAMPLE - ORANGE WARNING - SNOWFALL" expiryTime="20261130060000" '
    b'url="https://weather.gc.ca/warnings/report_e.html?bcrm30">'
    b'<dateTime name="eventIssue" zone="UTC" UTCOffset="0">'
    b'<timeStamp>20261129151500</timeStamp></dateTime>'
    b'</event></warnings>'
)


def _utc(*parts: int) -> int:
    return int(dt.datetime(*parts, tzinfo=dt.timezone.utc).timestamp())


def _quiet(*_args):
    return None


def _plain_citypage() -> bytes:
    return (FIX / "kitimat-no-fog-2026-11-29T15Z_en.xml").read_bytes()


def _warning_citypage() -> bytes:
    body = _plain_citypage()
    assert b"<warnings/>" in body
    return body.replace(b"<warnings/>", WARNING)


def _listing(*names: str) -> bytes:
    return "".join(f'<a href="{n}">x</a>' for n in names).encode()


def _marine_feature(last_updated: str, warnings: list[dict] | None = None) -> dict:
    return {
        "id": marine_ch.AREA["site"],
        "properties": {
            "lastUpdated": last_updated,
            "area": {"value": {"en": "Douglas Channel"}},
            "regularForecast": {
                "issuedDatetimeUTC": "2027-01-15T07:00:00Z",
                "locations": [{"weatherCondition": {"wind": {"en": "SAMPLE wind"}}}],
            },
            "warnings": {"locations": [{"events": warnings}]} if warnings else {"locations": []},
        },
    }


def _marine_grid(ts: int) -> dict:
    return {
        "latitude": 53.83,
        "longitude": -128.83,
        "hourly_units": {**dict(zip(marine_ch.FIELDS, marine_ch.UNITS)), "time": "unixtime"},
        "hourly": {
            **{k: [v] * 24 for k, v in zip(marine_ch.FIELDS, (10, 359, 20, 0, None))},
            "time": [ts + 3600 * h for h in range(24)],
        },
    }


def _buoy_text(ts: int) -> str:
    t = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    return (
        "#YY MM DD hh mm WTMP WVHT WSPD GST WDIR\n"
        "#yr mo dy hr mn degC m m/s m/s degT\n"
        f"{t:%Y %m %d %H %M} MM 0.4 5.0 MM 180\n"
    )


def test_R1_1_upstream_citypage_stall_not_fresh_all_clear(tmp_path):
    """A nearly 4-hour-old citypage file must not publish as a fresh all-clear."""
    name_12 = "20261129T120036.704Z_MSC_CitypageWeather_s0000756_en.xml"
    folder_12 = f"{cp.BASE}/BC/12/"
    answers = {
        folder_12: _listing(name_12),
        folder_12 + name_12: _plain_citypage(),
    }
    first = cp.fetch(KITIMAT, tmp_path, now=_utc(2026, 11, 29, 12, 5, 0),
                     get=answers.get, echo=_quiet)
    assert first is not None and first["file"] == name_12

    # Nearly 4 hours later, no newer hour folder has a file; only 12Z exists.
    later = _utc(2026, 11, 29, 15, 55, 0)
    cp.fetch(KITIMAT, tmp_path, now=later, get=answers.get, echo=_quiet)
    block = cp.load_alerts(tmp_path, KITIMAT, later)
    assert block is not None
    assert block["stale"] is True


def test_R1_2_future_timestamp_warning_not_dropped(tmp_path):
    """A newly posted warning file slightly ahead of `now` must not be silently dropped."""
    folder_15 = f"{cp.BASE}/BC/15/"
    older = "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml"
    newer = "20261129T151912.100Z_MSC_CitypageWeather_s0000756_en.xml"

    # Initial alert-free fetch at 15:10 UTC.
    initial = {folder_15: _listing(older), folder_15 + older: _plain_citypage()}
    cp.fetch(KITIMAT, tmp_path, now=_utc(2026, 11, 29, 15, 10, 0),
             get=initial.get, echo=_quiet)

    # At 15:19:00 UTC, a warning file stamped 12 s ahead of `now` is listed.
    updated = {
        folder_15: _listing(older, newer),
        folder_15 + older: _plain_citypage(),
        folder_15 + newer: _warning_citypage(),
    }
    now = _utc(2026, 11, 29, 15, 19, 0)
    cp.fetch(KITIMAT, tmp_path, now=now, get=updated.get, echo=_quiet)
    block = cp.load_alerts(tmp_path, KITIMAT, now)
    assert block is not None
    assert [e["description"] for e in block["events"]] == ["SAMPLE - ORANGE WARNING - SNOWFALL"]


def test_R1_4_future_checked_at_is_stale(tmp_path):
    """alerts_block must treat a future checked_at timestamp as stale."""
    folder_15 = f"{cp.BASE}/BC/15/"
    name = "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml"
    answers = {folder_15: _listing(name), folder_15 + name: _plain_citypage()}
    cp.fetch(KITIMAT, tmp_path, now=_utc(2026, 11, 29, 15, 20, 0),
             get=answers.get, echo=_quiet)

    # Evaluate alerts when `now` is 80 minutes behind `checked_at`.
    block = cp.load_alerts(tmp_path, KITIMAT, _utc(2026, 11, 29, 14, 0, 0))
    assert block is not None
    assert block["stale"] is True


def test_R1_7_newer_warning_file_with_older_forecast_issue(tmp_path):
    """A strictly newer citypage file carrying a warning must not leave a fresh all-clear
    even if forecastGroup/forecastIssue moved backwards."""
    folder_15 = f"{cp.BASE}/BC/15/"
    older = "20261129T150036.704Z_MSC_CitypageWeather_s0000756_en.xml"
    newer = "20261129T151912.100Z_MSC_CitypageWeather_s0000756_en.xml"

    # Saved alert-free file has forecastIssue at 12:00 UTC.
    first_xml = _plain_citypage()
    assert b"<timeStamp>20261129120000</timeStamp>" in first_xml
    cp.fetch(KITIMAT, tmp_path, now=_utc(2026, 11, 29, 15, 10, 0),
             get={folder_15: _listing(older), folder_15 + older: first_xml}.get, echo=_quiet)

    # Newer file carries a warning, but forecastIssue moved backwards to 11:00 UTC.
    newer_xml = _warning_citypage().replace(
        b"<timeStamp>20261129120000</timeStamp>",
        b"<timeStamp>20261129110000</timeStamp>",
        1,
    )
    now = _utc(2026, 11, 29, 15, 20, 0)
    cp.fetch(
        KITIMAT,
        tmp_path,
        now=now,
        get={folder_15: _listing(older, newer), folder_15 + newer: newer_xml}.get,
        echo=_quiet,
    )
    block = cp.load_alerts(tmp_path, KITIMAT, now)
    assert block is not None
    has_warning = any(e["description"] == "SAMPLE - ORANGE WARNING - SNOWFALL" for e in block["events"])
    assert has_warning or block["stale"] is True


def test_R2_2_marine_stale_now_rejects_new_warning(tmp_path):
    """A newly issued ECCC marine warning stamped slightly after initial `now` must not be rejected."""
    now1 = _utc(2027, 1, 15, 8, 10, 0)
    now2 = _utc(2027, 1, 15, 9, 10, 0)
    state, output = tmp_path / "state", tmp_path / "public" / "marine"

    def get(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": now1, "last_run_availability_time": now1}
        return _marine_grid(now1)

    def read_clear(url):
        if "ndbc" in url:
            return _buoy_text(now1 - 600)
        return json.dumps(_marine_feature("2027-01-15T08:00:00Z"))

    first = pub_marine.publish(state, output, now=now1, get=get, read_url=read_clear, sleep=lambda _: None)
    assert first["official"]["events"] == []

    # Second run: warning is published 5 s after initial `now2` (e.g. during sleep/retry or slight skew).
    def read_warning(url):
        if "ndbc" in url:
            return _buoy_text(now2 - 600)
        return json.dumps(_marine_feature(
            "2027-01-15T09:10:05Z",
            warnings=[{"name": {"en": "SAMPLE Gale warning"}, "status": {"en": "IN EFFECT"}}],
        ))

    second = pub_marine.publish(state, output, now=now2, get=get, read_url=read_warning, sleep=lambda _: None)
    assert [e["name"] for e in second["official"]["events"]] == ["SAMPLE Gale warning"]


def test_R2_3_marine_model_fetched_within_propagation_wait(tmp_path):
    """A marine model run within the 10-minute Open-Meteo propagation window must not stamp old data as fresh."""
    old_run = _utc(2027, 1, 15, 2, 0, 0)
    new_run = _utc(2027, 1, 15, 8, 0, 0)
    now1 = _utc(2027, 1, 15, 7, 30, 0)
    now2 = _utc(2027, 1, 15, 8, 1, 0)  # only 60 s after new_run availability
    state, output = tmp_path / "state", tmp_path / "public" / "marine"
    same_grid = _marine_grid(new_run)

    def read(url):
        if "ndbc" in url:
            return _buoy_text(now1 - 600)
        return json.dumps(_marine_feature("2027-01-15T07:00:00Z"))

    def get_old(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": old_run, "last_run_availability_time": old_run}
        return same_grid

    pub_marine.publish(state, output, now=now1, get=get_old, read_url=read, sleep=lambda _: None)

    def get_too_early(url, tries=1):
        if "static/meta" in url:
            return {"last_run_initialisation_time": new_run, "last_run_availability_time": new_run}
        return same_grid  # Open-Meteo still serving previous run's identical values

    pub_marine.publish(state, output, now=now2, get=get_too_early, read_url=read, sleep=lambda _: None)
    saved_model = json.loads((state / marine_ch.AREA["id"] / "gem_hrdps_continental.json").read_text())
    assert saved_model["run"] == old_run


def test_R3_1_now_script_fails_when_marine_restore_fails(tmp_path):
    """backend/ci/now.sh must fail instead of exiting 0 when marine --restore fails."""
    (tmp_path / "backend" / "ci").mkdir(parents=True)
    (tmp_path / "backend" / "scripts").mkdir(parents=True)
    (tmp_path / "bin").mkdir()

    # Use the real now.sh and real publish_marine.py; stub only runner_info, save_data, and non-marine scripts.
    (tmp_path / "backend" / "ci" / "now.sh").symlink_to(ROOT / "backend" / "ci" / "now.sh")
    (tmp_path / "backend" / "ci" / "runner_info.sh").write_text("#!/usr/bin/env bash\nWXC_RUNNER=test\n")
    (tmp_path / "backend" / "ci" / "save_data.sh").write_text("#!/usr/bin/env bash\nexit 0\n")
    (tmp_path / "backend" / "scripts" / "publish_marine.py").symlink_to(
        ROOT / "backend" / "scripts" / "publish_marine.py"
    )

    # Corrupt marine snapshot so publish_marine.py --restore fails.
    snap = tmp_path / "data" / "store" / "marine" / "douglas-channel" / "published.json"
    snap.parent.mkdir(parents=True)
    snap.write_text("{corrupt")

    uv_shim = tmp_path / "bin" / "uv"
    uv_shim.write_text(
        "#!/usr/bin/env bash\n"
        "if [ \"$4\" = \"backend/scripts/publish_marine.py\" ]; then\n"
        f"  exec {sys.executable} \"$4\" \"${{@:5}}\"\n"
        "fi\n"
        "exit 0\n"
    )
    uv_shim.chmod(uv_shim.stat().st_mode | stat.S_IXUSR)

    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
    }
    proc = subprocess.run(
        ["bash", "backend/ci/now.sh"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert "JSONDecodeError" in proc.stderr
    assert proc.returncode != 0


def test_R3_2_missing_detects_terrace_rate_limit_under_catalogue(tmp_path, monkeypatch):
    """missing.py must detect Open-Meteo rate-limit losses for Terrace when PLACE_CATALOGUE=1."""
    issue = "2026-11-25"
    terrace_dir = tmp_path / "terrace"
    terrace_dir.mkdir(parents=True)
    (terrace_dir / "scores.json").write_text(json.dumps({
        "issue_date": issue,
        "downloads_stale": [
            {"download": "previous_runs", "source": "ecmwf", "why": "limit", "used": "saved copy"}
        ],
    }))
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    rc = missing.main(["--store", str(tmp_path), "--issue", issue, "--status"])
    assert rc == 3


def test_R3_3_data_branch_gitignore_ignores_terrace_airport_history(tmp_path):
    """backend/ci/data_branch/gitignore must ignore Terrace's nested airport history re-downloads."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    shutil.copy(ROOT / "backend" / "ci" / "data_branch" / "gitignore", tmp_path / ".gitignore")

    paths = [
        "terrace/history/airport/prev_2026-11-25.json",
        "terrace/history/airport/eccc_daily_2026-11-25.json",
    ]
    for rel in paths:
        proc = subprocess.run(["git", "check-ignore", "-q", rel], cwd=tmp_path)
        assert proc.returncode == 0, f"not ignored by data_branch/gitignore: {rel}"


def test_R3_4_write_json_rejects_non_finite_floats(tmp_path):
    """Place JSON writer and hourly rounder must reject NaN and Infinity floats."""
    assert hr._r(float("inf")) is None
    with pytest.raises(ValueError):
        rf._write_json(tmp_path / "place.json", {"temp": float("nan"), "wind": float("inf")})
