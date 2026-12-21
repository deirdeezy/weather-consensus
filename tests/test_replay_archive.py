import gzip
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "replay_archive", Path(__file__).resolve().parents[1] / "backend/scripts/replay_archive.py")
replay = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(replay)


DAY = "2026-09-18"
MODEL = "ecmwf_ifs"


@pytest.fixture
def job(tmp_path, monkeypatch):
    out = tmp_path / "archive"
    stations = tmp_path / "bc.json"
    places = tmp_path / "places.json"

    def populate(n):
        rows = [dict(id=f"p{i:02}", lat=40 + i / 2, lon=-120) for i in range(n)]
        stations.write_text(json.dumps({"stations": rows[::-1]}))
        places.write_text(json.dumps({"places": rows[:1]}))

    populate(1)
    calls, waits = [], []
    monkeypatch.setattr(replay.time, "sleep", waits.append)
    monkeypatch.setattr(replay.shutil, "disk_usage", lambda p: SimpleNamespace(free=10**12))

    def fetch(url):
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        calls.append(q)
        assert q["forecast_days"] == "16"
        variables = q["hourly"].split(",")
        assert len(variables) == 6
        rows = []
        for i, lat in enumerate(q["latitude"].split(",")):
            hourly = {v: [float(lat), None, None] for v in variables}
            hourly["time"] = [q["run"][:-5] + f"{h:02}:00" for h in range(3)]
            rows.append(dict(latitude=float(lat), longitude=-120, elevation=11,
                             hourly_units={v: "unit" for v in variables}, hourly=hourly))
        return rows if len(rows) > 1 else rows[0]

    def run(*extra, get=fetch, day=DAY, until=None):
        args = ["--out", str(out), "--stations", str(stations), "--places", str(places),
                "--since", day, "--until", until or day, "--models", MODEL, *extra]
        return replay.main(args, fetch=get)

    return SimpleNamespace(**locals(), target=out / MODEL / f"{DAY}.json.gz")


def test_join_list_and_single_trim_and_resume(job):
    job.populate(36)

    def modify(url):
        data = job.fetch(url)
        if isinstance(data, dict):
            data["hourly"]["temperature_2m"][0] = None
            data["hourly"]["precipitation"][1] = 0
        return data

    assert job.run(get=modify) == 0
    raw = job.target.read_bytes()
    assert raw[4:8] == bytes(4)
    doc = json.loads(gzip.decompress(raw))
    assert doc["time"] == [DAY + "T00:00", DAY + "T01:00"]
    assert doc["units"]["snowfall"] == "unit"
    assert doc["missing"] == ["p35"]
    assert list(doc["points"]) == [f"p{i:02}" for i in range(36)]
    assert doc["points"]["p35"]["grid_lat"] == 57.5
    assert doc["points"]["p00"]["temperature_2m"] == [40, None]
    assert job.run() == 0
    assert len(job.calls) == 2


def test_oldest_first_and_fill_gap(job):
    assert job.run(day="2026-09-19") == 0
    assert job.run("--models", MODEL, "gem_seamless", until="2026-09-20") == 0
    assert [q["run"][8:10] for q in job.calls] == ["19", "18", "18", "19", "20", "20"]


def test_retries_and_unreachable(job):
    attempts = []

    def flaky(url):
        attempts.append(url)
        if len(attempts) != 3:
            raise ConnectionRefusedError
        return job.fetch(url)

    assert job.run(get=flaky) == 0
    assert job.waits == [10, 60]
    assert job.run(get=flaky, day="2026-09-19", until="2026-09-21") == 2
    assert len(attempts) == 6
    assert not (job.out / "unavailable.json").exists()


@pytest.mark.parametrize("age, expected", [(6, 1), (5, 2)])
def test_unavailable(job, age, expected):
    day = (datetime.now(timezone.utc).date() - timedelta(days=age)).isoformat()
    attempts = []

    def expired(url):
        attempts.append(url)
        raise replay.Unavailable

    for _ in range(2):
        assert job.run(get=expired, day=day) == 0
    assert len(attempts) == expected
    assert day in (job.out / "unavailable.json").read_text()
    assert not job.waits


@pytest.mark.parametrize("base", ["https://example.org", "http://localhost@example.org",
                                  "http://127.0.0.1.example.org"])
def test_refuse_host(job, base):
    with pytest.raises(SystemExit):
        job.run("--base-url", base)
    assert not job.calls


def test_deadline_between_batches(job, monkeypatch):
    job.populate(36)
    clock = [0]
    monkeypatch.setattr(replay.time, "monotonic", lambda: clock[0])

    def slow(url):
        clock[0] += 61
        return job.fetch(url)

    assert job.run("--max-minutes", "1", get=slow) == 0
    assert len(job.calls) == 1
    assert not job.target.exists()


def test_dry_run_and_disk(job, monkeypatch):
    monkeypatch.setattr(replay.shutil, "disk_usage", lambda p: SimpleNamespace(free=10**11 - 1))
    assert job.run("--dry-run") == 0
    assert not job.out.exists()
    assert job.run() == 3
    assert not job.calls


def test_points_change(job):
    assert job.run() == 0
    job.populate(2)
    assert job.run() == 1
    other = job.out.parent / "other"
    assert job.run("--new-points-dir", str(other)) == 0
    assert len(json.loads((other / "points.json").read_text())) == 2
    assert len(json.loads((job.out / "points.json").read_text())) == 1


@pytest.mark.parametrize("fault", ["count", "order", "axis", "length", "start"])
def test_invalid_batch_never_saved(job, fault):
    job.populate(37)

    def broken(url):
        rows = job.fetch(url)
        if len(rows) == 2:
            hourly = rows[0]["hourly"]
            if fault == "count":
                rows.pop()
            elif fault == "order":
                rows.reverse()
            elif fault == "axis":
                hourly["time"][1] = "wrong"
            elif fault == "length":
                hourly["snowfall"].pop()
            else:
                hourly["time"][0] = "wrong"
        return rows

    assert job.run(get=broken) == 1
    assert not job.target.exists()


@pytest.mark.parametrize("status, body, error", [
    (400, b'{"reason":"The requested model run is not available"}', replay.Unavailable),
    (400, b"bad parameter", ValueError),
    (503, b"The requested model run is not available", ValueError),
    (302, b"", ValueError),
])
def test_local_http_classification(monkeypatch, status, body, error):
    class Connection:
        def __init__(self, host, port, timeout):
            assert (host, port, timeout) == ("127.0.0.1", 8080, 180)

        def request(self, method, path):
            assert (method, path) == ("GET", "/v1/forecast?test")

        def getresponse(self):
            return SimpleNamespace(status=status, read=lambda: body)

        def close(self):
            pass

    monkeypatch.setattr(replay.http.client, "HTTPConnection", Connection)
    with pytest.raises(error):
        replay.http_fetch("http://localhost:8080/v1/forecast?test")


def test_nearby_order_and_shared_grid():
    points = [dict(lat=51, lon=-120), dict(lat=51.01, lon=-120)]
    rows = [dict(latitude=51.01, longitude=-120), dict(latitude=51, longitude=-120)]
    with pytest.raises(ValueError, match="order"):
        replay.check_order(points, rows)
    rows[1]["latitude"] = 51.01
    replay.check_order(points, rows)
    rows[1]["location_id"] = 0
    with pytest.raises(ValueError, match="order"):
        replay.check_order(points, rows)


def test_workers_save_each_file_once_and_oldest_first(job):
    import threading

    lock = threading.Lock()
    seen = []
    active = [0]
    peak = [0]
    barrier = threading.Barrier(2, timeout=5)

    def concurrent_fetch(url):
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
            seen.append((q["run"][:10], q["models"]))
        try:
            if len(seen) <= 2:
                try:
                    barrier.wait()
                except threading.BrokenBarrierError:
                    pass
            return job.fetch(url)
        finally:
            with lock:
                active[0] -= 1

    assert job.run("--models", MODEL, "gem_seamless", "--workers", "4", "--oldest-first",
                   day="2026-09-18", until="2026-09-20", get=concurrent_fetch) == 0

    expected = [(f"2026-09-{d}", m) for d in (18, 19, 20) for m in (MODEL, "gem_seamless")]
    assert len(seen) == len(expected)
    assert set(seen) == set(expected)
    assert peak[0] >= 2
    for day_str, model in expected:
        target = job.out / model / f"{day_str}.json.gz"
        assert target.is_file() and target.stat().st_size > 0
        doc = json.loads(gzip.decompress(target.read_bytes()))
        assert doc["run"] == f"{day_str}T00:00"
        assert doc["model"] == model
    # First dispatched day must be oldest (2026-09-18)
    assert seen[0][0] == "2026-09-18"


def test_oldest_first_flag_and_reverse(job):
    assert job.run("--oldest-first", day="2026-09-18", until="2026-09-20") == 0
    assert [q["run"][8:10] for q in job.calls] == ["18", "19", "20"]

    job.calls.clear()
    other = job.out.parent / "newest"
    args = ["--out", str(other), "--stations", str(job.stations), "--places", str(job.places),
            "--since", "2026-09-18", "--until", "2026-09-20", "--models", MODEL, "--no-oldest-first"]
    assert replay.main(args, fetch=job.fetch) == 0
    assert [q["run"][8:10] for q in job.calls] == ["20", "19", "18"]


def test_workers_unavailable_thread_safe(job):
    day = (datetime.now(timezone.utc).date() - timedelta(days=10)).isoformat()
    until = (datetime.now(timezone.utc).date() - timedelta(days=8)).isoformat()

    def expired(url):
        raise replay.Unavailable

    assert job.run("--models", MODEL, "gem_seamless", "--workers", "4",
                   day=day, until=until, get=expired) == 0
    ledger = json.loads((job.out / "unavailable.json").read_text())
    assert len(ledger) == 6


@pytest.mark.parametrize("workers", ["0", "-1", "5"])
def test_workers_bounds(job, workers):
    with pytest.raises(SystemExit):
        job.run("--workers", workers)


def test_batch_option_and_default(job):
    assert replay.BATCH == 35
    job.populate(25)
    assert job.run("--batch", "10", "--dry-run") == 0
    assert not job.calls
    assert job.run("--batch", "10") == 0
    assert [len(q["latitude"].split(",")) for q in job.calls] == [10, 10, 5]
    with pytest.raises(SystemExit):
        job.run("--batch", "0")
