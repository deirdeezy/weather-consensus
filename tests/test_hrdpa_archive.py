import importlib.util
import urllib.error
from datetime import date
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "hrdpa_archive", Path(__file__).resolve().parents[1] / "backend" / "scripts" / "hrdpa_archive.py"
)
ha = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ha)


def test_url_matches_datamart_pattern():
    assert ha.file_url(date(2026, 12, 11), "06", "APCP-Accum24h") == (
        "https://dd.weather.gc.ca/20261211/WXO-DD/model_hrdpa/2.5km/06/"
        "20261211T06Z_MSC_HRDPA_APCP-Accum24h_Sfc_RLatLon0.0225_PT0H.grib2"
    )


def test_days_oldest_first():
    days = ha.days_to_check(date(2026, 12, 12), 3)
    assert days == [date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12)]


def test_saves_skips_and_counts(tmp_path):
    asked = []

    def fetch(url):
        asked.append(url)
        if "20261212T18Z" in url:
            return None  # not posted yet
        return b"GRIB"

    counts = ha.archive(date(2026, 12, 12), days=2, root=tmp_path, fetch=fetch, pause=0)
    assert counts == {"saved": 11, "already": 0, "missing": 1, "failed": 0}
    assert len(asked) == 12
    assert not list(tmp_path.rglob("*.part"))
    assert (tmp_path / "20261211" / ha.file_name(date(2026, 12, 11), "00", "APCP-Accum6h")).read_bytes() == b"GRIB"

    asked.clear()
    counts = ha.archive(date(2026, 12, 12), days=2, root=tmp_path, fetch=fetch, pause=0)
    assert counts == {"saved": 0, "already": 11, "missing": 1, "failed": 0}
    assert len(asked) == 1  # only the one still missing


def test_network_failure_is_counted_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(ha.time, "sleep", lambda s: None)

    def fetch(url):
        raise urllib.error.URLError("down")

    counts = ha.archive(date(2026, 12, 12), days=1, root=tmp_path, fetch=fetch, pause=0)
    assert counts["failed"] == 6 and counts["saved"] == 0
    assert not list(tmp_path.rglob("*.grib2"))
