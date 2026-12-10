"""Tests for data-branch gitignore (R3.3) and non-finite JSON guards (R3.4)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import hourly  # noqa: E402
from wxc import refresh  # noqa: E402


def test_data_branch_gitignore_nested_history(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    shutil.copyfile(ROOT / "backend" / "ci" / "data_branch" / "gitignore", tmp_path / ".gitignore")

    def check_ignore(rel_path: str) -> int:
        res = subprocess.run(["git", "check-ignore", "-q", rel_path], cwd=tmp_path)
        return res.returncode

    assert check_ignore("terrace/history/airport/prev_2026-11-25.json") == 0
    assert check_ignore("terrace/history/airport/eccc_daily_2026-11-25.json") == 0
    assert check_ignore("kitimat/history/prev_2026-11-25.json") == 0
    assert check_ignore("kitimat/scores.json") == 1
    assert check_ignore("terrace/history/airport/obs_2026-11-25.json") == 1


def test_hourly_r_rejects_non_finite():
    assert hourly._r(float("inf")) is None
    assert hourly._r(float("-inf")) is None
    assert hourly._r(float("nan")) is None
    assert hourly._r(None) is None
    assert hourly._r(2.345, 2) == 2.35
    assert hourly._r(2.34) == 2.3


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf")])
def test_write_json_rejects_non_finite(tmp_path, bad_value):
    target = tmp_path / "a.json"
    tmp_file = tmp_path / "a.json.tmp"
    with pytest.raises(ValueError):
        refresh._write_json(target, {"t": bad_value})
    assert not target.exists()
    assert not tmp_file.exists()


def test_write_json_round_trip(tmp_path):
    target = tmp_path / "ok.json"
    payload = {"t": 12.3, "items": [1, 2, None], "ok": True}
    refresh._write_json(target, payload)
    assert json.loads(target.read_text()) == payload
    assert not (tmp_path / "ok.json.tmp").exists()
