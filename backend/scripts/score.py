"""Nightly: score sources against the station, update habit fixes and weights.

Run from the repo root:
    uv run python backend/scripts/score.py                      # all live places
    uv run python backend/scripts/score.py --place kitimat
    uv run python backend/scripts/score.py --issue 2026-11-25   # as known on a date
    uv run python backend/scripts/score.py --if-needed          # skip places already scored
                                                                # with yesterday's station data
    uv run python backend/scripts/score.py --check-needed       # exit 10 if every place is scored

Writes data/store/<place>/scores.json (for publish.py) and
live_scores.csv (our stored pulls vs the station). How: backend/wxc/score.py.
Also scores ECCC's public city forecast against the same station on the same
issue times as our Consensus (shadow only, zero weight, never published:
eccc_shadow.csv and eccc_shadow.json; backend/wxc/eccc_shadow.py).
Exit code 1 if a place could not be scored, including when the new scores
were not good enough to replace the last good ones (backend/wxc/score.py,
why_unusable): then scores.json is left as it was and the reasons are in
scores_rejected.json and the refusal log.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import places as catalogue_places
from wxc import openmeteo as om  # noqa: E402
from wxc import eccc_shadow, hourly, nowcast  # noqa: E402
from wxc.score import already_scored, issue_date_now, pool_weather, score  # noqa: E402

STORE = ROOT / "data" / "store"


def summary_lines(s: dict) -> list[str]:
    """What the job log shows about new scores. Never fails on missing parts."""
    out = [f"issue date {s.get('issue_date')}, station data through {s.get('obs_through')}"]
    missing = s.get("sources_missing") or []
    out.append(f"sources with history {len(s.get('sources_with_history') or [])}"
               + (f", missing: {', '.join(missing)}" if missing else ""))
    d1 = (s.get("leads") or {}).get("1") or {}
    for var in ("tmax", "tmin"):
        v = d1.get(var)
        if not v:
            out.append(f"day 1 {var}: no stats")
            continue
        ws = sorted(((x.get("weight") or 0, m) for m, x in (v.get("sources") or {}).items()), reverse=True)
        out.append(f"day 1 {var}: consensus recent miss {v.get('consensus_mae')} deg C; weights "
                   + ", ".join(f"{m} {w:.0%}" for w, m in ws))
    for x in s.get("downloads_stale") or []:
        out.append(f"not refreshed ({x.get('why')}): {x.get('download')} {x.get('source')}"
                   + (f" {x['day']}" if x.get("day") else "") + (f", used {x['used']}" if x.get("used") else ""))
    return out


def score_now_log(place: dict) -> None:
    """The "now" log against the station (backend/wxc/nowcast.py): every night,
    whether or not the forecast scores are due. Never fails the run."""
    try:
        r = nowcast.score(STORE, place["id"], int(time.time()), place)
    except Exception as e:
        print(f"  now log not scored: {e}")
        return
    if r is None:
        print("  now log: nothing logged yet")
        return
    for L in r["leads"]:
        t, w = L["temp"], L["rain_or_snow"]
        print(f"  now log lead {L['lead']} h: temp miss {t['miss']} ({t['n']}), rain or snow "
              f"hit {w['hit_rate']} false alarm {w['false_alarm_ratio']} ({w['n']}, {w['wet_hours']} wet)")
    h = r.get("hide_a_station")
    if h:
        a = h["all"]
        print(f"  now blend, hide a station (since {h['since'][:10]}): miss {a['miss']} deg C ({a['n']}), "
              f"station only {a['station_only_miss']} vs blend {a['miss_same_readings']} on the same {a['n_vs_station_only']}")


def score_hourly(place: dict, cfg: dict, issue, done: dict | None = None) -> None:
    """Hourly habit fix by hour of day (backend/wxc/hourly.py) from the saved
    Previous Runs copies and station records: nothing new is downloaded.
    Never fails the run. done: the result score() already wrote together
    with the other score files (to-do #57); then only reported here."""
    if done is not None:
        r = done["hourly"]
    else:
        try:
            r = hourly.score(STORE, place, cfg, issue, int(time.time()))
        except Exception as e:
            print(f"  hourly habit fix not computed: {e}")
            return
    if r is None:
        print("  hourly habit fix: no Previous Runs copies or station records yet")
        return
    air = r.get("air") or {}
    print(f"  hourly record: wind {len(air.get('wind', {}))}, humidity {len(air.get('rh', {}))}, "
          f"chance of rain {len(air.get('wet', {}))} sources")
    if not r.get("sources"):
        return
    cells = sum(1 for m in r["sources"].values() for L in m.values() for b in L["bias"] if b is not None)
    print(f"  hourly habit fix: {len(r['sources'])} sources, {cells} source x lead x hour cells "
          f"(station {r['station_from']} to {r['station_to']})")


def score_eccc_shadow(place: dict) -> None:
    """ECCC's city forecast against the station, paired with the issue ledger
    (backend/wxc/eccc_shadow.py). Nothing new is downloaded; zero weight.
    Never fails the run."""
    try:
        r = eccc_shadow.score(STORE, place)
    except Exception as e:
        print(f"  ECCC shadow score not computed: {e}")
        return
    if r is None:
        print("  ECCC shadow score: no logged ECCC issues yet")
        return
    d1 = (r["slots"].get("morning") or {}).get("1") or {}
    hi = d1.get("high") or {}
    print(f"  ECCC shadow score (zero weight): {r['issues_logged']} issues logged since {r['first_issue']}, "
          f"{r['target_days_with_station_data']} target days with station data; morning day 1 high "
          f"{hi.get('days', 0)} paired days, ours {hi.get('ours_mae')} vs ECCC {hi.get('eccc_mae')} deg C "
          f"(numbers from {r['min_days_for_a_number']} days; verdict not before {r['verdict_earliest']})")
    b = r.get("before_ledger") or {}
    bh = ((b.get("slots") or {}).get("morning") or {}).get("1", {}).get("high") or {}
    if b.get("slot_times"):
        print(f"  ECCC alone before our ledger: {b['slot_times']} slot times; morning day 1 high "
              f"{bh.get('days', 0)} days, ECCC {bh.get('eccc_mae')} deg C")


def check_needed(args) -> int:
    """Check whether any place still needs scoring for the issue date (to-do #64).
    Does no scoring and no downloads. Exits 10 if none do, 0 if at least one
    needs scoring or if anything raises (fail open: run the job)."""
    try:
        places = catalogue_places.selected(args.place)
        issue = args.issue or issue_date_now()
        any_needed = False
        for place in places:
            if catalogue_places.plain(place):
                print(f"{place['id']}: {catalogue_places.UNVERIFIED}")
                continue
            if already_scored(STORE, place["id"], issue, freshest_day=args.freshest_day,
                              hour_ending_rain=args.hour_ending_rain):
                print(f"{place['id']}: already scored")
            else:
                print(f"{place['id']}: needed")
                any_needed = True
        return 0 if any_needed else 10
    except Exception as e:
        print(f"check-needed error: {e}")
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place")
    ap.add_argument("--fast-nightly", action="store_true",
                    help="reuse verified Previous Runs history and replace the final seven UTC days")
    ap.add_argument("--freshest-day", action="store_true",
                    help="experimental: request Previous Runs through the issue date so "
                         "yesterday's climate day is complete")
    ap.add_argument("--hour-ending-rain", action="store_true",
                    help="experimental: count the 06 UTC precipitation hour in the day that closes then")
    ap.add_argument("--issue", type=dt.date.fromisoformat, help="issue date, default today")
    ap.add_argument("--if-needed", action="store_true",
                    help="skip a place whose scores.json already has yesterday's station data")
    ap.add_argument("--check-needed", action="store_true",
                    help="check whether any place needs scoring; exit 10 if none do, 0 otherwise")
    args = ap.parse_args(argv)
    if args.check_needed:
        return check_needed(args)

    cfg = json.loads((ROOT / "config" / "sources.json").read_text())
    cfg["freshest_day"], cfg["hour_ending_rain"] = args.freshest_day, args.hour_ending_rain
    cfg["fast_nightly"] = args.fast_nightly
    places = catalogue_places.selected(args.place)

    ok, scored = True, 0
    for place in places:
        print(f"{place['name']}:")
        if catalogue_places.plain(place):
            print("  local track record unavailable")
            continue
        score_now_log(place)
        issue = args.issue or issue_date_now()
        if args.if_needed and already_scored(STORE, place["id"], issue, freshest_day=args.freshest_day,
                                                hour_ending_rain=args.hour_ending_rain):
            print(f"  already scored for {issue} with station data through the day before"
                  " and every download fresh; skipped")
            score_hourly(place, cfg, issue)
            score_eccc_shadow(place)
            continue
        try:
            r = score(place, cfg, STORE, issue=issue)
        except Exception as e:
            print(f"  not scored: {e}")
            ok = False
            continue
        scored += 1
        for line in summary_lines(r["scores"]):
            print("  " + line)
        print(f"  live pulls scored: {len(r['live'])} rows")
        score_hourly(place, cfg, issue, done=r)
        score_eccc_shadow(place)
    if cfg.get("weather_correction") and scored:  # rule T1's slopes, pooled over the places scored for this date
        try:
            ids = [p["id"] for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]]
            w = pool_weather(STORE, ids, args.issue or issue_date_now())
            print("Weather slopes: " + (f"pooled from {', '.join(w['pooled_from'])}" if w else "no place has weather rows yet"))
        except Exception as e:
            print(f"Weather slopes not written: {e}")
            ok = False
    print(om.usage_summary())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
