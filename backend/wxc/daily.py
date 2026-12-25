"""Hourly model output to daily values on the ECCC climate day.

Tested on Kitimat Forest Ave (scored Jan to Oct 2026): UTC hours are shifted
by -6 h before grouping into days. After the habit fix, offsets -5 and -6
are within 0.02 deg C of each other; -6 gave the best chance-of-precipitation
score (Brier 0.092 vs 0.096) and day 3 high, so it stays. Offsets -1 to -4
were clearly worse for highs. Re-run backend/scripts/backtest.py --align
when adding a new station.
"""
from __future__ import annotations

import pandas as pd

CLIMATE_DAY_OFFSET_H = -6
MIN_HOURS = 22  # a day needs at least 22 of 24 hourly values
SKY = {"cloud": "cloud_cover", "wind": "wind_speed_10m", "rh": "relative_humidity_2m"}  # rule T1's daily means


def hourly_to_daily(times, temp, precip=None, offset_h: int = CLIMATE_DAY_OFFSET_H,
                    min_hours: int = MIN_HOURS, *, hour_ending_rain: bool = False,
                    zone: str | None = None) -> pd.DataFrame:
    """Return a DataFrame indexed by date with tmax, tmin and (optionally) pcp.
    zone: a searched place's time zone, for its own day (wxc.placeday) instead of offset_h."""
    if zone is not None:
        from .placeday import date_at
        offset_h = 0
    df = pd.DataFrame({
        "time": pd.to_datetime(times) + pd.Timedelta(hours=offset_h),
        "t": pd.to_numeric(pd.Series(temp, dtype="object"), errors="coerce"),
    })
    if precip is not None:
        df["p"] = pd.to_numeric(pd.Series(precip, dtype="object"), errors="coerce")
    df["date"] = df["time"].dt.date if zone is None else [date_at(t, zone) for t in df["time"].dt.to_pydatetime()]
    g = df.groupby("date")
    ok = g["t"].count() >= min_hours
    out = pd.DataFrame({"tmax": g["t"].max().where(ok), "tmin": g["t"].min().where(ok)})
    if precip is not None:
        # Precipitation at 06 UTC covers 05:00 to 06:00 of the closing day.
        if hour_ending_rain:
            before = df["time"] - pd.Timedelta(hours=1)
            rain_date = (before.dt.date if zone is None
                         else pd.Series([date_at(t, zone) for t in before.dt.to_pydatetime()], index=df.index))
            rain = df.groupby(rain_date)["p"].sum(min_count=min_hours)
            out = out.join(rain.rename("pcp"), how="outer")
        else:
            out["pcp"] = g["p"].sum(min_count=min_hours)
    return out


def previous_runs_daily(payload: dict, offset_h: int = CLIMATE_DAY_OFFSET_H,
                        leads=range(1, 8), *, hour_ending_rain: bool = False) -> dict[int, pd.DataFrame]:
    """Daily values per lead day from an Open-Meteo Previous Runs API response."""
    h = payload["hourly"]
    out: dict[int, pd.DataFrame] = {}
    for lead in leads:
        t = h.get(f"temperature_2m_previous_day{lead}")
        p = h.get(f"precipitation_previous_day{lead}")
        if t is None or all(v is None for v in t):
            continue
        out[lead] = hourly_to_daily(h["time"], t, p, offset_h, hour_ending_rain=hour_ending_rain)
    return out


def hourly_means(times, series: dict, offset_h: int = CLIMATE_DAY_OFFSET_H, min_hours: int = MIN_HOURS) -> pd.DataFrame:
    """Each hourly series as its mean over the climate day (rule T1's cloud, wind and humidity);
    a day needs min_hours values, as the high and the low."""
    if not series:
        return pd.DataFrame()
    df = pd.DataFrame({k: pd.to_numeric(pd.Series(v, dtype="object"), errors="coerce") for k, v in series.items()})
    g = df.groupby((pd.to_datetime(times) + pd.Timedelta(hours=offset_h)).date)
    return g.mean().where(g.count() >= min_hours)


def previous_runs_means(payload: dict, leads, offset_h: int = CLIMATE_DAY_OFFSET_H) -> dict[int, pd.DataFrame]:
    """Daily means per lead day of the SKY values a Previous Runs response holds."""
    h = payload["hourly"]
    out: dict[int, pd.DataFrame] = {}
    for lead in leads:
        got = {k: h[f"{v}_previous_day{lead}"] for k, v in SKY.items() if h.get(f"{v}_previous_day{lead}")}
        if got:
            out[lead] = hourly_means(h["time"], got, offset_h)
    return out
