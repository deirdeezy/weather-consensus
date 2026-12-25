import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import yr_archive as yr  # noqa: E402

NOW = dt.datetime(2026, 12, 25, 18, tzinfo=dt.timezone.utc)
PLACES = [{"id": "a", "lat": 54.054321, "lon": -128.65}, {"id": "b", "lat": 49.0, "lon": -123.0, "elevation_m": 12.4}]
GOOD = json.dumps({"properties": {"timeseries": [{"time": "2026-12-25T18:00:00Z"}]}}).encode()


def test_saves_once_a_day_with_four_decimals(tmp_path):
    asked = []
    fetch = lambda u, agent: asked.append(u) or GOOD  # noqa: E731
    assert yr.save(PLACES, tmp_path, "App/1", NOW, fetch, 0) == {"saved": 2, "there": 0, "failed": 0}
    assert yr.save(PLACES, tmp_path, "App/1", NOW, fetch, 0) == {"saved": 0, "there": 2, "failed": 0}
    assert len(asked) == 2 and "lat=54.0543&lon=-128.6500&altitude=0" in asked[0] and "altitude=12" in asked[1]
    assert gzip.decompress((tmp_path / "a" / "20261225.json.gz").read_bytes()) == GOOD


def test_a_failure_saves_nothing_and_the_next_place_goes_on(tmp_path):
    fetch = lambda u, agent: b'{"properties": {"timeseries": []}}' if "54.05" in u else GOOD  # noqa: E731
    assert yr.save(PLACES, tmp_path, "App/1", NOW, fetch, 0) == {"saved": 1, "there": 0, "failed": 1}
    assert not (tmp_path / "a").exists()


def test_no_name_no_request(tmp_path):
    with pytest.raises(ValueError):
        yr.save(PLACES, tmp_path, " ", NOW, lambda u, a: GOOD, 0)
