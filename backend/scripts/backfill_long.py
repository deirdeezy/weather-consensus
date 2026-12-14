"""Paced backfill of Open-Meteo Single Runs (days 8 to 14) into a data branch checkout.

Run from the repo root:
    uv run python backend/scripts/backfill_long.py --store ../weather-consensus-data --dry-run
    uv run python backend/scripts/backfill_long.py --store ../weather-consensus-data \\
        --places victoria,powell-river,squamish,burnaby --max-calls 7200

Uses the exact same day list (wxc.score.long_days) and model pool as score.fetch_long,
reusing wxc.horizon.fetch_single_runs for URLs, file layout, and expected-gap markers.
Only missing runs are requested. Writes nothing outside --store.

Pacing: stays under 550 calls a minute and 4,500 an hour (Open-Meteo free limits:
600/min, 5,000/h, 10,000/day per address), using wxc.openmeteo's clock, pause and
per-call pacing. Stops immediately on a rate-limit refusal and reports what is left.
"""
from __future__ import annotations

import argparse
from collections import deque
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import horizon as hz  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc.refresh import api_id, refusal_logger  # noqa: E402
from wxc.score import issue_date_now, long_days  # noqa: E402

DEFAULT_STORE = ROOT / "data" / "store"
MAX_PER_MINUTE = 550
MAX_PER_HOUR = 4500
SINGLE_RUN_COST = 1.0  # 2 variables over 16 days: max(1, 2/10 * 16/14) = 1.0 (docs/HOSTING.md)


def load_config() -> tuple[list[dict], dict]:
    places = json.loads((ROOT / "config" / "places.json").read_text())["places"]
    cfg = json.loads((ROOT / "config" / "sources.json").read_text())
    return places, cfg


def select_places(all_places: list[dict], requested: str | None) -> list[dict]:
    by_id = {p["id"]: p for p in all_places}
    if not requested:
        return [p for p in all_places
                if p.get("status") == "catalogue" and p.get("truth") and not p.get("town_blend")]
    out = []
    seen = set()
    for raw in requested.split(","):
        pid = raw.strip()
        if not pid or pid in seen:
            continue
        if pid not in by_id:
            raise ValueError(f"unknown place id: {pid}")
        seen.add(pid)
        out.append(by_id[pid])
    if not out:
        raise ValueError("no places specified")
    return out


def _is_saved(store: Path, place_id: str, model: str, day: dt.date) -> bool:
    path = hz.single_run_path(store, place_id, model, day)
    return path.exists() or path.with_suffix(".missing").exists()


def count_state(store: Path, place_id: str, models: list[str], days: list[dt.date]) -> tuple[int, int]:
    """Return (already_there, missing) for one place."""
    already = sum(1 for m in models for d in days if _is_saved(store, place_id, m, d))
    total = len(models) * len(days)
    return already, total - already


class Pacer:
    """Rate limiter staying under max_per_minute and max_per_hour via wxc.openmeteo hooks."""

    def __init__(self, max_per_minute: int = MAX_PER_MINUTE, max_per_hour: int = MAX_PER_HOUR,
                 clock=None, pause=None):
        self.max_per_minute = max_per_minute
        self.max_per_hour = max_per_hour
        self._clock = clock
        self._pause = pause
        self.min_gap_s = max(om.MIN_GAP_S, 60.0 / max_per_minute, 3600.0 / max_per_hour + 0.01)
        self._minute: deque[float] = deque()
        self._hour: deque[float] = deque()
        self._last: float | None = None

    def _now(self) -> float:
        return (self._clock or om.clock)()

    def _sleep(self, seconds: float) -> None:
        if seconds > 0:
            (self._pause or om.pause)(seconds)

    def wait(self) -> None:
        now = self._now()
        while self._minute and now - self._minute[0] >= 60.0:
            self._minute.popleft()
        while self._hour and now - self._hour[0] >= 3600.0:
            self._hour.popleft()

        delay = 0.0
        if self._last is not None:
            delay = max(delay, self._last + self.min_gap_s - now)
        if len(self._minute) >= self.max_per_minute:
            delay = max(delay, self._minute[0] + 60.0 - now)
        if len(self._hour) >= self.max_per_hour:
            delay = max(delay, self._hour[0] + 3600.0 - now)

        if delay > 0:
            self._sleep(delay)
            now = self._now()
            while self._minute and now - self._minute[0] >= 60.0:
                self._minute.popleft()
            while self._hour and now - self._hour[0] >= 3600.0:
                self._hour.popleft()

        self._last = now
        self._minute.append(now)
        self._hour.append(now)


def backfill(places: list[dict], cfg: dict, store: Path, issue: dt.date, *,
             max_calls: int | None = None, dry_run: bool = False,
             get=om.get_json, pacer: Pacer | None = None, echo=print) -> dict:
    """Backfill missing Single Runs for `places` into `store`. Writes nothing outside `store`."""
    days = long_days(issue)
    models = list(cfg["deterministic_pool"])
    api_ids = {m: api_id(cfg, m) for m in models}

    echo(f"Issue date: {issue.isoformat()} ({len(days)} days, {len(models)} models, "
         f"{len(days) * len(models)} runs/place)")

    initial = {p["id"]: count_state(store, p["id"], models, days) for p in places}
    if dry_run:
        tot_missing = tot_already = 0
        summary = {}
        for p in places:
            pid = p["id"]
            already, missing = initial[pid]
            cost = missing * SINGLE_RUN_COST
            tot_missing += missing
            tot_already += already
            summary[pid] = {"saved": 0, "already": already, "left": missing, "weighted_cost": cost}
            echo(f"  {pid}: missing {missing} (weighted cost {cost:.1f}), "
                 f"already there {already}, saved 0, left {missing}")
        echo(f"Total: {len(places)} places, missing {tot_missing} "
             f"(weighted cost {tot_missing * SINGLE_RUN_COST:.1f}), "
             f"already there {tot_already}, saved 0, left {tot_missing}")
        echo("Open-Meteo: no counted calls (dry run)")
        return {"dry_run": True, "calls": 0, "stopped": None, "places": summary}

    pacer = pacer or Pacer()
    calls_made = 0
    saved_by_place = {p["id"]: 0 for p in places}
    stopped: str | None = None

    def paced_get(url: str, **kw):
        nonlocal calls_made
        pacer.wait()
        calls_made += 1
        return get(url, **kw)

    for p in places:
        if stopped is not None:
            break
        pid = p["id"]
        already, missing = initial[pid]
        if missing == 0:
            continue
        log = refusal_logger(store, pid, echo=echo)
        for m in models:
            if stopped is not None:
                break
            for d in days:
                if _is_saved(store, pid, m, d):
                    continue
                if max_calls is not None and calls_made >= max_calls:
                    stopped = "max_calls"
                    break
                got = hz.fetch_single_runs(
                    p, [m], [d], store,
                    get=paced_get, log=log, sleep=lambda _: None,
                    echo=lambda *a: None, api_ids=api_ids,
                )
                saved_by_place[pid] += got["fetched"]
                if any(x.get("why") == "limit" for x in got.get("lost", [])):
                    stopped = "limit"
                    echo(f"Stopped on Open-Meteo rate-limit refusal ({pid} {m} {d.isoformat()}).")
                    break

    if stopped == "max_calls":
        echo(f"Stopped after reaching --max-calls {max_calls}.")

    summary = {}
    tot_saved = tot_already = tot_left = 0
    echo("Summary:")
    for p in places:
        pid = p["id"]
        already = initial[pid][0]
        saved = saved_by_place[pid]
        _, left = count_state(store, pid, models, days)
        tot_saved += saved
        tot_already += already
        tot_left += left
        summary[pid] = {"saved": saved, "already": already, "left": left}
        echo(f"  {pid}: saved {saved}, already there {already}, left {left}")
    echo(f"Total: saved {tot_saved}, already there {tot_already}, left {tot_left} (calls made: {calls_made})")
    echo(om.usage_summary())
    return {"dry_run": False, "calls": calls_made, "stopped": stopped, "places": summary}


def main(argv=None, *, get=om.get_json) -> int:
    ap = argparse.ArgumentParser(description="Paced Single Runs backfill into a data branch checkout.")
    ap.add_argument("--store", type=Path, default=DEFAULT_STORE,
                    help="path to checkout of the data branch (default: data/store)")
    ap.add_argument("--places", help="comma-separated place ids (default: scored catalogue truth places)")
    ap.add_argument("--max-calls", type=int, default=None,
                    help="stop cleanly after this many counted calls")
    ap.add_argument("--dry-run", action="store_true",
                    help="print missing runs and weighted cost per place without making calls")
    ap.add_argument("--issue", type=dt.date.fromisoformat, default=None,
                    help="issue date YYYY-MM-DD (default: today's climate issue date)")
    args = ap.parse_args(argv)
    if args.max_calls is not None and args.max_calls < 0:
        ap.error("--max-calls must be 0 or greater")

    all_places, cfg = load_config()
    try:
        places = select_places(all_places, args.places)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    issue = args.issue or issue_date_now()
    res = backfill(places, cfg, args.store, issue, max_calls=args.max_calls,
                   dry_run=args.dry_run, get=get)
    return 2 if res["stopped"] == "limit" else 0


if __name__ == "__main__":
    sys.exit(main())
