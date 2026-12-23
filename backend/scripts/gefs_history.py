"""Past NOAA GEFS ensemble forecasts (31 runs): the average and the spread of each day's temperature
extremes and precipitation, for testing Certainty on shaky days and storm amounts.

    WXC_HISTORY=<folder> uv run --with eccodes python backend/scripts/gefs_history.py [first] [last]

Open-Meteo keeps no long ensemble history; NOAA does, free and with no account
(https://registry.opendata.aws/noaa-gefs/). One 00 UTC run a day, 6-hour steps to 7 days, 0.5 degree
grid. Only the needed fields are read (byte ranges from the .idx file) and only North America is kept,
in <folder>/gefs/<yyyymmdd>.npz. Resumable: a day already saved is skipped. Newest first.
"""
import datetime as dt
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import eccodes as ec
import numpy as np

BASE = "https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d}/00/atmos/pgrb2ap5/{s}.t00z.pgrb2a.0p50.f{h:03d}"
STEPS = range(6, 181, 6)
WANT = {"TMAX:2 m above ground": "tmax", "TMIN:2 m above ground": "tmin", "APCP:surface": "pcp"}
LAT, LON = np.arange(70, 19.9, -0.5), np.arange(190, 310.1, 0.5)  # north to south, degrees east
OUT = Path(os.environ["WXC_HISTORY"]) / "gefs"


def get(url, span=None):
    for wait in (2, 10, 30, 120, None):
        try:
            head = {"Range": f"bytes={span[0]}-{span[1]}"} if span else {}
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or wait is None:
                raise
        except OSError:
            if wait is None:
                raise
        time.sleep(wait)


def crop(message):
    g = ec.codes_new_from_message(message)
    try:
        shape = ec.codes_get(g, "Nj"), ec.codes_get(g, "Ni")
        first = ec.codes_get(g, "latitudeOfFirstGridPointInDegrees"), ec.codes_get(g, "longitudeOfFirstGridPointInDegrees")
        if shape != (361, 720) or first != (90.0, 0.0):
            raise ValueError(f"unexpected grid {shape} {first}")
        x = ec.codes_get_values(g).reshape(shape)
    finally:
        ec.codes_release(g)
    return x[40:141, 380:621].astype("float32")  # 70 to 20 N, 190 to 310 E


def step(job):
    day, stat, hour = job
    url, out = BASE.format(d=day, s=stat, h=hour), {}
    rows = [r.split(":") for r in get(url + ".idx").decode().splitlines()]
    for i, r in enumerate(rows):
        name = WANT.get(f"{r[3]}:{r[4]}")
        if name and i + 1 < len(rows):
            out[name] = crop(get(url, (int(r[1]), int(rows[i + 1][1]) - 1)))
        elif name:
            out[name] = crop(get(url, (int(r[1]), "")))
    if set(out) != set(WANT.values()):
        raise ValueError(f"{url}: only {sorted(out)}")
    return out


def main(argv):
    first = dt.date.fromisoformat(argv[0]) if argv else dt.date(2024, 9, 1)
    last = dt.date.fromisoformat(argv[1]) if len(argv) > 1 else dt.date(2026, 12, 22)
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        while last >= first:
            day, last = last.strftime("%Y%m%d"), last - dt.timedelta(days=1)
            path, begun = OUT / f"{day}.npz", time.monotonic()
            if path.exists():
                continue
            jobs = [(day, s, h) for s in ("geavg", "gespr") for h in STEPS]
            try:
                got = list(pool.map(step, jobs))
            except Exception as e:  # noqa: BLE001 - one missing day must not stop the rest; a rerun tries it again
                print(day, "skipped:", str(e)[:120], flush=True)
                continue
            n = len(STEPS)
            data = {f"{v}_{k}": np.stack([g[v] for g in part]).astype("float32")
                    for k, part in (("mean", got[:n]), ("spread", got[n:])) for v in WANT.values()}
            part = path.with_suffix(".part.npz")
            np.savez_compressed(part, lat=LAT, lon=LON, hours=np.array(STEPS), **{k: np.round(v, 2) for k, v in data.items()})
            part.replace(path)
            print(day, f"{path.stat().st_size / 1e6:.1f} MB {time.monotonic() - begun:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
