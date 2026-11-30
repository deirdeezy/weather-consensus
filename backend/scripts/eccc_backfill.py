"""Recover earlier ECCC city forecast issues into the forecast log (one-off).

Two modes.

--from-history (the first recovery, 30 Nov 2026):

<place>/eccc_forecast.json on the data branch was rewritten on every new file
from 29 Nov 2026 until the forecast log started (30 Nov 2026), so only its
git history holds the earlier issues, and only as text (the saved file had no
structured values then). For each distinct issue in that history this script
reads the original XML again from the MSC Datamart's dated folders
(https://dd.weather.gc.ca/YYYYMMDD/WXO-DD/citypage_weather/{PROV}/{HH}/, kept
30 days: https://eccc-msc.github.io/open-data/msc-datamart/readme_en/,
checked 30 Nov 2026) and logs it with its structured values and the time we
first read it. If the XML is gone, the text-only version is logged and marked.

Run from the repo root, with the data branch checked out somewhere:
    uv run python backend/scripts/eccc_backfill.py --git-dir . --ref origin/data \
        --store <data branch checkout> [--dry-run]
    uv run python backend/scripts/eccc_backfill.py --datamart --store <data branch checkout> \
        [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--dry-run]

Requests: one per distinct issue (no directory listings), DELAY_S apart.

--datamart (owner decision 30 Nov 2026): every issue still in the MSC
Datamart's dated folders (the last 30 days) for each logged city page. The
dated folders are by day and hour; each hour folder holds every BC city page
file sent in that hour (about one an hour per site, plus one when a forecast
or alert changes). Reading every file would be about 1,440 files and 720
listings; instead the forecast as of the end of an hour (the site's last
English file in that hour folder) is read at ANCHOR_HOURS each day, and
between two reads that differ the change is found by reading hours in
between (first the hour just before the later read, where ECCC's routine
issues land with these anchors, then halves). The issue time only moves
forward, so two equal reads mean no change between them. Limit: two
different issues sent within one hour keep only the later one.
Each new issue is logged with the same rule as live (issue time plus content,
amendments counted); fetched_at is the send time of the file read (at or
after the issue's first file, never before), and "recovered" says so.
Pacing: at least DELAY_S between requests (end of one to start of the next),
ECCC's Retry-After honoured (citypage.get_bytes); after STOP_AFTER_REFUSED
requests in a row that still fail with HTTP 429 or 503 the run stops cleanly
and prints how far it got (everything before is already logged).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import citypage as cp  # noqa: E402

ARCHIVE = "https://dd.weather.gc.ca/{date}/WXO-DD/citypage_weather/{prov}/{hh}/{file}"
ROOT_LISTING = "https://dd.weather.gc.ca/"
DELAY_S = 2
ANCHOR_HOURS = (5, 11, 17, 23)   # ECCC's routine BC issues land late in hours 11, 17 and 23 UTC
LOOK_BACK_HOURS = 3              # an hour with no file for the site: use the newest in the hours before
STOP_AFTER_REFUSED = 2
DATAMART_NOTE = ("MSC Datamart dated folder (backfill 30 Nov 2026); fetched_at is the send time "
                 "of the file read, at or after the issue's first file")


def versions(git_dir: Path, ref: str, path: str) -> list[dict]:
    """Every committed version of one file, oldest first."""
    shas = subprocess.check_output(["git", "-C", str(git_dir), "log", "--reverse", "--format=%H", ref, "--", path],
                                   text=True).split()
    out = []
    for sha in shas:
        try:
            out.append(json.loads(subprocess.check_output(["git", "-C", str(git_dir), "show", f"{sha}:{path}"])))
        except (subprocess.CalledProcessError, ValueError):
            continue
    return out


def distinct_issues(vs: list[dict]) -> list[dict]:
    """First version seen of each issue (issue time plus forecast text)."""
    seen, out = set(), []
    for v in vs:
        key = (v.get("issued_at"), json.dumps([(p.get("name"), p.get("text")) for p in v.get("periods") or []]))
        if v.get("issued_at") and key not in seen:
            seen.add(key)
            out.append(v)
    return out


# --- --datamart -----------------------------------------------------------------

class Stopped(Exception):
    """ECCC kept refusing (HTTP 429 or 503): stop cleanly."""


class Paced:
    """GET with at least DELAY_S between requests, a count, and a clean stop
    after STOP_AFTER_REFUSED requests in a row that still fail with 429/503."""

    def __init__(self, delay=DELAY_S, sleep=time.sleep, clock=time.monotonic, get=None, echo=print):
        self.delay, self.sleep, self.clock, self.echo = delay, sleep, clock, echo
        self.get = get or (lambda url: cp.get_bytes(url, log=self._log))
        self.last_end = None
        self.requests = self.refused_in_a_row = 0
        self.bytes = 0
        self._limited = False

    def _log(self, kind, detail):
        self.echo(f"  {kind}: {detail}")
        if kind == "limit":
            self._limited = True

    def __call__(self, url):
        if self.last_end is not None:
            wait = self.delay - (self.clock() - self.last_end)
            if wait > 0:
                self.sleep(wait)
        self.requests += 1
        self._limited = False
        try:
            body = self.get(url)
        except Exception:
            if self._limited:
                self.refused_in_a_row += 1
                if self.refused_in_a_row >= STOP_AFTER_REFUSED:
                    raise Stopped(f"{self.refused_in_a_row} requests in a row refused (HTTP 429 or 503)")
            raise
        finally:
            self.last_end = self.clock()
        self.refused_in_a_row = 0
        self.bytes += len(body or b"")
        return body


def dated_days(root_listing: str) -> list[str]:
    """YYYYMMDD folders in the Datamart's root listing, oldest first."""
    import re
    return sorted(set(re.findall(r'href="(\d{8})/"', root_listing)))


def changes(state, anchors: list[int]):
    """Hour indexes where the forecast as of the end of the hour differs from
    the hour before, one (anchor, list) per anchor window, oldest first (the first known
    anchor counts as a change). state(h) gives a comparable value or None
    (unknown). The value only moves forward (issue times do), so two equal
    reads mean nothing changed between them. A generator: each window is
    handed over (and logged) before the next is read."""
    def between(i, j, found):
        # state(i) != state(j), i < j: every change in (i, j]
        if j - i == 1:
            found.append(j)
            return
        k = j - 1
        if state(k) is None:
            k = (i + j) // 2
        if state(k) is None:
            found.append(j)   # nothing readable in between: credit the later read
            return
        if state(k) != state(i):
            between(i, k, found)
        if state(k) != state(j):
            between(k, j, found)

    last = None
    for a in anchors:
        if state(a) is None:
            continue
        if last is None:
            yield a, [a]
        else:
            found = []
            if state(last) != state(a):
                between(last, a, found)
            yield a, sorted(set(found))
        last = a


def datamart(args) -> int:
    places = json.loads((ROOT / "config/places.json").read_text())["places"]
    sites = {}
    for place in places:
        cfg = place.get("eccc_city_forecast")
        if cfg:
            sites.setdefault(cfg["site"], cfg)
    get = Paced()
    listings, files = {}, {}

    def listing(day, hh, prov):
        key = (day, hh, prov)
        if key not in listings:
            try:
                page = get(ARCHIVE.format(date=day, prov=prov, hh=f"{hh:02d}", file=""))
            except Stopped:
                raise
            except Exception as e:   # unknown hour: the search reads a neighbour instead
                print(f"  listing {day} {hh:02d}Z not read ({e})")
                page = None
            listings[key] = page.decode("utf-8", "replace") if page else ""
        return listings[key]

    def read(day, hh, cfg):
        names = cp.file_names(listing(day, hh, cfg["province"]), cfg["site"])
        if not names:
            return None
        name = names[-1]
        if name not in files:
            try:
                body = get(ARCHIVE.format(date=day, prov=cfg["province"], hh=f"{hh:02d}", file=name))
            except Stopped:
                raise
            except Exception as e:
                print(f"  {name} not read ({e})")
                body = None
            rec = cp.parse(body) if body else None
            files[name] = rec if rec and rec.get("site") == cfg["site"] and rec.get("issued_at") else None
        return (name, files[name]) if files[name] else None

    days = dated_days((get(ROOT_LISTING) or b"").decode("utf-8", "replace"))
    if args.since:
        days = [d for d in days if d >= args.since.replace("-", "")]
    if args.until:
        days = [d for d in days if d <= args.until.replace("-", "")]
    now = int(time.time())
    hours = [(d, h) for d in days for h in range(24)
             if cp._name_time(f"{d}T{h:02d}0000") is not None and cp._name_time(f"{d}T{h:02d}0000") + 3600 <= now]
    print(f"dated folders {days[0] if days else None} to {days[-1] if days else None}: {len(hours)} hours; "
          f"sites {', '.join(sites)}")
    total = {"sites": {}, "requests": 0, "bytes_downloaded": 0, "stopped": None, "through": None}
    # plus the last hour available, so no change is left after the last anchor
    anchors = sorted({i for i, (d, h) in enumerate(hours) if h in ANCHOR_HOURS} | {len(hours) - 1})
    cache: dict[tuple[str, int], tuple | None] = {}
    try:
        for site, cfg in sites.items():
            def at(i, cfg=cfg, site=site):
                key = (site, i)
                if key not in cache:
                    got = None
                    for back in range(LOOK_BACK_HOURS + 1):
                        if i - back < 0:
                            break
                        d, h = hours[i - back]
                        got = read(d, h, cfg)
                        if got:
                            break
                    cache[key] = got
                return cache[key]

            def state(i):
                got = at(i)
                return None if got is None else (got[1]["issued_at"], cp.forecast_hash(got[1].get("periods") or []))

            t = total["sites"].setdefault(site, {"issues_found": 0, "logged": 0, "already": 0, "bytes": 0})
            if args.dry_run:
                print(f"{site}: dry run, {len(anchors)} anchor hours")
                continue
            # window by window, so a stop leaves everything before it logged
            for a, idx in changes(state, anchors):
                for i in idx:
                    name, rec = at(i)
                    t["issues_found"] += 1
                    n = cp.log_forecast(args.store, rec, name, cp._name_iso(name), recovered=DATAMART_NOTE)
                    t["logged" if n else "already"] += 1
                    t["bytes"] += n
                    print(f"  {site} issued {rec['issued_at']} file {name}: {'logged' if n else 'already logged'}"
                          f" ({n} bytes)", flush=True)
                total["through"] = {**(total["through"] or {}), site: "{}T{:02d}Z".format(*hours[a])}
            print(f"{site}: {t['issues_found']} issues, {t['logged']} logged, {t['already']} already there")
    except Stopped as e:
        total["stopped"] = str(e)
        print(f"STOPPED: {e}. Logged through {total['through']}.")
    total["requests"], total["bytes_downloaded"] = get.requests, get.bytes
    print(json.dumps(total))
    return 0 if total["stopped"] is None else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--git-dir", type=Path, default=ROOT)
    ap.add_argument("--ref", default="origin/data")
    ap.add_argument("--store", type=Path, required=True, help="data branch checkout to write the log into")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--datamart", action="store_true",
                    help="every issue still in the MSC Datamart dated folders (last 30 days)")
    ap.add_argument("--since", help="--datamart: first day, YYYY-MM-DD")
    ap.add_argument("--until", help="--datamart: last day, YYYY-MM-DD")
    args = ap.parse_args()
    if args.datamart:
        return datamart(args)
    places = json.loads((ROOT / "config/places.json").read_text())["places"]
    done_sites = set()
    total = {"issues": 0, "xml": 0, "text_only": 0, "already": 0, "bytes": 0, "requests": 0}
    for place in places:
        cfg = place.get("eccc_city_forecast")
        if not cfg or cfg["site"] in done_sites:
            continue
        vs = versions(args.git_dir, args.ref, f"{place['id']}/{cp.SAVED}")
        if not vs:
            continue
        done_sites.add(cfg["site"])
        issues = distinct_issues(vs)
        print(f"{place['id']} ({cfg['site']}): {len(vs)} saved versions, {len(issues)} distinct issues")
        for v in issues:
            total["issues"] += 1
            name = v.get("file") or ""
            url = ARCHIVE.format(date=name[:8], prov=cfg["province"], hh=name[9:11], file=name)
            rec, how = None, None
            if not args.dry_run:
                total["requests"] += 1
                try:
                    body = cp.get_bytes(url, log=lambda kind, detail: print(f"  {kind}: {detail}"))
                    if body:
                        r = cp.parse(body)
                        if r.get("issued_at") == v["issued_at"] and r.get("site") == cfg["site"]:
                            rec, how = r, "data branch history; XML read again from the MSC Datamart dated folder"
                except Exception as e:
                    print(f"  {name}: not read again ({e})")
                time.sleep(DELAY_S)
            if rec is None:
                rec = {k: v.get(k) for k in ("site", "name", "issued_at", "utc_offset_h", "periods")}
                how = "data branch history, text only (XML no longer available)"
            n = 0 if args.dry_run else cp.log_forecast(args.store, rec, name, v.get("fetched_at"), recovered=how)
            kind = "xml" if how.endswith("folder") else "text_only"
            if not args.dry_run and n == 0:
                total["already"] += 1
            else:
                total[kind] += 1
                total["bytes"] += n
            print(f"  issued {v['issued_at']} (first read {v.get('fetched_at')}): "
                  f"{'already logged' if (n == 0 and not args.dry_run) else kind}, {n} bytes")
    print(json.dumps(total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
