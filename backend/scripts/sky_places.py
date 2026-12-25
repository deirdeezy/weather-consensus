"""Reads the GOES-18 clear sky mask for every daylit hour at the BC history stations (truth for sky tests at new places).
Range reads of NOAA's open bucket, only the cloud mask. Restart safe.

  uv run --with h5py python backend/scripts/sky_places.py --stations <stations.json> --out <file.jsonl> [--workers 10]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from wxc import goes, sky

SKIP = ("1064324", "1068134")  # Kitimat and Terrace: already used to build the rule
MIN_ELEV = 5


def read(day: dt.date, hour: int, pts: list[dict]) -> dict:
    import h5py

    rec = {"time": f"{day.isoformat()}T{hour:02d}:00"}
    found = goes.list_scan(day, hour, "ABI-L2-ACMF")
    if found is None:
        return rec | {"missing": True}
    with h5py.File(goes.RangeFile(f"{goes.BUCKET}/{found[0]}", found[1]), "r") as h5:
        grid = goes.point_pixels(h5, pts)
        r0, r1, c0, c1 = grid["_box"]
        arr = h5["ACM"][r0:r1, c0:c1]
    out = {}
    for p in pts:
        cells = grid[p["id"]][goes.RADIUS_KM]
        pct, n = sky.mask_fraction([arr[r - r0, c - c0] for r, c in cells])
        out[p["id"]] = {"pct": None if pct is None else round(pct, 1), "n": n, "of": len(cells)}
    return rec | {"ACM": out}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stations", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2024, 11, 1))
    ap.add_argument("--end", type=dt.date.fromisoformat, default=dt.date(2026, 12, 21))
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()
    pts = [p for p in json.loads(a.stations.read_text()) if p["id"] not in SKIP]
    done = {json.loads(x)["time"] for x in a.out.read_text().splitlines()} if a.out.exists() else set()
    todo = []
    for n in range((a.end - a.start).days + 1):
        day = a.end - dt.timedelta(n)
        hours = sorted({h for p in pts for h in sky.daylit_hours(p["lat"], p["lon"], day, MIN_ELEV)})
        todo += [(day, h) for h in hours if f"{day.isoformat()}T{h:02d}:00" not in done]
    print(f"{len(pts)} places, {len(todo)} hours to read", flush=True)
    failed = 0
    with a.out.open("a") as f, cf.ProcessPoolExecutor(a.workers) as ex:
        futs = [ex.submit(read, d, h, pts) for d, h in todo]
        for k, fut in enumerate(cf.as_completed(futs), 1):
            try:
                f.write(json.dumps(fut.result()) + "\n")
                f.flush()
            except Exception as e:  # one bad scan must not stop the rest; a second run retries it
                failed += 1
                print("failed", str(e)[:120], flush=True)
            if k % 250 == 0:
                print(f"{k}/{len(todo)}, failed {failed}", flush=True)
    print(f"done, failed {failed}", flush=True)


if __name__ == "__main__":
    main()
