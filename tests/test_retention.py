"""Retention export is offline, explicit, and preserves the inputs needed by consumers."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from wxc import nowcast, retention

DAY = dt.date(2026, 11, 28)


def write_pull(store, day, kind="deterministic", source="model", hour=0):
    rec = {"source": source, "place": "kitimat", "kind": kind, "url": "sample",
           "fetched_at": f"{day}T{hour:02d}:00:00Z", "credit": "sample", "runs": {"model": "sample"}}
    variables = {"temperature_2m": [2, None]}
    if kind == "ensemble":
        variables["temperature_2m_member01"] = [1, -2]
    if kind == "extra_hourly":
        variables = {v: [1, None] for v in ["cloud_cover", "wind_gusts_10m", *sorted(retention.OMIT_SHADOW)]}
        rec["variables"] = list(variables)
    rec["response"] = {"hourly_units": {v: "test" for v in variables},
                       "hourly": {"time": ["2026-11-28T00:00", "2026-11-28T01:00"], **variables}}
    path = store / "kitimat"
    if kind == "extra_hourly":
        path = path / "hourly"
    path = path / str(day) / f"{hour:02d}0000Z_{source}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec))
    return path


@pytest.fixture
def store(tmp_path):
    folder = tmp_path / "raw"
    (folder / "kitimat").mkdir(parents=True)
    (folder / "kitimat/state.json").write_text("{}")
    return folder


def contents(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_raw_cutoff_state_pointer_and_old_ensemble_members(store, tmp_path):
    cutoff = DAY - dt.timedelta(days=29)
    oldest = cutoff - dt.timedelta(days=1)
    archive = write_pull(store, oldest, "ensemble", "ens")
    pinned = write_pull(store, oldest)
    current = write_pull(store, cutoff)
    (store / "kitimat/state.json").write_text(json.dumps({"model": {"file": str(pinned.relative_to(store))}}))
    original = contents(store)
    output = tmp_path / "new"
    sizes = retention.snapshot(store, output, DAY)
    assert contents(store) == original
    for p in (pinned, current):
        assert (output / p.relative_to(store)).read_bytes() == p.read_bytes()
    packed = (output / archive.relative_to(store)).with_suffix(".json.xz")
    assert retention.read_pull(packed)["response"] == json.loads(archive.read_bytes())["response"]
    assert sizes["ensemble"].files == 1
    copy = tmp_path / "again"
    retention.snapshot(output, copy, DAY)
    assert contents(copy) == contents(output)


def test_historical_extra_lookup_in_issue_order_with_missing_and_removed_variables(store, tmp_path):
    today = DAY - dt.timedelta(days=2)
    first = write_pull(store, today, "extra_hourly", hour=0)
    write_pull(store, today, "extra_hourly", hour=6)
    out = tmp_path / "new"
    retention.snapshot(store, out, DAY, raw_days=1)
    when = int(dt.datetime.combine(today, dt.time(3), dt.timezone.utc).timestamp())
    got = nowcast.newest_extra(out, "kitimat", "model", when)
    orig = json.loads(first.read_bytes())
    assert got["fetched_at"] == orig["fetched_at"]
    assert got["credit"] == orig["credit"] and got["runs"] == orig["runs"]
    assert set(got["variables"]) == {"cloud_cover", "wind_gusts_10m"}
    for v in got["variables"] + ["time"]:
        assert got["response"]["hourly"][v] == orig["response"]["hourly"][v]
    assert set(got["response"]["hourly_units"]) == set(got["variables"])


def test_malformed_or_duplicate_pull_leaves_no_output(store, tmp_path):
    path = write_pull(store, DAY)
    record = json.loads(path.read_bytes())
    record["response"]["hourly"]["time"].pop()
    path.write_text(json.dumps(record))
    out = tmp_path / "new"
    with pytest.raises(ValueError, match="time axis"):
        retention.snapshot(store, out, DAY + dt.timedelta(days=1), raw_days=1)
    assert not out.exists()
    path.with_suffix(".json.xz").touch()
    with pytest.raises(ValueError, match="duplicate"):
        retention.snapshot(store, out, DAY)
    assert not out.exists()


def test_input_safety_and_unresolved_state(store, tmp_path):
    out = tmp_path / "new"
    for dest in (store, store / "new", tmp_path):
        with pytest.raises(ValueError):
            retention.snapshot(store, dest, DAY)
    with pytest.raises(ValueError):
        retention.snapshot(store, out, DAY, raw_days=0)
    (store / "bad").symlink_to(tmp_path)
    with pytest.raises(ValueError, match="symlink"):
        retention.snapshot(store, out, DAY)
    (store / "bad").unlink()
    (store / "kitimat/state.json").write_text('{"model":{"file":"../escape"}}')
    with pytest.raises(ValueError, match="pointer"):
        retention.snapshot(store, out, DAY)
    assert not out.exists()
