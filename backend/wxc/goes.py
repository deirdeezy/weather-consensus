"""GOES-18 ABI S3 range-read helpers (moved from sky_backtest.py / sky_models.py)."""
from __future__ import annotations

import datetime as dt
import re
import time
import urllib.request

from . import sky

BUCKET = "https://noaa-goes18.s3.amazonaws.com"
UA = "weather-consensus-research (public repo; sky backtest)"
RADII_KM = (5, 10, 20)
RADIUS_KM = 10
DSR_RADIUS_KM = 5


class RangeFile:
    """Read-only file over HTTP range requests with a block cache, enough for h5py."""

    BLOCK = 64 * 1024  # measured: about 0.6 MB and 3 s a scan (512 KB blocks: 3.1 MB)

    def __init__(self, url: str, size: int):
        self.url, self.size, self.pos, self.cache = url, size, 0, {}

    def _block(self, i):
        if i not in self.cache:
            a = i * self.BLOCK
            b = min(self.size, a + self.BLOCK) - 1
            req = urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{b}", "User-Agent": UA})
            for k in range(5):
                try:
                    with urllib.request.urlopen(req, timeout=60) as r:
                        self.cache[i] = r.read()
                    break
                except Exception:
                    if k == 4:
                        raise
                    time.sleep(2 + 2 * k)
        return self.cache[i]

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        out = bytearray()
        while n > 0:
            i, off = divmod(self.pos, self.BLOCK)
            chunk = self._block(i)[off:off + n]
            out += chunk
            self.pos += len(chunk)
            n -= len(chunk)
        return bytes(out)

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def seek(self, pos, whence=0):
        self.pos = pos if whence == 0 else self.pos + pos if whence == 1 else self.size + pos
        return self.pos

    def tell(self):
        return self.pos

    def seekable(self):
        return True

    def readable(self):
        return True


def list_scan(day: dt.date, hour: int, product: str = "ABI-L2-ACMF") -> tuple[str, int] | None:
    doy = day.timetuple().tm_yday
    prefix = f"{product}/{day.year}/{doy:03d}/{hour:02d}/"
    url = f"{BUCKET}/?list-type=2&prefix={prefix}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for k in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode()
            break
        except Exception:
            if k == 4:
                raise
            time.sleep(2 + 2 * k)
    keys = re.findall(r"<Key>(.*?)</Key>.*?<Size>(\d+)</Size>", text)
    if not keys:
        return None
    tag = f"_s{day.year}{doy:03d}{hour:02d}00"
    first = [k for k in keys if tag in k[0]] or sorted(keys)
    return first[0][0], int(first[0][1])


_grid: dict = {}  # per process


def point_pixels(h5, pts):
    """Rows and columns within each radius of each point (the fixed grid never changes)."""
    if not _grid:
        proj = h5["goes_imager_projection"].attrs
        lon0 = float(proj["longitude_of_projection_origin"][0])
        H = float(proj["perspective_point_height"][0])
        r_eq = float(proj["semi_major_axis"][0])
        r_pol = float(proj["semi_minor_axis"][0])
        xs, ys = h5["x"], h5["y"]
        xsf, xof = float(xs.attrs["scale_factor"][0]), float(xs.attrs["add_offset"][0])
        ysf, yof = float(ys.attrs["scale_factor"][0]), float(ys.attrs["add_offset"][0])
        for p in pts:
            x, y = sky.fixed_grid(p["lat"], p["lon"], lon0, H, r_eq, r_pol)
            c0, r0 = round((x - xof) / xsf), round((y - yof) / ysf)
            cells = {r: [] for r in RADII_KM}
            for dr in range(-15, 16):
                for dc in range(-15, 16):
                    ll = sky.grid_latlon((c0 + dc) * xsf + xof, (r0 + dr) * ysf + yof, lon0, H, r_eq, r_pol)
                    if ll is None:
                        continue
                    km = sky.km_between(p["lat"], p["lon"], *ll)
                    for rad in RADII_KM:
                        if km <= rad:
                            cells[rad].append((r0 + dr, c0 + dc))
            _grid[p["id"]] = cells
        rows = [rc[0] for cells in _grid.values() for rc in cells[max(RADII_KM)]]
        cols = [rc[1] for cells in _grid.values() for rc in cells[max(RADII_KM)]]
        _grid["_box"] = (min(rows), max(rows) + 1, min(cols), max(cols) + 1)
    return _grid


def read_hour(day: dt.date, hour: int, pts, need_acm: bool = True) -> dict:
    import h5py  # research extra

    rec = {"time": f"{day.isoformat()}T{hour:02d}:00"}
    for product, var in (("ABI-L2-ACMF", "ACM"), ("ABI-L2-DSRF", "DSR")):
        if var == "ACM" and not need_acm:
            continue
        found = list_scan(day, hour, product)
        if found is None:
            rec[f"{var}_missing"] = True
            continue
        key, size = found
        with h5py.File(RangeFile(f"{BUCKET}/{key}", size), "r") as h5:
            if h5[var].shape != (5424, 5424):
                # Before about April 2024 DSRF was on a coarse (326 x 326) latitude-longitude grid:
                # skipped (radiation is a 2026 check only).
                rec[f"{var}_old_grid"] = True
                continue
            grid = point_pixels(h5, pts)
            r0, r1, c0, c1 = grid["_box"]
            arr = h5[var][r0:r1, c0:c1]
            scale = float(h5[var].attrs.get("scale_factor", [1.0])[0])
            off = float(h5[var].attrs.get("add_offset", [0.0])[0])
            fill = int(h5[var].attrs.get("_FillValue", [65535])[0])
        out = {}
        for p in pts:
            if var == "ACM":
                cells = grid[p["id"]][RADIUS_KM]
                pct, n = sky.mask_fraction([arr[r - r0, c - c0] for r, c in cells])
                out[p["id"]] = {"pct": None if pct is None else round(pct, 1), "n": n, "of": len(cells)}
            else:
                cells = grid[p["id"]][DSR_RADIUS_KM]
                vals = [int(arr[r - r0, c - c0]) for r, c in cells]
                vals = [v * scale + off for v in vals if v != fill]
                out[p["id"]] = {"wm2": round(sum(vals) / len(vals), 1) if vals else None, "n": len(vals)}
        rec[var] = out
    return rec
