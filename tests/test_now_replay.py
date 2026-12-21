"""Published calls versus the complete station hour containing publication."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from scripts import now_replay as replay


@pytest.mark.parametrize("falling,mm,result", [
    (True, 0, "false"), (False, 0.2, "miss"), (False, 0, "agree"),
    (True, 0.2, "agree"), (True, 0.1, "trace"), (None, 0, "unknown"),
    (False, None, "unknown"),
])
def test_score(falling, mm, result):
    assert replay.score(falling, mm) == result


def test_bad_gauge_is_not_dry():
    assert replay.amount({"pcpn_amt_pst1hr": 0, "pcpn_amt_pst1hr-qa": 0}, "pcpn") is None


def test_hour_and_model_tie():
    assert replay.end_hour("2026-11-30T23:10:00Z") == "2026-12-01T00:00:00Z"
    strip = {"by_source": {"a": [0, 0.2, 0, None], "b": [0, 0, 0, None],
                           "c": [0, None, None, None]}}
    assert replay.model(strip)["wet"] is True


def test_cold_tip_boundary():
    assert replay.rerun(0, 0.2, 0, 1)["falling"] is False
    assert replay.rerun(None, 0.2, 0, 1)["falling"] is False  # one signal only (NOWX)
    # Above freezing the station counts the tip, but NOWX (21 Dec 2026) needs a second
    # signal before "now" says falling: a lone tip with a dry weighing gauge and no models is not enough.
    assert replay.rerun(0, 0.2, 0.1, 1)["falling"] is False


def test_prior_vote_rejects_later_or_different_runs():
    runs = {"a": [("2026-12-01T03:00:00Z", {"2026-12-01T03:00": 1, "2026-12-01T04:00": 0})]}
    strips = {"2026-12-01T04:00:00Z": {"by_source": {"a": [None, 0, None, None]}}}
    nearest = "2026-12-01T03:00:00Z"
    assert replay.prior_vote(runs, nearest, strips, nearest) is True
    assert replay.prior_vote(runs, "2026-12-01T02:59:59Z", strips, nearest) is None
    strips["2026-12-01T04:00:00Z"]["by_source"]["a"][1] = 1
    assert replay.prior_vote(runs, nearest, strips, nearest) is None


@pytest.mark.xfail(strict=False, raises=AssertionError,
                   reason="Ten-minute readings disagree with both hourly gauges")
@pytest.mark.parametrize("case,gauge,bucket,wb,air,expected", [
    ("victoria-1213T160015", 0.2, 0.2, 6.7, 7.1, False),
    ("kitimat-1213T160014", 0.1, 0.2, 1.0, 1.0, False),
    ("powell-river-1214T061647", 0.0, 0.2, 3.5, 3.7, False),
    ("kitimat-1206T010227", 0.1, 0.0, 3.2, 3.2, False),
    ("squamish-1218T081157", 0.0, 0.0, 8.8, 8.9, True),
    ("victoria-1215T041111", 0.0, 0.0, 8.6, 8.8, True),
    ("victoria-1213T233556", 0.0, 0.0, 6.1, 6.2, True),
    ("victoria-1218T221126", None, 0.0, 5.1, 6.3, True),
    ("ottawa-1214T061649", 0.0, 0.0, 5.2, 6.8, True),
])
def test_measured_hour(case, gauge, bucket, wb, air, expected):
    assert replay.rerun(gauge, bucket, wb, air)["falling"] is expected, case


@pytest.mark.xfail(strict=False, raises=AssertionError,
                   reason="Forecast fallback said rain with both hourly gauges dry")
@pytest.mark.parametrize("issue,amounts", [
    ("2026-12-14T13:56:55Z", [0.6, 0.33, 0.1, 0.2, 0.0, 0.0, 0.97, 0.2, 0.1]),
    ("2026-12-14T21:56:03Z", [0.67, 0.43, 0.0, 0.0, 0.0, 0.4, 0.93, 0.0, 0.3]),
    ("2026-12-14T22:55:53Z", [0.67, 0.43, 0.0, 0.0, 0.0, 0.3, 0.93, 0.1, 0.2]),
    ("2026-12-18T06:38:59Z", [1.2, 0.82, 0.1, 0.0, 0.0, 0.7, 1.38, 1.8, 0.0]),
    ("2026-12-18T07:55:56Z", [1.2, 0.82, 0.0, 0.0, 0.0, 0.2, 1.38, 0.3, 0.1]),
    ("2026-12-18T08:56:01Z", [1.2, 0.82, 0.0, 0.2, 0.0, 0.2, 1.38, 0.0, 0.1]),
])
def test_vancouver_forecast_hour(issue, amounts):
    strip = {"by_source": {i: [None, mm, None, None] for i, mm in enumerate(amounts)}}
    assert replay.fallback(replay.model(strip)) is False, issue


def test_nightly_only_flags_completed_disagreements(tmp_path, monkeypatch, capsys):
    import json
    from datetime import UTC, datetime, timedelta

    end = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    folder = tmp_path / "town"
    swob = folder / "swob"
    swob.mkdir(parents=True)
    (swob / "fields.json").write_text('{"sets":[[]]}')
    with (folder / "now_log.jsonl").open("w") as log:
        for age, falling in [(24, True), (23, False), (1, True), (0, False), (-1, True)]:
            valid = end - timedelta(hours=age)
            issue = valid - timedelta(minutes=15)
            cond = {"falling": falling, "phase": None, "class": None}
            print(json.dumps({"issued_at": issue.strftime("%Y-%m-%dT%H:%M:%SZ"),
                              "now": {"condition": cond}, "strip": []}), file=log)
            with (swob / f"hourly-{valid:%Y-%m}.jsonl").open("a") as archive:
                print(json.dumps({"t": valid.strftime("%Y-%m-%dT%H:%M:%SZ"), "c": 0,
                                  "v": {"pcpn_amt_pst1hr": 0 if age else 1}}), file=archive)
    monkeypatch.setattr(sys, "argv", ["now_replay.py", "--last", "24h", "--store", str(tmp_path)])
    replay.main()
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert " false " in lines[0] and " miss " in lines[1]
