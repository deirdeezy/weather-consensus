"""Offline comparison of airport day boundaries on identical complete dates."""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import noaa


def check(folder, station, year):
    sid = station["ghcn_id"]
    daily = noaa.read_daily((folder / f"{sid}.csv.gz").read_bytes(), sid,
                            f"{year}-01-01", f"{year}-12-31")
    hourly = noaa.read_hourly((folder / f"GHCNh_{sid}_{year}.psv").read_bytes(),
                              sid, year, audit=True)
    utc = hourly.index
    civil = utc.tz_convert(station["timezone"])
    fixed = utc + pd.Timedelta(hours=station["standard_offset_h"])
    # Civil transition dates have a different expected number of reports.
    edges = pd.date_range(str(year), str(year + 1), tz=station["timezone"])
    lengths = pd.Series((edges[1:] - edges[:-1]) / pd.Timedelta(hours=1),
                        index=edges[:-1].date)
    errors = {}
    for label, clock in [("standard", fixed), ("civil", civil), ("UTC", utc)]:
        g = hourly.groupby(clock.date)
        expected = lengths if label == "civil" else lengths * 0 + 24
        for key, series, col in [("high", g.temp.max(), "tmax"),
                                 ("low", g.temp.min(), "tmin"),
                                 ("rain", g.pcp.sum(), "pcp")]:
            n = g["pcp" if col == "pcp" else "temp"].count()
            complete = n.reindex(expected.index).eq(expected)
            errors[key, label] = (series - daily[col]).abs().where(complete)
    for key in ("high", "low", "rain"):
        e = pd.DataFrame({label: v for (k, label), v in errors.items() if k == key}).dropna()
        print(station["icao"], key, len(e), *e.mean().round(4),
              "transitions", *e.index.intersection(lengths[lengths != 24].index))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("year", type=int)
    args = parser.parse_args()
    for station in json.loads((ROOT / "config/us_stations.json").read_text()):
        if station["icao"] in {"KSEA", "KDEN", "KORD", "KBOS", "PANC"}:
            check(args.folder, station, args.year)
