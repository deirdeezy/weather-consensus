"""ECCC forecast log backfill from the MSC Datamart's dated folders (owner decision 30 Nov 2026)."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import eccc_backfill as bf  # noqa: E402


def _steps(n, change_hours):
    v, out = 0, []
    for h in range(n):
        v += h in change_hours
        out.append(v)
    return out


def test_every_change_is_found_with_far_fewer_reads():
    rng = random.Random(7)
    for _ in range(200):
        n = 120
        ch = set(rng.sample(range(1, n), rng.randint(0, 20)))
        seq, reads = _steps(n, ch), set()

        def state(i):
            reads.add(i)
            return seq[i]

        anchors = sorted({i for i in range(n) if i % 24 in bf.ANCHOR_HOURS} | {n - 1})
        got = [i for _a, idx in bf.changes(state, anchors) for i in idx]
        assert got == [anchors[0]] + sorted(c for c in ch if c > anchors[0])
        assert len(reads) < n


def test_unreadable_hours_credit_the_later_read():
    seq = [0, 0, None, None, None, 1]
    got = [i for _a, idx in bf.changes(lambda i: seq[i], [0, 5]) for i in idx]
    assert got == [0, 5]


def test_requests_are_paced_and_repeated_refusals_stop_the_run():
    clock = {"t": 0.0}
    slept = []

    def sleep(s):
        slept.append(round(s, 3))
        clock["t"] += s

    def refused(url):
        g.echo_limit()
        raise RuntimeError("no answer after 3 tries: HTTP 429")

    g = bf.Paced(delay=2, sleep=sleep, clock=lambda: clock["t"], get=lambda url: b"ok", echo=lambda *_: None)
    g.echo_limit = lambda: g._log("limit", "HTTP 429")
    assert g("a") == b"ok" and g("b") == b"ok"
    assert slept == [2]                                   # at least 2 s between requests
    g.get = refused
    with pytest.raises(RuntimeError):
        g("c")                                            # one refused request: not yet a stop
    with pytest.raises(bf.Stopped):
        g("d")                                            # two in a row: stop cleanly
    assert g.requests == 4


def test_a_good_answer_resets_the_refusal_count():
    g = bf.Paced(delay=0, sleep=lambda s: None, get=lambda url: b"ok", echo=lambda *_: None)

    def refused(url):
        g._log("limit", "HTTP 429")
        raise RuntimeError("HTTP 429")

    g.get = refused
    with pytest.raises(RuntimeError):
        g("a")
    g.get = lambda url: b"ok"
    g("b")
    g.get = refused
    with pytest.raises(RuntimeError):
        g("c")                                            # not a Stopped: the count started again


def test_dated_folders_come_from_the_root_listing():
    page = '<a href="20261101/">20261101/</a> <a href="20261130/">x</a> <a href="today/">today/</a>'
    assert bf.dated_days(page) == ["20261101", "20261130"]
