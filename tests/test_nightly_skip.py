"""Tests for early exit of the backup nightly run when every place is scored (to-do #64)."""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import score as score_script  # noqa: E402
from wxc import score as sc  # noqa: E402
from wxc.refresh import _write_json  # noqa: E402

ISSUE = dt.date(2026, 12, 6)
WORKFLOW = ROOT / ".github" / "workflows" / "nightly.yml"


def write_scores(store: Path, place_id: str, issue: dt.date = ISSUE, *,
                 freshest_day: bool = True, hour_ending_rain: bool = False,
                 downloads_stale: list | None = None) -> None:
    """Write a minimal scores.json that already_scored() accepts."""
    done = (issue - dt.timedelta(days=1)).isoformat()
    doc = {
        "format": sc.SCORES_FORMAT,
        "issue_date": issue.isoformat(),
        "obs_through": done,
        "downloads_stale": downloads_stale or [],
        "method": {
            "freshest_day": freshest_day,
            "hour_ending_rain": hour_ending_rain,
        },
    }
    _write_json(store / place_id / "scores.json", doc)


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    store = tmp_path / "store"
    store.mkdir()
    monkeypatch.setattr(score_script, "STORE", store)
    monkeypatch.setattr(score_script, "score", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("should not score")))
    return store


def test_check_needed_all_places_scored_exits_10(isolated_store, monkeypatch, capsys):
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    write_scores(isolated_store, "kitimat", ISSUE, freshest_day=True)

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 10
    assert capsys.readouterr().out.strip().splitlines() == ["kitimat: already scored"]


def test_check_needed_catalogue_all_scored_places_done_exits_10(isolated_store, monkeypatch, capsys):
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    for place in score_script.catalogue_places.selected():
        if not score_script.catalogue_places.plain(place):
            write_scores(isolated_store, place["id"], ISSUE, freshest_day=True)

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 10
    out = capsys.readouterr().out.strip().splitlines()
    assert "kitimat: already scored" in out
    assert "terrace: already scored" in out
    assert not any(line.endswith(": needed") for line in out)


def test_check_needed_one_place_unscored_exits_0(isolated_store, monkeypatch, capsys):
    monkeypatch.setenv("PLACE_CATALOGUE", "1")
    write_scores(isolated_store, "kitimat", ISSUE, freshest_day=True)
    # terrace has no scores.json

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert "kitimat: already scored" in out
    assert "terrace: needed" in out


def test_check_needed_respects_freshest_day_flag(isolated_store, monkeypatch, capsys):
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    write_scores(isolated_store, "kitimat", ISSUE, freshest_day=False)

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 0
    assert capsys.readouterr().out.strip().splitlines() == ["kitimat: needed"]


def test_check_needed_stale_downloads_still_needed(isolated_store, monkeypatch, capsys):
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    write_scores(isolated_store, "kitimat", ISSUE, freshest_day=True,
                 downloads_stale=[{"download": "previous_runs", "source": "gfs_seamless", "why": "limit"}])

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 0
    assert capsys.readouterr().out.strip().splitlines() == ["kitimat: needed"]


def test_check_needed_corrupt_scores_fails_open_exits_0(isolated_store, monkeypatch, capsys):
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)
    bad = isolated_store / "kitimat" / "scores.json"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text("{not valid json")

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 0
    assert capsys.readouterr().out.strip() != ""


def test_check_needed_exception_fails_open_exits_0(isolated_store, monkeypatch, capsys):
    monkeypatch.delenv("PLACE_CATALOGUE", raising=False)

    def boom(*args, **kwargs):
        raise RuntimeError("store unreadable")

    monkeypatch.setattr(score_script, "already_scored", boom)

    rc = score_script.main(["--check-needed", "--freshest-day", "--issue", ISSUE.isoformat()])

    assert rc == 0
    assert "store unreadable" in capsys.readouterr().out


# Workflow checks (.github/workflows/nightly.yml)


def _parse_jobs(text: str) -> dict[str, list[str]]:
    """Split top-level `jobs:` entries by 2-space indentation."""
    lines = text.splitlines()
    jobs_start = next(i for i, line in enumerate(lines) if line == "jobs:")
    jobs: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines[jobs_start + 1:]:
        if line and not line.startswith(" ") and not line.startswith("#"):
            break
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            current = m.group(1)
            jobs[current] = []
        elif current is not None:
            jobs[current].append(line)
    return jobs


def _parse_steps(job_lines: list[str]) -> list[dict[str, str]]:
    """Parse steps inside a job block (6-space `- name:` items)."""
    steps_idx = next(i for i, line in enumerate(job_lines) if line.strip() == "steps:")
    steps: list[dict[str, str]] = []
    cur_lines: list[str] = []
    for line in job_lines[steps_idx + 1:]:
        if re.match(r"^      - ", line):
            if cur_lines:
                steps.append(_step_fields(cur_lines))
            cur_lines = [line]
        elif cur_lines:
            cur_lines.append(line)
    if cur_lines:
        steps.append(_step_fields(cur_lines))
    return steps


def _step_fields(lines: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {"_raw": "\n".join(lines)}
    for line in lines:
        m = re.match(r"^      (?:- |  )([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m and m.group(1) not in fields:
            fields[m.group(1)] = m.group(2).strip()
    return fields


def _job_field(job_lines: list[str], key: str) -> str:
    for line in job_lines:
        m = re.match(rf"^    {re.escape(key)}:\s*(.*)$", line)
        if m:
            return m.group(1).strip()
    return ""


def _job_outputs(job_lines: list[str]) -> dict[str, str]:
    outputs: dict[str, str] = {}
    in_outputs = False
    for line in job_lines:
        if re.match(r"^    outputs:\s*$", line):
            in_outputs = True
            continue
        if in_outputs:
            m = re.match(r"^      ([A-Za-z0-9_-]+):\s*(.*)$", line)
            if m:
                outputs[m.group(1)] = m.group(2).strip()
            elif line.strip() and not line.strip().startswith("#"):
                break
    return outputs


def test_nightly_workflow_skips_cleanly_when_already_scored():
    jobs = _parse_jobs(WORKFLOW.read_text())
    assert {"score", "retry", "deploy", "keepalive"}.issubset(jobs)

    # score job outputs and steps
    score_outputs = _job_outputs(jobs["score"])
    assert "skipped" in score_outputs
    assert "steps.needed.outputs.skip" in score_outputs["skipped"]

    steps = _parse_steps(jobs["score"])
    by_name = {s.get("name"): (idx, s) for idx, s in enumerate(steps)}
    needed_matches = [(idx, s) for idx, s in enumerate(steps) if s.get("id") == "needed"]
    assert len(needed_matches) == 1
    needed_idx, needed = needed_matches[0]

    install_idx, _ = by_name["Install"]
    score_idx, score_step = by_name["Score, publish, save data"]
    cache_idx, cache_step = by_name["Save the download cache"]
    upload_idx, upload_step = by_name["Upload the site"]

    assert install_idx < needed_idx < score_idx < cache_idx < upload_idx

    # needed step configuration
    assert "github.event_name == 'schedule' || !inputs.force" in needed.get("if", "")
    assert "uv run --no-sync python backend/scripts/score.py --check-needed --freshest-day" in needed["_raw"]
    assert "PLACE_CATALOGUE" in needed["_raw"]
    assert "FAST_NIGHTLY" in needed["_raw"]
    assert "skip=true" in needed["_raw"]
    assert "skip=false" in needed["_raw"]
    assert "Nightly skipped: every place already scored" in needed["_raw"]

    # later steps in score job carry the skip condition
    assert "steps.needed.outputs.skip != 'true'" in score_step.get("if", "")
    assert "always()" in cache_step.get("if", "")
    assert "steps.needed.outputs.skip != 'true'" in cache_step.get("if", "")
    assert "steps.needed.outputs.skip != 'true'" in upload_step.get("if", "")

    # retry job preserves original condition and adds skipped check
    retry_if = _job_field(jobs["retry"], "if")
    assert "needs.score.outputs.om_refused == 'true'" in retry_if
    assert "needs.score.outputs.skipped != 'true'" in retry_if

    # deploy job preserves original conditions and adds skipped check
    deploy_if = _job_field(jobs["deploy"], "if")
    assert "!cancelled()" in deploy_if
    assert "needs.score.result == 'success'" in deploy_if
    assert "needs.score.outputs.skipped != 'true'" in deploy_if

    # keepalive job left untouched
    assert _job_field(jobs["keepalive"], "if") == ""
