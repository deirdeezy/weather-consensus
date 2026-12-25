"""Saves NOAA's National Blend of Models station bulletins (NBE: daily highs, lows, rain, days 1 to 8), for the
scoreboard in docs/ALGORITHM.md. Whole bulletins, gzipped, about 9,000 stations in the US and Canada.

  uv run python backend/scripts/nbm_archive.py --out <folder> --start 2024-09-01 [--end 2026-12-24] [--hours 12 19]
Source: https://registry.opendata.aws/noaa-nbm/ (NOAA, public domain). A file already saved is never fetched again.
"""
from __future__ import annotations

import argparse
import gzip
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

URL = "https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{day}/{hour:02d}/text/blend_nbetx.t{hour:02d}z"


def fetch(url: str) -> bytes | None:
    """The file, None when NOAA does not have it. Raises after three failed tries."""
    for turn in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            error = e
        except OSError as e:
            error = e
        time.sleep(5 * (turn + 1))
    raise error


def save(out: Path, day: date, hour: int, get=fetch) -> str:
    path = out / f"{hour:02d}" / f"{day:%Y%m%d}.txt.gz"
    if path.exists():
        return "kept"
    try:
        text = get(URL.format(day=f"{day:%Y%m%d}", hour=hour))
    except OSError:
        return "failed"
    if text is None:
        return "missing"
    if b"NBE GUIDANCE" not in text[:2000]:
        return "failed"
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_bytes(gzip.compress(text, 6))
    part.rename(path)
    return "saved"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, default=date.today())
    ap.add_argument("--hours", type=int, nargs="+", default=[12, 19])
    a = ap.parse_args()
    # newest first: the days that matter most are there early
    jobs = [(a.end - timedelta(n), h) for h in a.hours for n in range((a.end - a.start).days + 1)]
    count: dict[str, int] = {}
    with ThreadPoolExecutor(4) as ex:
        for i, ((day, hour), r) in enumerate(zip(jobs, ex.map(lambda j: save(a.out, *j), jobs)), 1):
            count[r] = count.get(r, 0) + 1
            if r in ("missing", "failed"):
                print(f"{r} {day} {hour:02d}Z", flush=True)
            if i % 50 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} {count}", flush=True)
    raise SystemExit(1 if count.get("failed") else 0)


if __name__ == "__main__":
    main()
