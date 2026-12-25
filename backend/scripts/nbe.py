"""Reads NOAA's National Blend of Models station bulletins (NBE) as saved by nbm_archive.py. Fast and strict: a bulletin
that does not look exactly as described here raises BulletinError, it is never half read.

  uv run python backend/scripts/nbe.py --archive <folder> --stations CYXT=-6 [KSEA=-8 ...] [--hours 0 12 18] --out nbe.csv

Files: <folder>/<HH>/<YYYYMMDD>.txt.gz (the archive) or <folder>/<YYYYMMDD>_<HH>.txt.gz (the sample).
Format: https://vlab.noaa.gov/web/mdl/nbm-textcard-v5.0 and https://vlab.noaa.gov/web/mdl/nbm-textcard-v4.3
- Columns are 12 hours apart, valid at 00 or 12 UTC; either can come first. CLIMO at the end is climatology, not a forecast.
- TXN: the high (12 to 06 UTC) stands under 00 UTC of the following day, the low (00 to 18 UTC) under 12 UTC.
  Guam stations have the high under 12 UTC and the low under 00 UTC.
- P12, Q12: the 12 hours ending at the column; Q24: the 24 hours ending at the column. -99 is missing, and a row that is
  missing for every column is not printed. 998 means 998 or more, -98 means -98 or less.
- Since NBM v5 the version is gone from the header line and spaces at the end of a line are cut.

One output row per bulletin column: station, issued and valid (UTC), day (the climate day, local standard time, of the high or
low in that column), lead (day minus the local standard date of issue), high and low (deg C), p12 (%), q12 and q24 (mm).
A column has a high or a low, never both. The rain belongs to the hours before `valid`, not to `day`.
"""
from __future__ import annotations

import argparse
import gzip
import re
import zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta
from functools import lru_cache, partial
from pathlib import Path

import pandas as pd

COLUMNS = ["station", "issued", "valid", "day", "lead", "high", "low", "p12", "q12", "q24"]
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
LIMITS = {"TXN": (-98, 150), "P12": (0, 100), "Q12": (0, 998), "Q24": (0, 998)}
MM = 0.254  # one hundredth of an inch
HEADER = re.compile(rb"^ (\S+) +NBM +(?:V\d+\.\d+ +)?NBE GUIDANCE +(\d{1,2})/(\d{1,2})/(\d{4}) +(\d\d)00 UTC *\r?$", re.M)
NAME = re.compile(r"(?:(?P<h1>\d\d)/(?P<d1>\d{8})|(?P<d2>\d{8})_(?P<h2>\d\d))\.txt\.gz$")


class BulletinError(ValueError):
    """The file is damaged or not in the known format."""


@lru_cache(maxsize=64)
def layout(issued: datetime, dates: str, utc: str, fhr: str) -> tuple:
    """(start, end, valid time) of every forecast column, from the three lines under the header, all checked."""
    if not (utc.startswith(" UTC") and fhr.startswith(" FHR")):
        raise BulletinError("no UTC and FHR lines under the header")
    hours, ahead = list(re.finditer(r"\d+", utc)), list(re.finditer(r"\d+", fhr[4:]))
    if not ahead or [m.end() for m in hours] != [m.end() + 4 for m in ahead]:
        raise BulletinError("the UTC and FHR columns do not line up")
    out, start = [], 4
    for h, a in zip(hours, ahead):
        valid = issued + timedelta(hours=int(a[0]))
        if valid.hour != int(h[0]) or valid.hour not in (0, 12) or (out and valid - out[-1][2] != timedelta(hours=12)):
            raise BulletinError(f"UTC {h[0]} does not fit forecast hour {a[0]}")
        out.append((start + (utc[start] == "|"), h.end(), valid))
        start = h.end()
    said = re.findall(r"([A-Z]{3})(?: (\d\d))?(?![A-Z])", dates.replace("CLIMO", ""))
    days = sorted({v.date() for *_, v in out})
    if len(said) != len(days) or any(w != WEEKDAYS[d.weekday()] or n and int(n) != d.day for (w, n), d in zip(said, days)):
        raise BulletinError(f"the dates line does not fit the forecast hours: {dates.strip()}")
    return tuple(out)


def climate_day(valid: datetime, offset: float, guam: bool = False) -> tuple[str, date]:
    """Is a TXN value valid at this column a high or a low, and of which local standard day? offset: hours from UTC."""
    if guam:
        return ("high" if valid.hour == 12 else "low"), (valid + timedelta(hours=offset)).date()
    if not -12 <= offset <= -2:
        raise BulletinError(f"UTC{offset:+g}: the text card gives no window for this time zone")
    # both windows hold 18 UTC, which is on the right local date everywhere from UTC-12 to UTC-2
    kind, middle = ("high", valid - timedelta(hours=6)) if valid.hour == 0 else ("low", valid + timedelta(hours=6))
    return kind, (middle + timedelta(hours=offset)).date()


@lru_cache(maxsize=1024)
def _days(columns: tuple, issued: datetime, offset: float, guam: bool) -> tuple:
    made = (issued + timedelta(hours=offset)).date()
    return tuple((k, d, (d - made).days) for k, d in (climate_day(v, offset, guam) for *_, v in columns))


def _values(line: str, columns: tuple) -> list[float | None]:
    """The row's numbers by position. None: missing (-99) or, for Q24 only, a column that has none."""
    key, (low, high), out, end = line[1:4], LIMITS[line[1:4]], [], 4
    for start, stop, _ in columns:
        text = line[start:stop]  # the number ends where the header's hour ends
        if line[end:start].strip(" |") or not (re.fullmatch(r" *-?\d+", text) or key == "Q24" and not text.strip()):
            raise BulletinError(f"{key}: cannot read {line[end:stop]!r}")
        n = int(text) if text.strip() else -99
        if n != -99 and not low <= n <= high:
            raise BulletinError(f"{key}: {n} is outside {low} to {high}")
        out.append(None if n == -99 else n)
        end = stop
    if "|" in line[end:]:
        raise BulletinError(f"{key}: more columns than the header")
    return out


def _block(name: str, issued: datetime, text: str, offset: float) -> list[tuple]:
    lines = text.splitlines()
    if len(lines) < 5 or lines[-1].strip():
        raise BulletinError("cut off")
    columns = layout(issued, *lines[1:4])
    rows: dict[str, list] = {}
    for line in lines[4:]:
        if line[1:4] in LIMITS:
            if line[1:4] in rows:
                raise BulletinError(f"two {line[1:4]} rows")
            rows[line[1:4]] = _values(line, columns)
    none = [None] * len(columns)
    t, p, q, q24 = (rows.get(k, none) for k in LIMITS)
    out = []
    for i, ((*_, valid), (kind, day, lead)) in enumerate(zip(columns, _days(columns, issued, offset, name.startswith("PG")))):
        c = None if t[i] is None else (t[i] - 32) / 1.8
        out.append((name, issued, valid, day, lead, c if kind == "high" else None, c if kind == "low" else None, p[i],
                    None if q[i] is None else q[i] * MM, None if q24[i] is None else q24[i] * MM))
    return out


def parse(data: bytes, stations: dict[str, float]) -> tuple[datetime, list[tuple]]:
    """Issue time and rows (COLUMNS) of the wanted stations. stations: bulletin name -> hours from UTC of the clock that sets
    its climate day (standard time all year; -6 for ECCC stations). A station that is not in the bulletin has no rows."""
    heads = list(HEADER.finditer(data))
    if not heads or len(heads) != data.count(b" GUIDANCE "):
        raise BulletinError(f"{data.count(b' GUIDANCE ')} header lines, {len(heads)} of them readable as NBE")
    when = {m.groups()[1:] for m in heads}
    if len(when) != 1:
        raise BulletinError("more than one issue time")
    # A whole file ends with a line of spaces, or since version 5 (5 May 2026) with one bare empty line, found nowhere else in it.
    if data[data.rstrip(b"\r\n").rfind(b"\n") + 1:].strip() and not data.replace(b"\r", b"").endswith(b"\n\n"):
        raise BulletinError("cut off")
    month, day, year, hour = map(int, when.pop())
    try:
        issued = datetime(year, month, day, hour)
    except ValueError as e:
        raise BulletinError(str(e)) from None
    out, seen = [], set()
    for m, after in zip(heads, [m.start() for m in heads[1:]] + [len(data)]):
        name = m[1].decode("ascii", "replace")
        if name in stations:
            if name in seen:
                raise BulletinError(f"{name} is there twice")
            seen.add(name)
            try:
                out += _block(name, issued, data[m.start():after].decode("ascii"), stations[name])
            except (BulletinError, UnicodeDecodeError) as e:
                raise BulletinError(f"{name}: {e}") from None
    return issued, out


def file_time(path: Path) -> datetime | None:
    """The issue time in a file's name; None for a file that is not a bulletin."""
    m = NAME.search(path.as_posix())
    return datetime.strptime((m["d1"] or m["d2"]) + (m["h1"] or m["h2"]), "%Y%m%d%H") if m else None


def read(path: Path, stations: dict[str, float]) -> list[tuple]:
    try:
        issued, rows = parse(gzip.decompress(path.read_bytes()), stations)
    except (EOFError, OSError, zlib.error) as e:
        raise BulletinError(f"{path.name}: not a whole gzip file ({e})") from None
    except BulletinError as e:
        raise BulletinError(f"{path.name}: {e}") from None
    if file_time(path) not in (None, issued):
        raise BulletinError(f"{path.name}: the bulletin inside is of {issued:%Y-%m-%d %H} UTC")
    return rows


def _try(path: Path, stations: dict[str, float]) -> tuple[list[tuple], str]:
    try:
        return read(path, stations), ""
    except BulletinError as e:
        return [], str(e)


def read_archive(folder: Path, stations: dict[str, float], hours=(0, 12, 18), start: date | None = None,
                 end: date | None = None, workers: int | None = None) -> tuple[pd.DataFrame, dict[datetime, str]]:
    """Every saved bulletin of these issue hours: the rows, and per issue time "" or why the file was refused."""
    files: dict[datetime, Path] = {}
    for path in sorted(folder.rglob("*.txt.gz")):
        t = file_time(path)
        if t and t.hour in hours and (start is None or t.date() >= start) and (end is None or t.date() <= end):
            if t in files:
                raise BulletinError(f"{t:%Y-%m-%d %H} UTC is saved twice: {files[t].name}, {path.name}")
            files[t] = path
    if len(files) < 20:  # not worth starting processes
        got = [_try(p, stations) for p in files.values()]
    else:
        with ProcessPoolExecutor(workers) as ex:
            got = list(ex.map(partial(_try, stations=stations), files.values(), chunksize=8))
    d = pd.DataFrame([r for rows, _ in got for r in rows], columns=COLUMNS)
    d = d.astype({c: float for c in COLUMNS[5:]} | {"lead": int, "station": str})
    for c in ("issued", "valid", "day"):
        d[c] = pd.to_datetime(d[c]).astype("datetime64[ns]")
    return d, {t: error for t, (_, error) in zip(files, got)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--stations", nargs="+", required=True, help="NAME=hours from UTC, standard time (ECCC climate day: -6)")
    ap.add_argument("--hours", type=int, nargs="+", default=[0, 12, 18])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    d, files = read_archive(a.archive, {n: float(h) for n, h in (s.split("=") for s in a.stations)}, a.hours)
    d.to_csv(a.out, index=False, float_format="%.3f")
    bad = [e for e in files.values() if e]
    print(f"{len(files)} bulletins, {len(bad)} refused, {len(d)} rows, stations {', '.join(d.station.unique()) or 'none'}", *bad, sep="\n")
    raise SystemExit(1 if bad or not files else 0)


if __name__ == "__main__":
    main()
