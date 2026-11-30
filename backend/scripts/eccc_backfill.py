"""Recover earlier ECCC city forecast issues into the forecast log (one-off).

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

Requests: one per distinct issue (no directory listings), DELAY_S apart.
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
DELAY_S = 2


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--git-dir", type=Path, default=ROOT)
    ap.add_argument("--ref", default="origin/data")
    ap.add_argument("--store", type=Path, required=True, help="data branch checkout to write the log into")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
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
