"""Write the latest Consensus for each live place to public/<place>.json.

Run from the repo root, after refresh.py (and score.py at least once):
    uv run python backend/scripts/publish.py                 # all live places
    uv run python backend/scripts/publish.py --place kitimat
    uv run python backend/scripts/publish.py --now-only      # light run: "now" only

--now-only (the light "now only" run, .github/workflows/now.yml): rewrite the
file and the now log from saved pulls, after obs.py has refreshed the
stations. No model is pulled, and the consensus log and the issue ledger are
left alone.

File format: docs/JSON_SCHEMA.md. How: backend/wxc/publish.py.
Problems are logged to data/store/refusals.jsonl. Exit code 1 if a place
could not be published (for example no saved pulls).

A scored place whose first nightly scoring has not run yet (no scores.json)
is published as a plain place (model average, no Certainty, weights_as_of
null), with a refusal line and a GitHub Actions warning; the run goes on.
It gets no issue ledger or consensus log line: that plain average is not the
scored method's live record (4 Dec 2026).

The issue ledger (to-do #57) gets this run's lines only when every place
published: a failed place fails the job, so no place file of the run is
deployed, and a ledger line would record a forecast nobody was served. The
held lines are logged (kind "ledger_held"); the next complete run in the same
slot records its own.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import places as catalogue_places  # noqa: E402
from wxc import sky_store  # noqa: E402
from wxc.refresh import _write_json, iso  # noqa: E402
from wxc.publish import PENDING_NOTE, issue_date_at, log_issue, publish, scores_pending  # noqa: E402
from wxc.refresh import refusal_logger  # noqa: E402

STORE = ROOT / "data" / "store"
OUT = ROOT / "public"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place")
    ap.add_argument("--now-only", action="store_true", help="leave the consensus log and issue ledger alone")
    ap.add_argument("--alerts-only", action="store_true",
                    help="fast alerts publish: update only alerts when public/<place>.json exists, no log writes")
    ap.add_argument("--hourly-wind-fit", type=Path, metavar="JSON",
                    help="experimental station wind correction for feels like")
    args = ap.parse_args()
    wind_fit = json.loads(args.hourly_wind_fit.read_text()) if args.hourly_wind_fit else None

    cfg = json.loads((ROOT / "config" / "sources.json").read_text())
    places = catalogue_places.selected(args.place)

    ok = True
    ledger: list = []
    for place in places:
        print(f"{place['name']}:")
        pending = scores_pending(place, STORE)
        try:
            doc = publish(place, cfg, STORE, OUT, backtest_dir=ROOT / "data" / "backtest",
                          now_only=args.now_only, hourly_wind_fit=wind_fit, ledger_out=ledger,
                          alerts_only=args.alerts_only)
        except Exception as e:
            print(f"  not published: {e}")
            ok = False
            continue
        d1 = doc["days"][0]
        size = (OUT / f"{place['id']}.json").stat().st_size
        print(f"  issued {doc['issued_at']}, newest run {doc['newest_run_at']}, "
              f"stale {doc['stale']}, weights as of {doc['weights_as_of']}")
        if pending:  # published, and the run goes on; the warning shows in the Actions run summary
            print(f"::warning::{place['name']}: {PENDING_NOTE}")
        verification = (catalogue_places.UNVERIFIED if catalogue_places.plain(place) or pending else
                        f"Certainty {d1['certainty']}% {d1['tier']}")
        print(f"  day 1 ({d1['date']}): high {d1['high']}, low {d1['low']}, "
              f"precip {d1['precip_mm']} mm ({d1['precip_chance']}%), "
              f"{verification}")
        n = doc.get("now") or {}
        b = n.get("blend")
        if b:
            print(f"  now: {n.get('temp')} deg C ({b['status']}, {b['station_count']} stations"
                  + (f"; {b['reason']}" if b.get("reason") else "")
                  + f"), station alone {(n.get('station_values') or {}).get('temp', n.get('temp'))}")
        print(f"  wrote public/{place['id']}.json ({size:,} bytes)")
    for store, pid, line in ledger:
        if ok:
            log_issue(store, pid, line)
        else:
            refusal_logger(store, pid, print)("publish", "ledger_held",
                                              f"{line['slot']} {line['slot_start']}: not recorded, "
                                              "a place of this run was not published")
    if ok and not args.place and any(p.get("status") == "catalogue" for p in places):
        _write_json(OUT / "places.json", catalogue_places.catalogue(places))
    write_sky_habit(STORE, OUT)
    return 0 if ok else 1


def write_sky_habit(store: Path, out: Path, now: int | None = None) -> None:
    """public/sky/habit.json: the sky habit fix pooled over the four starting places, per lead
    and model (what a searched place uses; docs/JSON_SCHEMA.md). Never fails the run."""
    now = int(time.time() if now is None else now)
    try:
        doc = sky_store.habit_document(store, issue_date_at(now), iso(now))
        _write_json(out / "sky" / "habit.json", doc)
        n = sum(1 for lead in doc["leads"].values() for f in lead.values() if f["b"] is not None)
        print(f"wrote public/sky/habit.json ({n} lead and model habit fixes, rule in force {doc['in_force']})")
    except Exception as e:
        print(f"::warning::public/sky/habit.json not written: {type(e).__name__}: {e}")


if __name__ == "__main__":
    sys.exit(main())
