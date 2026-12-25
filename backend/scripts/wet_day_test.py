"""Scores rule M (wet_day.py) once on the days and stations kept back from its builder, as written in
docs/ALGORITHM.md ("Outside look at the day's weather call"). Research only.

  uv run python backend/scripts/wet_day_test.py
"""
import pandas as pd

import wet_day as wd

HIDDEN, SPLIT = ["1018621", "1098941", "1152105"], pd.Timestamp("2026-05-01")
NAMES = {"1064324": "Kitimat", "1068134": "Terrace"}


def main() -> None:
    cache = wd.ROOT / "data" / "cache"
    f, t = pd.read_pickle(cache / "daily_models.pkl"), pd.read_pickle(cache / "daily_truth.pkl")
    d = wd.paired(f, t, "2024-11-01")
    d = d[d.station.isin(HIDDEN) | (d.date >= SPLIT)]
    text = wd.report(d, NAMES)
    parts = {"Kept-back stations, all days": d[d.station.isin(HIDDEN)], "Known stations, from 1 May 2026": d[~d.station.isin(HIDDEN)],
             "Kitimat and Terrace, lead 1": d[d.station.isin(NAMES) & (d.lead == 1)]}
    text += "\n## Parts\n\n" + "\n".join(wd._row(k, wd.marks(x)) for k, x in parts.items()) + "\n"
    out = wd.ROOT / "docs" / "research" / "wet_day"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.md").write_text(
        "# Rule M on kept-back days and stations (run by `backend/scripts/wet_day_test.py`)\n\n"
        f"{len(d):,} station-lead-days: stations {', '.join(HIDDEN)} on every day, the other nine from 1 May 2026.\n\n" + text +
        "\nForecasts: Weather data by Open-Meteo.com (CC BY 4.0). Gauges: Environment and Climate Change Canada.\n")
    print(text[text.index("## Before and after, all stations"):])


if __name__ == "__main__":
    main()
