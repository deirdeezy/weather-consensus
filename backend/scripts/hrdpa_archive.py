"""Save ECCC's HRDPA precipitation analysis before Datamart drops it.

HRDPA (High Resolution Deterministic Precipitation Analysis, 2.5 km) is our
rain-or-dry truth for places with no station (docs/research/BC_TRUTH_SOURCES.md).
Datamart keeps only about 30 days and older files cost money, so this keeps
our own copy. Owner approved a nightly run on the development Mac until the
Mac mini takes over (11 Dec 2026).

What it saves, for every day still on Datamart (final analyses only, not the
preliminary ones):
- 6-hour totals at 00, 06, 12 and 18 UTC
- 24-hour totals at 06 and 12 UTC

Paths and names checked 12 Dec 2026 against
https://eccc-msc.github.io/open-data/msc-data/nwp_hrdpa/readme_hrdpa-datamart_en/
The documented `today/` path returns 404; the dated path works:
  https://dd.weather.gc.ca/{YYYYMMDD}/WXO-DD/model_hrdpa/2.5km/{HH}/
  {YYYYMMDD}T{HH}Z_MSC_HRDPA_{VAR}_Sfc_RLatLon0.0225_PT0H.grib2
No directory listings (ECCC asks automated users not to crawl them): every
file is asked for by exact name, one at a time, with our User-Agent.

Files are kept whole (about 6 MB each, about 36 MB a day) in
data/archive/hrdpa/{YYYYMMDD}/, which Git ignores. A file is written to a
temporary name and renamed when complete, so an interrupted run never leaves
a broken file. Files already saved are skipped, so running it again is cheap.

Usage:
  uv run python backend/scripts/hrdpa_archive.py            # every day still on Datamart (32 days back)
  uv run python backend/scripts/hrdpa_archive.py --days 3
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

BASE = "https://dd.weather.gc.ca"
USER_AGENT = "weather-consensus/0.1 (+https://github.com/deirdeezy/weather-consensus)"
ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "data" / "archive" / "hrdpa"

# (run hour UTC, variable)
FILES: tuple[tuple[str, str], ...] = (
    ("00", "APCP-Accum6h"),
    ("06", "APCP-Accum6h"),
    ("12", "APCP-Accum6h"),
    ("18", "APCP-Accum6h"),
    ("06", "APCP-Accum24h"),
    ("12", "APCP-Accum24h"),
)

# Returns the file's bytes, or None when the server says 404 (not posted yet,
# or already gone). Other failures raise.
Fetch = Callable[[str], "bytes | None"]


def file_name(day: date, hour: str, var: str) -> str:
    return f"{day:%Y%m%d}T{hour}Z_MSC_HRDPA_{var}_Sfc_RLatLon0.0225_PT0H.grib2"


def file_url(day: date, hour: str, var: str) -> str:
    return f"{BASE}/{day:%Y%m%d}/WXO-DD/model_hrdpa/2.5km/{hour}/{file_name(day, hour, var)}"


def http_fetch(url: str) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def days_to_check(today: date, days: int) -> list[date]:
    """Oldest first, so the files closest to expiring are saved first."""
    return [today - timedelta(days=n) for n in range(days - 1, -1, -1)]


def archive(
    today: date,
    days: int = 30,
    root: Path = ARCHIVE,
    fetch: Fetch = http_fetch,
    pause: float = 0.5,
    retries: int = 1,
) -> dict[str, int]:
    counts = {"saved": 0, "already": 0, "missing": 0, "failed": 0}
    for day in days_to_check(today, days):
        folder = root / f"{day:%Y%m%d}"
        for hour, var in FILES:
            target = folder / file_name(day, hour, var)
            if target.exists() and target.stat().st_size > 0:
                counts["already"] += 1
                continue
            data: bytes | None = None
            for attempt in range(retries + 1):
                try:
                    data = fetch(file_url(day, hour, var))
                    break
                except (urllib.error.URLError, TimeoutError, OSError) as err:
                    if attempt == retries:
                        print(f"hrdpa_archive: failed {target.name}: {err}", file=sys.stderr)
                        counts["failed"] += 1
                        data = b""
                    else:
                        time.sleep(5)
            if data == b"":
                continue
            if data is None:
                counts["missing"] += 1
                continue
            folder.mkdir(parents=True, exist_ok=True)
            part = target.with_suffix(".part")
            part.write_bytes(data)
            part.rename(target)
            counts["saved"] += 1
            if pause:
                time.sleep(pause)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=32, help="how many days back to check (Datamart keeps about 30; 32 catches the oldest)")
    args = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date()
    counts = archive(today, days=args.days)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    print(
        f"{stamp} hrdpa_archive: saved {counts['saved']}, already had {counts['already']}, "
        f"not posted {counts['missing']}, failed {counts['failed']}"
    )
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
