"""The marine file survives every Pages upload (to-do #67 workflow hookup)."""
from pathlib import Path

CI = Path(__file__).resolve().parents[1] / "backend" / "ci"
PUBLISH = "py backend/scripts/publish_marine.py --state-dir data/store/marine"


def lines(name):
    return (CI / name).read_text().splitlines()


def position(body, text):
    hits = [i for i, line in enumerate(body) if text in line]
    assert hits, text
    return hits[0]


def test_hourly_publishes_marine_after_land_and_before_save():
    body = lines("hourly.sh")
    run = position(body, f"if ! {PUBLISH}; then")
    assert position(body, "py backend/scripts/publish.py") < run < position(body, "save_data.sh")
    assert position(body, PUBLISH + " --restore") < position(body, "save_data.sh")


def test_full_site_jobs_restore_marine_before_save():
    # nightly.sh is also the retry job's body (.github/workflows/nightly.yml).
    for name in ("now.sh", "nightly.sh"):
        body = lines(name)
        restore = position(body, PUBLISH + " --restore")
        assert position(body, "py backend/scripts/publish.py") < restore < position(body, "save_data.sh"), name
        assert not any(PUBLISH + "; then" in line for line in body), name  # no fetch outside hourly


def test_restore_without_snapshot_fails_cleanly(tmp_path):
    import subprocess, sys
    script = CI.parents[1] / "backend" / "scripts" / "publish_marine.py"
    run = subprocess.run([sys.executable, str(script), "--state-dir", str(tmp_path / "s"),
                          "--output", str(tmp_path / "o"), "--restore"], capture_output=True, text=True)
    assert run.returncode == 1
    assert "No saved marine snapshot" in run.stderr
    assert "Traceback" not in run.stderr
