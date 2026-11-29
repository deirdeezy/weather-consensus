"""Read private CYXT IEM METAR sky groups for aggregate satellite validation."""

import argparse
import csv
import datetime as dt
import os
import subprocess
import tempfile
import urllib.parse
from pathlib import Path

# MANOBS summation amounts in eighths. BKN spans the 70% class boundary.
OKTAS = {"CLR": 0, "SKC": 0, "FEW": 1.5, "SCT": 3.5, "BKN": 6, "OVC": 8}
URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"


def sky_amount(groups):
    fields = {field.strip() for field in groups} - {"M", ""}
    if not fields or not fields.issubset(OKTAS):
        return None
    top = max(fields, key=OKTAS.__getitem__)
    return 100 * OKTAS[top] / 8, top != "BKN"


def reference(directory):
    out = {}
    for path in sorted(directory.glob("*.csv")):
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["station"] != "CYXT":
                    raise ValueError("Input contains a station other than the comparison site")
                t = dt.datetime.strptime(row["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.UTC)
                if t.minute:
                    continue
                obs = sky_amount(row[f"skyc{i}"] for i in range(1, 5))
                if obs is None:
                    continue
                if t in out and out[t] != obs:
                    raise ValueError("Conflicting reports for one hour")
                out[t] = obs
    return out


def download(directory, start, stop):
    if stop <= start:
        raise ValueError("Stop date is exclusive and must follow start")
    directory.mkdir(parents=True, exist_ok=True)
    while start < stop:
        end = min(stop, dt.date(start.year + 1, 1, 1))
        params = {"station": "CYXT", "data": [f"skyc{i}" for i in range(1, 5)],
                  "year1": start.year, "month1": start.month, "day1": start.day,
                  "year2": end.year, "month2": end.month, "day2": end.day,
                  "tz": "Etc/UTC", "format": "onlycomma", "latlon": "no", "elev": "no",
                  "missing": "M", "trace": "T", "direct": "no", "report_type": "3"}
        target = directory / f"{start}_{end}.csv"
        if not target.exists():
            url = URL + "?" + urllib.parse.urlencode(params, doseq=True)
            data = subprocess.check_output(["curl", "-q", "-fsSL", "--retry", "3", "--retry-all-errors",
                                            "--connect-timeout", "10", "--max-time", "90", url])
            if not data.startswith(b"station,valid,skyc1,skyc2,skyc3,skyc4") or len(data.splitlines()) < 2:
                raise ValueError("Missing station data")
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
                tmp.write(data)
            os.replace(tmp.name, target)
        start = end


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=dt.date.fromisoformat, required=True)
    parser.add_argument("--stop", type=dt.date.fromisoformat, required=True, help="Exclusive UTC date")
    args = parser.parse_args()
    cache = Path(__file__).resolve().parents[3] / "data/cache/private-airport"
    download(cache, args.start, args.stop)
    print(f"{len(reference(cache))} usable on-hour sky estimates in the private cache")
