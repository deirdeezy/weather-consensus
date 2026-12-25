"""Squamish and Burnaby: today's tuning against the Terrace town method, judged at the town station, as written in
docs/ALGORITHM.md. Research only; needs data/cache/<place>/ and the BC air archive.

  uv run python backend/scripts/town_test.py <TEMP_MEAN.csv.gz>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend")]
from wxc import consensus as cs, townblend as tb  # noqa: E402
from wxc.daily import hourly_to_daily  # noqa: E402
from wxc.eccc import parse_daily  # noqa: E402

PLACES = {"squamish": ("10476F0", "E304570", "Squamish Elementary"), "burnaby": ("1108446", "E207418", "Burnaby South")}
FIRST, LAST, LEADS = pd.Timestamp("2025-04-15"), pd.Timestamp("2026-12-10"), range(1, 6)
OUT = ROOT / "docs" / "research" / "town_stations"


def drop_spikes(hours: pd.Series, limit: float = 6.0) -> pd.Series:
    """Without single false readings: an hour more than `limit` °C from the median of the three hours either side."""
    s = hours[~hours.index.duplicated()].asfreq("h")
    around = pd.concat([s.shift(k) for k in (-3, -2, -1, 1, 2, 3)], axis=1).median(axis=1)
    return s[~((s - around).abs() > limit)].dropna()


def rows(place: str, cid: str, town: str, air: pd.DataFrame) -> pd.DataFrame:
    a = air[air.EMS_ID == town].dropna(subset=["RAW_VALUE"])
    good = drop_spikes(pd.Series(a.RAW_VALUE.to_numpy(), index=pd.to_datetime(a.DATE_PST)).sort_index())
    keep = set(good.index)
    T = tb.town_series({tb.hour_start_utc(t): v for t, v, d in zip(a.DATE_PST, a.RAW_VALUE, pd.to_datetime(a.DATE_PST)) if d in keep})
    folder = ROOT / "data" / "cache" / place
    A = parse_daily(json.loads((folder / f"daily_{cid}.json").read_text()))
    days = pd.date_range("2024-01-01", LAST).date
    T, A = T.reindex(days), A.reindex(days)
    F = {}
    for f in sorted((folder / "prev").glob("*.json")):
        h = json.loads(f.read_text())["hourly"]
        for lead in LEADS:
            if v := h.get(f"temperature_2m_previous_day{lead}"):
                F[f.stem, lead] = hourly_to_daily(h["time"], v)
    out = []
    for lead in LEADS:
        for var in ("tmax", "tmin"):
            X = pd.DataFrame({m: d[var] for (m, L), d in F.items() if L == lead}).reindex(days)
            now = cs.temperature_consensus(X, A[var], lead, joint=True).consensus
            E = X.sub(A[var], axis=0)
            miss = E - cs._trailing(E, lead, cs.BIAS_DAYS, 10)
            mse = cs._trailing(miss.pow(2), lead, cs.WEIGHT_DAYS, 20)
            new = tb.town_consensus(X, T[var], mse, lead, miss)[0]
            out.append(pd.DataFrame({"lead": lead, "var": var, "now": (now - T[var]), "new": (new - T[var])}, index=pd.to_datetime(days)))
    d = pd.concat(out)
    return d[(d.index >= FIRST) & (d.index <= LAST)].dropna()


def change(d: pd.DataFrame) -> tuple[float, float, float]:
    c = d.new.abs() - d.now.abs()
    g = c.groupby(d.index.to_period("W")).agg(["sum", "size"]).to_numpy()
    s = g[np.random.default_rng(42).integers(0, len(g), (10000, len(g)))].sum(1)
    return c.mean(), *np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])


def main() -> None:
    air = pd.read_csv(sys.argv[1], dtype={"EMS_ID": str}, usecols=["DATE_PST", "EMS_ID", "RAW_VALUE"])
    air["RAW_VALUE"] = pd.to_numeric(air.RAW_VALUE, errors="coerce")
    md = ["# Tuned to the town (run by `backend/scripts/town_test.py`)", "", "Average miss at the town station, °C. False single-hour readings are dropped (docs/ALGORITHM.md, second look for Burnaby)."]
    for place, (cid, town, name) in PLACES.items():
        d = rows(place, cid, town, air)
        table, ok = [], True
        for var, label in (("tmax", "High"), ("tmin", "Low")):
            for lead in ["all", *LEADS]:
                x = d[(d["var"] == var) & (True if lead == "all" else d.lead == lead)]
                m, lo, hi = change(x)
                ok &= hi < 0 if lead == "all" else m <= 0.05
                table.append(f"| {label}, {'days 1 to 5' if lead == 'all' else f'day {lead}'} | {len(x):,} | {x.now.abs().mean():.2f} | {x.now.mean():+.2f} | "
                             f"{x.new.abs().mean():.2f} | {x.new.mean():+.2f} | {m:+.2f} ({lo:+.2f} to {hi:+.2f}) | "
                             f"{100 * (x.now.abs() <= 2).mean():.0f}% | {100 * (x.new.abs() <= 2).mean():.0f}% |")
        md += ["", f"## {place.capitalize()}, at {name}: {'PASS' if ok else 'FAIL'}", "",
               "| | Days | Now | Lean | Town method | Lean | Change | Within 2 °C, now | Town method |", "|---|" + "---:|" * 8, *table]
    md += ["", "Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). Stations: Environment and Climate Change Canada; Province of British "
           "Columbia (Open Government Licence - British Columbia).", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
