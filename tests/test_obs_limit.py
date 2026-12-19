"""A stuck station read must not take the whole job down (19 Dec 2026)."""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

CI = Path(__file__).resolve().parents[1] / "backend/ci"


@pytest.mark.parametrize("name", ["hourly.sh", "now.sh"])
def test_stuck_station_read_is_stopped(tmp_path, name):
    text = (CI / name).read_text()
    obs = re.search(r"^obs\(\) \{.*?^\}", text, re.S | re.M).group()
    assert "if ! obs; then" in text
    (tmp_path / "uv").write_text("#!/bin/sh\nexec sleep ${FAKE_SLEEP}\n")
    (tmp_path / "uv").chmod(0o755)
    if not shutil.which("timeout"):  # macOS: a stand-in for the runner's command
        (tmp_path / "timeout").write_text(
            '#!/usr/bin/env python3\nimport subprocess, sys\n'
            'assert sys.argv[1:3] == ["-k", "10"]\n'
            'try: sys.exit(subprocess.run(sys.argv[4:], timeout=float(sys.argv[3])).returncode)\n'
            'except subprocess.TimeoutExpired: sys.exit(124)\n')
        (tmp_path / "timeout").chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", OBS_LIMIT_S="1")
    script = f"set -uo pipefail\n{obs}\nif ! obs; then echo warned; fi; echo published"
    start = time.monotonic()
    r = subprocess.run(["bash", "-c", script], env=dict(env, FAKE_SLEEP="30"), capture_output=True, text=True)
    assert r.stdout.split() == ["warned", "published"] and time.monotonic() - start < 15
    r = subprocess.run(["bash", "-c", script], env=dict(env, FAKE_SLEEP="0"), capture_output=True, text=True)
    assert r.stdout.split() == ["published"]
