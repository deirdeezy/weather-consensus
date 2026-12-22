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


def test_replay_uses_minutes_for_exact_timing_and_falls_back_to_hourly(tmp_path):
    import gzip
    import json
    from datetime import UTC, datetime, timedelta

    folder = tmp_path / "kitimat"
    swob = folder / "swob"
    swob.mkdir(parents=True)
    (swob / "fields.json").write_text('{"sets":[[]]}')

    # Two hourly records:
    # 1) 13:00-14:00Z has 3.0 mm (rain fell 13:45-13:59Z, dry at 13:10Z issue)
    # 2) 14:00-15:00Z has 0.0 mm (rain fell 13:55-14:00Z, wet 10-min window at 14:05Z issue)
    # 3) 15:00-16:00Z has 2.0 mm, NO minute records -> must fall back to hourly truth.
    with (swob / "hourly-2026-12.jsonl").open("w") as hf:
        for hr, pcpn in [("2026-12-21T14:00:00Z", 3.0), ("2026-12-21T15:00:00Z", 0.0),
                         ("2026-12-21T16:00:00Z", 2.0)]:
            print(json.dumps({"t": hr, "c": 0, "v": {"pcpn_amt_pst1hr": pcpn, "rnfl_amt_pst1hr": pcpn}}), file=hf)

    issues = [
        ("2026-12-21T13:10:00Z", False, 0.0, 0.0),  # dry at 13:10, rain only after 13:45 -> agree with minutes
        ("2026-12-21T14:05:00Z", True, 0.4, 0.4),   # rain ended 14:00, still in 10m window at 14:05 -> agree with minutes
        ("2026-12-21T15:10:00Z", False, 0.0, 0.0),  # no minutes around 15:10 -> fallback hourly 2.0 mm -> miss
    ]
    with (folder / "now_log.jsonl").open("w") as log:
        for issue, falling, g, b in issues:
            cond = {"falling": falling, "phase": "rain" if falling else None,
                    "class": "rain" if falling else "cloudy", "cloud_pct": 80}
            pn = {"gauge_10min_mm": g, "rain_gauge_10min_mm": b,
                  "wet_bulb": 4.0, "wet_bulb_from": "minute", "air_temp": 4.5}
            print(json.dumps({"issued_at": issue, "now": {"condition": cond, "precip_now": pn}, "strip": []}), file=log)

    # First check WITHOUT minute files: hourly fallback scores 13:10 as miss, 14:05 as false, 15:10 as miss.
    _, rows_hourly = replay.read(tmp_path)
    by_issue_h = {r["issue"]: r for r in rows_hourly}
    assert by_issue_h["2026-12-21T13:10:00Z"]["result"] == "miss"
    assert by_issue_h["2026-12-21T14:05:00Z"]["result"] == "false"
    assert by_issue_h["2026-12-21T15:10:00Z"]["result"] == "miss"

    # Now add gzipped minute archive for 2026-12-21 covering 13:00..14:20Z (gap after 14:20Z).
    t0 = datetime(2026, 12, 21, 13, 0, tzinfo=UTC)
    minute_lines = []
    for m in range(81):  # 13:00 through 14:20
        t = t0 + timedelta(minutes=m)
        # Rain fell 13:55..14:00Z (0.4 mm total); 10-min weighing gauge sees 0.4 from 13:56..14:05Z.
        in_rain = 55 <= m <= 59
        in_10m_window = 56 <= m <= 65
        rec = {
            "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "pcpn_amt_pst10mts": 0.4 if in_10m_window else 0.0,
            "pcpn_amt_pst10mts-data_flag-value": 1,
            "rnfl_amt_pst1mt": 0.2 if m in (57, 59) else 0.0,
            "rnfl_amt_pst1mt-qa": 100,
            "wetblb_temp": 4.0,
            "wetblb_temp-data_flag-value": 1,
            "air_temp": 4.5,
            "air_temp-qa": 100,
        }
        minute_lines.append(json.dumps(rec, separators=(",", ":"), sort_keys=True))
    with gzip.open(swob / "minutes-2026-12-21.jsonl.gz", "wt", encoding="utf-8") as gf:
        gf.write("\n".join(minute_lines) + "\n")

    _, rows_min = replay.read(tmp_path)
    by_issue_m = {r["issue"]: r for r in rows_min}
    assert by_issue_m["2026-12-21T13:10:00Z"]["truth"] == "minutes"
    assert by_issue_m["2026-12-21T13:10:00Z"]["mm"] == 0.0
    assert by_issue_m["2026-12-21T13:10:00Z"]["result"] == "agree"
    assert by_issue_m["2026-12-21T13:10:00Z"]["mode"] == "minutes"

    assert by_issue_m["2026-12-21T14:05:00Z"]["truth"] == "minutes"
    assert by_issue_m["2026-12-21T14:05:00Z"]["mm"] == 0.4
    assert by_issue_m["2026-12-21T14:05:00Z"]["result"] == "agree"
    assert by_issue_m["2026-12-21T14:05:00Z"]["mode"] == "minutes"

    assert by_issue_m["2026-12-21T15:10:00Z"]["truth"] == "hourly"
    assert by_issue_m["2026-12-21T15:10:00Z"]["mm"] == 2.0
    assert by_issue_m["2026-12-21T15:10:00Z"]["result"] == "miss"
