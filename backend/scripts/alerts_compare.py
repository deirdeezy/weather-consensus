"""Compare the two ECCC alert routes from the shadow files on disk (to-do #54).

Reads data/store/<place>/alerts_shadow.jsonl (backend/wxc/geomet_alerts.py,
written by obs.py) and prints, per place and in total: recorded checks,
agreements, events only in the old route (city page), only in the new route
(GeoMet weather-alerts), and for events both saw, how many minutes after the
old route the new one first had it (negative: earlier). Then the switch rule
(docs/research/ECCC_CITYPAGE_DISCOVERY.md, "Switch plan, 19 Dec 2026").

A line is written only when the routes differ, the new set changed, or once a
day, so "checks" counts recorded checks, not every run. An event is one
(type, English alert name, colour) from when either route first has it until
neither has it. A miss is time the old route had an event the new one did not
(measured between recorded lines, so its resolution is the run interval).
No network, no writes.

    uv run python backend/scripts/alerts_compare.py
    uv run python backend/scripts/alerts_compare.py --store data/store
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import geomet_alerts  # noqa: E402

PASS_DAYS = 14
PASS_EVENTS = 10
PASS_MISS_MIN = 10


def _t(stamp) -> float | None:
    try:
        return dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def analyse(lines: list[dict]) -> dict:
    """Counts and events for one place's shadow lines."""
    rows = sorted(((t, x) for x in lines if (t := _t(x.get("time"))) is not None), key=lambda r: r[0])
    out = {"checks": len(rows), "agreements": 0, "new_unverified": 0, "verified_incomplete": 0,
           "events": 0, "matched": 0, "only_old": 0, "only_new": 0, "first_seen_diff_min": [],
           "max_miss_min": 0.0, "misses_over_limit": 0, "verified_misses": 0,
           "first": rows[0][0] if rows else None, "last": rows[-1][0] if rows else None}
    active: dict[tuple, dict] = {}

    def close(ev):
        out["events"] += 1
        if ev["old"] is not None and ev["new"] is not None:
            out["matched"] += 1
            out["first_seen_diff_min"].append((ev["new"] - ev["old"]) / 60)
        elif ev["old"] is not None:
            out["only_old"] += 1
        else:
            out["only_new"] += 1
        out["max_miss_min"] = max(out["max_miss_min"], ev["max_miss"])
        if ev["max_miss"] > PASS_MISS_MIN:
            out["misses_over_limit"] += 1

    for t, x in rows:
        old = {tuple(e) for e in x.get("old") or [] if isinstance(e, list)}
        new = {tuple(e) for e in x.get("new") or [] if isinstance(e, list)}
        if old == new:
            out["agreements"] += 1
        if not x.get("new_verified"):
            out["new_unverified"] += 1
        elif x.get("new_problem") or x.get("new_checked_at") is None:
            out["verified_incomplete"] += 1
        for tr in old | new:
            ev = active.setdefault(tr, {"old": None, "new": None, "miss_from": None, "max_miss": 0.0})
            if tr in old and ev["old"] is None:
                ev["old"] = t
            if tr in new and ev["new"] is None:
                ev["new"] = t
            if tr in old and tr not in new:
                if ev["miss_from"] is None:
                    ev["miss_from"] = t
                    if x.get("new_verified"):
                        out["verified_misses"] += 1
                ev["max_miss"] = max(ev["max_miss"], (t - ev["miss_from"]) / 60)
            elif ev["miss_from"] is not None:
                ev["max_miss"] = max(ev["max_miss"], (t - ev["miss_from"]) / 60)
                ev["miss_from"] = None
        for tr in [k for k in active if k not in old | new]:
            ev = active.pop(tr)
            if ev["miss_from"] is not None:
                ev["max_miss"] = max(ev["max_miss"], (t - ev["miss_from"]) / 60)
            close(ev)
    for ev in active.values():  # still listed at the last line
        close(ev)
    return out


def _diffs(values) -> str:
    if not values:
        return "none"
    v = sorted(values)
    return f"median {v[len(v) // 2]:+.0f} min, range {v[0]:+.0f} to {v[-1]:+.0f} min"


def _print(name: str, s: dict) -> None:
    print(f"{name}: checks {s['checks']}, agreements {s['agreements']}, events {s['events']} "
          f"(both {s['matched']}, only old route {s['only_old']}, only new route {s['only_new']}), "
          f"new route first seen vs old: {_diffs(s['first_seen_diff_min'])}, "
          f"longest miss {s['max_miss_min']:.0f} min, new checks not verified {s['new_unverified']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", type=Path, default=ROOT / "data" / "store")
    args = ap.parse_args(argv)
    files = sorted(args.store.glob(f"*/{geomet_alerts.SHADOW}"))
    if not files:
        print(f"No shadow files in {args.store}.")
        return 0
    keys = ("checks", "agreements", "new_unverified", "verified_incomplete", "events", "matched",
            "only_old", "only_new", "misses_over_limit", "verified_misses")
    total = {k: 0 for k in keys} | {"first_seen_diff_min": [], "max_miss_min": 0.0, "first": None, "last": None}
    for path in files:
        s = analyse(geomet_alerts.read_lines(path))
        _print(path.parent.name, s)
        for k in keys:
            total[k] += s[k]
        total["first_seen_diff_min"] += s["first_seen_diff_min"]
        total["max_miss_min"] = max(total["max_miss_min"], s["max_miss_min"])
        for k, pick in (("first", min), ("last", max)):
            if s[k] is not None:
                total[k] = s[k] if total[k] is None else pick(total[k], s[k])
    _print("Total", total)
    days = (total["last"] - total["first"]) / 86400 if total["first"] is not None else 0.0
    rules = [(f"at least {PASS_DAYS} days", days >= PASS_DAYS, f"{days:.1f} days"),
             (f"at least {PASS_EVENTS} alert events", total["events"] >= PASS_EVENTS, f"{total['events']} events"),
             (f"no event missed for more than {PASS_MISS_MIN} min while in effect",
              total["misses_over_limit"] == 0, f"{total['misses_over_limit']} events, "
              f"{total['verified_misses']} missed by a verified new check"),
             ("no check marked verified that was incomplete", total["verified_incomplete"] == 0,
              f"{total['verified_incomplete']} checks")]
    for label, ok, detail in rules:
        print(f"  {'met' if ok else 'NOT met'}: {label} ({detail})")
    print("Switch rule: " + ("passed" if all(ok for _, ok, _ in rules) else "not passed, nothing switches"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
