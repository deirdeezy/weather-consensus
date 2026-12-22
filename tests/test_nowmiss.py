"""Replay NOWX and NOWMISS with the inputs saved at publication."""
import datetime as dt
import json
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from scripts import now_replay as replay
from wxc import nowcast, obs


def continuation(block, sources, now):
    """A wet previous hour needs unanimous support for the ongoing hour."""
    pn = block.get("precip_now") or {}
    past = nowcast._finite_number(block.get("precip_1h_mm"))
    if (past is None or past < nowcast.WET_MM
            or nowcast._finite_number(pn.get("gauge_10min_mm")) != 0
            or nowcast._finite_number(pn.get("rain_gauge_10min_mm")) != 0):
        return False
    try:
        observed = dt.datetime.fromisoformat(pn.get("observed_at"))
    except (TypeError, ValueError):
        return False
    if observed.tzinfo is None or not 0 <= now - observed.timestamp() <= 900:
        return False
    end = dt.datetime.fromtimestamp(now - now % 3600 + 3600, dt.timezone.utc)
    hour = nowcast.forecast_hour(sources, nowcast.hour_key(end))
    return hour["sources"]["precip"] >= 3 and hour["chance"] == 100


def forecasts(entry, runs, end):
    strips = {s["valid"]: s for s in entry["strip"] if s.get("by_source")}
    nearest = entry["now"]["condition"]["forecast_hour"]
    sources = {}
    for name, fields in strips[end]["by_source"].items():
        precip = {} if fields[1] is None else {end[:16]: fields[1]}
        if nearest != end:
            series = runs[name]
            i = bisect_right(series, entry["issued_at"], key=lambda item: item[0])
            assert i
            pull = series[i - 1][1]
            assert all(pull.get(t[:16]) == s["by_source"][name][1] for t, s in strips.items())
            if nearest[:16] in pull:
                precip[nearest[:16]] = pull[nearest[:16]]
        sources[name] = dict(precip=precip, temp={}, cloud={}, snowfall={})
    return sources


def main(store, details):
    rows = {(r["place"], r["issue"]): r for r in map(json.loads, details)}
    counts = defaultdict(Counter)
    study = Counter()
    wet = defaultdict(list)
    for r in rows.values():
        if r["mode"] == "totals" and r["falling"]:
            wet[r["place"], r["end"]].append(r["issue"])
    for path in sorted(store.glob("*/now_log.jsonl")):
        place = path.parent.name
        runs, _ = replay.pulls(path.parent)
        for entry in map(json.loads, path.open()):
            issue = entry["issued_at"]
            n = entry["now"]
            if not (n or {}).get("condition"):
                continue
            r = rows[place, issue]
            # Apply today's cold bucket veto to historical minute flags.
            cold = r["wb"] if r["wb"] is not None else r["air"]
            if (cold is not None and cold <= obs.BUCKET_COLD_C
                    and r["gauge"] is not None and r["gauge"] < obs.FALLING_GAUGE_MM
                    and (r["bucket"] or 0) >= obs.FALLING_TIP_MM):
                n["precip_now"]["falling"] = False
            sources = forecasts(entry, runs, r["end"])
            stamp = int(datetime.fromisoformat(issue).timestamp())
            before = nowcast.condition(n, nowcast.now_forecast(sources, stamp))[0]["falling"]
            after = True if before is False and continuation(n, sources, stamp) else before
            if r["result"] == "miss":
                study["published misses"] += 1
                study["both zero"] += r["gauge"] == r["bucket"] == 0
                study["wet last hour"] += (n.get("precip_1h_mm") or 0) >= 0.2
                study["unanimous"] += r["chance"] == 100
                times = wet[place, r["end"]]
                study["earlier"] += any(t < issue for t in times)
                study["later"] += any(t > issue for t in times)
                study["quarter " + str(int(issue[14:16]) // 15)] += 1
            for group in ("all", place + " " + r["band"]):
                for label, value in (("before", before), ("after", after)):
                    counts[group][label, replay.score(value, r["mm"])] += 1
    print(study)
    c = counts["all"]
    assert sum(c.values()) == 2 * len(rows)
    extra = c["after", "false"] - c["before", "false"]
    print(len(rows), "issues", extra, "extra false", round(100 * extra / c["before", "false"], 1),
          "%", c["before", "miss"] - c["after", "miss"], "misses removed")
    for group, c in sorted(counts.items()):
        print(group, *(c[label, k] for label in ("before", "after")
                       for k in ("false", "miss", "agree", "trace", "unknown")))


@pytest.mark.parametrize("past,amounts,age,expected", [
    (0.2, [0.2]*3, 900, True),
    (0.1, [0.2]*3, 0, False),
    (None, [0.2]*3, 0, False),
    (0.2, [0.2]*2, 0, False),
    (0.2, [0.2, 0.2, 0], 0, False),
    (0.2, [0.2]*3, 901, False),
    (0.2, [0.2]*3, -1, False),
])
def test_continuation(past, amounts, age, expected):
    from datetime import UTC, datetime
    now = int(datetime(2026, 12, 1, 0, 10, tzinfo=UTC).timestamp())
    key = "2026-12-01T01:00"
    sources = {i: {"temp": {}, "cloud": {}, "snowfall": {key: 0},
                   "precip": {key: mm, "2026-12-01T00:00": 0}}
               for i, mm in enumerate(amounts)}
    pn = {"observed_at": replay.nowcast.iso(now - age), "gauge_10min_mm": 0,
          "rain_gauge_10min_mm": 0, "falling": False}
    block = {"precip_now": pn, "precip_1h_mm": past}
    assert continuation(block, sources, now) is expected


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.stdin)
