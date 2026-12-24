"""Offline warning lifecycle and writer tests. Times and reports are synthetic."""
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from wxc.push import cloudkit as ck
from wxc.push.transitions import advance
from scripts import push, push_test

NOW = 1796904000
PLACE = dict(id="kitimat", name="Kitimat", eccc_city_forecast={"site": "s1", "name": "Kitimat"})


def stamp(t):
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def warning(hazard="WIND", colour="yellow", anchor="A", **changes):
    return {"type": "warning", "colour": colour, "description": f"{colour.upper()} WARNING - {hazard}",
            "issued_at": stamp(NOW - 60), "expires_at": stamp(NOW + 7200),
            "url": f"https://weather.gc.ca/warnings/report_e.html?bc#{anchor}", **changes}


def block(t=0, events=(), ended=(), **changes):
    return {"stale": False, "check_verified": True, "checked_at": stamp(NOW+t),
            "file_sent_at": stamp(NOW+t), "product": "public city page alerts",
            "site": "s1", "site_name": "Kitimat", "events": list(events), "ended": list(ended), **changes}


def step(state, t, events=(), ended=(), **changes):
    return advance(state, PLACE, block(t, events, ended, **changes), NOW+t)


def test_baseline_and_two_warnings_independent_across_revisions():
    a, b = warning(), warning("SNOW", anchor="B")
    state, notices = step({}, 0, [a])
    assert not notices
    state, notices = step(state, 1, [b, a])
    assert [n["headline"] for n in notices] == [b["description"]]
    for t, colour, expected in [(2, "orange", ["upgrade"]), (3, "yellow", []),
                                (4, "orange", []), (5, "purple", []), (6, "red", ["upgrade"])]:
        state, notices = step(state, t, [b, warning("WIND", colour)])
        assert [n["kind"] for n in notices] == expected
    state, notices = step(state, 7, [b, warning("EDITED WIND", "red", issued_at=stamp(NOW+7))])
    assert not notices
    state, notices = step(state, 8, [b])  # disappearance is silent
    assert not notices
    end = warning("EDITED WIND", type="ended", description="ENDED - RED WARNING - EDITED WIND",
                  issued_at=stamp(NOW+9))
    state, notices = step(state, 9, [b], [end])
    assert [(n["kind"], n["headline"]) for n in notices] == [("ended", end["description"])]
    assert not step(state, 10, [b], [end])[1]


@pytest.mark.parametrize("changes", [{"check_verified": False}, {"check_verified": 1}, {"stale": True},
    {"file_sent_at": None}, {"checked_at": stamp(NOW-5401)}, {"file_sent_at": stamp(NOW-7201)},
    {"file_sent_at": stamp(NOW-1)}, {"checked_at": stamp(NOW-1)}, {"site": "wrong"}])
def test_untrusted_and_reordered_snapshots_preserve_ledger(changes):
    state, _ = step({}, 0, [warning()])
    assert step(state, 1, [warning("SNOW")], **changes) == (state, [])


def test_same_hazard_unique_anchors_ambiguous_end_and_shared_city_page():
    a, b = warning(), warning(anchor="B")
    state, _ = step({}, 0)
    state, notices = step(state, 1, [a, b])
    assert len({n["key"] for n in notices}) == 2
    end = warning(type="ended", description="ENDED - YELLOW WARNING - WIND", url=None)
    state, notices = step(state, 2, [], [end])
    assert not notices
    state, notices = step(state, 3, [b], [{**end, "url": a["url"]}])
    assert [n["kind"] for n in notices] == ["ended"]
    second = {**PLACE, "id": "mk-bay-marina", "name": "MK Bay Marina"}
    state, _ = advance(state, second, block(3), NOW+3)
    _, others = advance(state, second, block(4, [b]), NOW+4)
    assert others[0]["placeID"] == second["id"] and others[0]["area"] == "Kitimat"


def test_changing_anchor_reissue_expiry_and_nonwarnings():
    state, _ = step({}, 0, [warning()])
    state, notices = step(state, 1, [warning(anchor="revision", issued_at=stamp(NOW+1)),
                                      warning("FOG", type="advisory"), warning("OLD", expires_at=stamp(NOW))])
    assert not notices
    assert not step(state, 2, [], [warning("UNMATCHED", anchor="new", type="ended")])[1]


def test_documented_signing_input_and_der_signature(tmp_path):
    import base64
    path = "/database/1/iCloud.example/development/public/records/modify"
    date = "2026-12-10T00:00:00Z"
    vector = (date + ":ugCLP/LmT9D3IeYqQVnRBo2kw/jKQyv0CgQUwWcBMFk=:" + path).encode()
    assert ck.signing_input(date, path, b'{"operations":[]}') == vector
    # Generate a throwaway P-256 pair in memory. ECDSA signatures have a
    # random nonce, so verify the DER signature against the fixed input.
    pem = subprocess.check_output(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout"])
    pub = subprocess.run(["openssl", "ec", "-pubout"], input=pem, capture_output=True, check=True).stdout
    sig = tmp_path / "signature"
    def capture(url, headers, body):
        assert url == "https://api.apple-cloudkit.com" + path and body == b'{"operations":[]}'
        assert headers["X-Apple-CloudKit-Request-ISO8601Date"] == date
        assert headers["X-Apple-CloudKit-Request-KeyID"] == "unused"
        sig.write_bytes(base64.b64decode(headers["X-Apple-CloudKit-Request-SignatureV1"]))
        return 200, {}, b'{"records":[]}'
    env = {**development(), "CLOUDKIT_PRIVATE_KEY": pem.decode()}
    ck.Writer(env, post=capture, clock=lambda: datetime.fromisoformat(date).timestamp()).request("modify", {"operations": []})
    message = tmp_path / "input"
    message.write_bytes(vector)
    cmd = ["openssl", "dgst", "-sha256", "-verify", "/dev/stdin", "-signature", str(sig), str(message)]
    assert subprocess.run(cmd, input=pub, capture_output=True).returncode == 0
    message.write_bytes(vector + b"x")
    assert subprocess.run(cmd, input=pub, capture_output=True).returncode != 0


def development():
    return dict(CLOUDKIT_CONTAINER="iCloud.example", CLOUDKIT_ENVIRONMENT="development",
                CLOUDKIT_PRIVATE_KEY="unused", CLOUDKIT_KEY_ID="unused", PUSH_SEND="1")


def test_partial_results_retry_delay_and_matching_conflict():
    notices = push_test.scenarios("two", "sample", datetime.fromtimestamp(NOW, UTC))
    first, second = [ck.record(n) for n in notices]
    replies = [
        (200, {}, {"records": [first, {"recordName": second["recordName"], "serverErrorCode": "TRY_AGAIN_LATER",
                                       "retryAfter": 4}]}),
        (200, {}, {"records": [{"recordName": second["recordName"], "serverErrorCode": "ALREADY_EXISTS"}]}),
        (200, {}, {"records": [second]})]
    calls, sleeps = [], []
    def post(url, headers, body):
        calls.append((url, json.loads(body)))
        assert headers["X-Apple-CloudKit-Request-ISO8601Date"] == stamp(NOW)
        status, hdr, payload = replies.pop(0)
        return status, hdr, json.dumps(payload).encode()
    writer = ck.Writer(development(), post=post, sleep=sleeps.append, clock=lambda: NOW, signer=lambda *_: "test")
    assert writer.send(notices) == {n["key"] for n in notices}
    assert calls[0][1] == ck.modify_body([first, second])
    assert calls[1][1] == ck.modify_body([second]) and calls[2][0].endswith("/lookup")
    assert sleeps == [4]


def test_throttle_bounds_and_permanent_error():
    n = push_test.scenarios("one", "sample", datetime.fromtimestamp(NOW, UTC))[0]
    sleeps = []
    writer = ck.Writer(development(), sleep=sleeps.append, signer=lambda *_: "test",
                       post=lambda *_: (429, {"Retry-After": "6"}, b'{}'))
    assert writer.send([n]) == set() and sleeps == [6, 6]
    sleeps.clear()
    writer.post = lambda *_: (503, {"Retry-After": "90"}, b'{}')
    assert not writer.send([n]) and not sleeps
    assert writer.retry_at[n["key"]] >= writer.clock() + 89
    writer.post = lambda *_: (200, {}, json.dumps({"records": [{"recordName": n["key"],
                                "serverErrorCode": "ACCESS_DENIED"}]}).encode())
    assert not writer.send([n]) and not sleeps
    with pytest.raises(ValueError):
        ck.Writer({**development(), "CLOUDKIT_ENVIRONMENT": "production"})


@pytest.mark.parametrize("scenario,count", [("one", 1), ("two", 2), ("upgrade", 1), ("ended", 1)])
def test_synthetic_channel(scenario, count):
    ns = push_test.scenarios(scenario, "sample", datetime.fromtimestamp(NOW, UTC))
    assert len(ns) == count and len({n["key"] for n in ns}) == count
    for n in ns:
        fields = ck.record(n)["fields"]
        assert fields["test"] == {"type": "INT64", "value": 1}
        assert n["headline"].startswith("TEST")
        assert fields["level"]["value"] == n["level"]
        assert fields["deliveryLevel"]["value"] == ("ended" if scenario == "ended" else n["level"])


def published(public, data):
    public.mkdir(exist_ok=True)
    (public / "kitimat.json").write_text(json.dumps({"place": {"id": "kitimat"}, "alerts": data}))


@pytest.mark.parametrize("env", [{}, {"PUSH_SEND": "1"}, {**development(), "PUSH_SEND": ""}])
def test_shadow_writes_ledger_never_contacts_writer(tmp_path, env, capsys):
    store, public = tmp_path / "state", tmp_path / "public"
    for t, events in [(0, []), (1, [warning()])]:
        published(public, block(t, events))
        push.run(store, public, [PLACE], env, clock=lambda: NOW+t, writer=lambda _: pytest.fail("network"))
    state = json.loads((store / push.STATE).read_text())
    assert state["ledger"]["kitimat"]["incidents"] and not state["outbox"]
    assert capsys.readouterr().out.count("shadow kitimat new") == 1


def test_outbox_checkpoint_failure_exit_and_retry(tmp_path, monkeypatch, capsys):
    store, public = tmp_path / "data/store", tmp_path / "public"
    monkeypatch.setattr(push, "ROOT", tmp_path)
    monkeypatch.setattr(push.places, "selected", lambda: [PLACE])
    env = development()
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    now = int(datetime.now(UTC).timestamp())
    published(public, block(0, checked_at=stamp(now-1), file_sent_at=stamp(now-1)))
    assert push.main([]) == 0
    e = warning(issued_at=stamp(now-60), expires_at=stamp(now+3600))
    published(public, block(1, [e], checked_at=stamp(now), file_sent_at=stamp(now)))
    def failed_save():
        assert json.loads((store / push.STATE).read_text())["outbox"]
        raise OSError("checkpoint failed")
    monkeypatch.setattr(push, "checkpoint", failed_save)
    assert push.main(["--save-data"]) == 0
    assert "::warning::" in capsys.readouterr().out
    monkeypatch.setattr(ck.Writer, "send", lambda *_: (_ for _ in ()).throw(TimeoutError()))
    assert push.main([]) == 0
    assert "::warning::" in capsys.readouterr().out
    pending = json.loads((store / push.STATE).read_text())["outbox"]
    assert len(pending) == 1
    calls = []
    def accept(_, notices, eligible):
        calls.extend(n["key"] for n in notices if eligible(n))
        return set(calls)
    monkeypatch.setattr(ck.Writer, "send", accept)
    published(public, block(1, [e], check_verified=False))
    assert push.main([]) == 0 and not calls
    published(public, block(1, [e], checked_at=stamp(now), file_sent_at=stamp(now)))
    assert push.main([]) == 0 and calls == list(pending)
    final = json.loads((store / push.STATE).read_text())
    assert not final["outbox"]
    incident = next(iter(final["ledger"]["kitimat"]["incidents"].values()))
    assert set(incident["confirmed"]) == set(pending)


def test_headline_edit_without_anchor_and_ambiguous_cancel_do_not_ring():
    state, _ = step({}, 0, [warning(url=None)])
    edited = warning("DAMAGING WIND", url=None, issued_at=stamp(NOW+1))
    state, changes = step(state, 1, [edited])
    assert not changes
    state, changes = step(state, 2, [edited])
    assert not changes
    # Active evidence and an end with the same lineage conflict.
    conflicting = warning(url=None, type="ended", issued_at=stamp(NOW+3))
    assert not step(state, 3, [warning(url=None)], [conflicting])[1]


def test_explicit_end_then_new_episode_then_old_cancel():
    e = warning()
    state, _ = step({}, 0, [e])
    done = warning(type="ended", issued_at=stamp(NOW+1))
    state, notices = step(state, 1, [], [done])
    assert [n["kind"] for n in notices] == ["ended"]
    replacement = warning(anchor="B", issued_at=stamp(NOW+2))
    state, notices = step(state, 2, [replacement], [done])
    assert [n["kind"] for n in notices] == ["new"]
    assert not step(state, 3, [replacement], [done])[1]


def test_reissue_past_old_expiry_when_report_continues():
    state, _ = step({}, 0, [warning(expires_at=stamp(NOW+1))])
    assert not step(state, 2, [warning(anchor="revision", issued_at=stamp(NOW+2))])[1]


def test_conflict_with_different_fields_is_not_acknowledged():
    n = push_test.scenarios("one", "sample", datetime.fromtimestamp(NOW, UTC))[0]
    collision = ck.record({**n, "headline": "different"})
    replies = iter([{"recordName": n["key"], "serverErrorCode": "CONFLICT"}, collision])
    writer = ck.Writer(development(), signer=lambda *_: "test",
                       post=lambda *_: (200, {}, json.dumps({"records": [next(replies)]}).encode()))
    assert not writer.send([n])


def test_ci_rebuilds_published_block_from_verified_receipt(tmp_path, capsys):
    from wxc import citypage
    place = {**PLACE, "lat": 54, "lon": -128, "eccc_city_forecast": {"site": "s0000756", "name": "Kitimat"}}
    folder = tmp_path / place["id"]
    folder.mkdir()
    start = datetime(2026, 12, 10, 12, tzinfo=UTC).timestamp()
    for i, events in enumerate([[], [warning(issued_at=stamp(start), expires_at=stamp(start+3600))]]):
        saved = {"site": "s0000756", "name": "Kitimat", "warnings": events, "warnings_malformed": 0,
                 "file": f"20261210T12000{i}.000Z_MSC_CitypageWeather_s0000756_en.xml"}
        checked = {"site": saved["site"], "file": saved["file"], "binding": citypage.binding(saved),
                   "checked_at": stamp(start+i)}
        (folder / citypage.SAVED).write_text(json.dumps(saved))
        (folder / citypage.CHECKED).write_text(json.dumps(checked))
        push.run(tmp_path, tmp_path / "absent", [place], {}, from_store=True, clock=lambda: start+i)
    assert "shadow kitimat new yellow" in capsys.readouterr().out


def test_superseded_queue_sends_the_current_headline_never_the_old_one(tmp_path):
    store, public = tmp_path / "state", tmp_path / "public"
    failed = type("Failed", (), {"retry_at": {}, "send": lambda self, notices, eligible: set()})
    for t, events in [(0, []), (1, [warning()])]:
        published(public, block(t, events))
        push.run(store, public, [PLACE], development(), clock=lambda: NOW+t, writer=lambda _: failed())
    assert json.loads((store / push.STATE).read_text())["outbox"]
    published(public, block(2, [warning(description="UPDATED WARNING - WIND", issued_at=stamp(NOW+2))]))
    sent = []
    accepted = type("Accepted", (), {"retry_at": {}, "send": lambda self, notices, eligible:
                                     sent.extend(notices) or {n["key"] for n in notices}})
    push.run(store, public, [PLACE], development(), clock=lambda: NOW+2, writer=lambda _: accepted())
    assert [n["headline"] for n in sent] == ["UPDATED WARNING - WIND"]
    assert not json.loads((store / push.STATE).read_text())["outbox"]


def test_bootstrap_ambiguous_pair_cannot_become_new_when_one_row_remains():
    one = warning(url=None)
    two = warning(url=None, issued_at=stamp(NOW-30))
    state, _ = step({}, 0, [one, two])
    state, changes = step(state, 1, [one])
    assert not changes
    assert [n["kind"] for n in step(state, 2, [warning(colour="orange", url=None)])[1]] == ["upgrade"]


def test_identical_bootstrap_rows_remain_silent_if_later_distinguished():
    e = warning(url=None)
    state, _ = step({}, 0, [e, e])
    assert not step(state, 1, [e])[1]


def test_future_issue_and_historical_name_only_end_are_withheld():
    state, _ = step({}, 0)
    assert not step(state, 1, [warning(issued_at=stamp(NOW+60))])[1]
    state, changes = step(state, 2, [warning(url=None)])
    assert len(changes) == 1
    state, _ = step(state, 3)
    assert not step(state, 5403, [], [warning(type="ended", url=None, issued_at=stamp(NOW+5403))])[1]
