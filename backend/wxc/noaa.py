"""NOAA GHCN-Daily station observations via NCEI Access Data Service v1.

Endpoint (checked against NCEI Access Data Service API User Documentation):
https://www.ncei.noaa.gov/access/services/data/v1
Docs: https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation
Dataset: daily-summaries (GHCN-Daily), units=metric (TMAX and TMIN in deg C,
PRCP in mm), format=json.
Licence: US Government work, public domain (17 U.S.C. 105).

NCEI GHCN-Daily lags real time by roughly 10 days (16 on 23 Dec 2026). The days
it does not have yet come from the Applied Climate Information System of NOAA's
Regional Climate Centers (https://www.rcc-acis.org/docs_webservices.html, free, no
key), which has the same station's record up to yesterday: 1 Sep 2024 to 6 Dec
2026 at Yuma, 2,432 values in both, all equal. An official day always wins, and a
day in neither stays missing.
"""
from __future__ import annotations

import gzip
import io
import json
import time
import urllib.parse
import urllib.request

import pandas as pd

from .daily import previous_runs_daily

USER_AGENT = "CedarSky/0.1 (airport weather history and forecast verification)"
DAILY_FILES = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station"
HOURLY_FILES = ("https://www.ncei.noaa.gov/oa/global-historical-climatology-network"
                "/hourly/access/by-year")

BASE = "https://www.ncei.noaa.gov/access/services/data/v1"
RECENT = "https://data.rcc-acis.org/StnData"
TRACE = "T"  # fell, too little to measure: 0, as in GHCN-Daily
CREDIT = ("Daily station records: NOAA National Centers for Environmental Information "
          "(GHCN-Daily, public domain).")


def daily_url(station_id: str, start: str, end: str) -> str:
    q = {
        "dataset": "daily-summaries",
        "stations": station_id,
        "startDate": start,
        "endDate": end,
        "dataTypes": "TMAX,TMIN,PRCP",
        "units": "metric",
        "includeAttributes": "true",
        "format": "json",
    }
    return f"{BASE}?" + urllib.parse.urlencode(q)


def _get(url: str, tries: int = 4) -> list:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def fetch_daily(station_id: str, start: str, end: str) -> list:
    """Fetch daily summaries for one GHCN-Daily station; returns the NCEI JSON list."""
    official = _get(daily_url(station_id, start, end))
    if station_problem(official):
        return official  # the saved copy is better than recent days alone
    try:
        return add_recent(official, _get(recent_url(station_id, start, end), tries=2))
    except Exception as e:
        print(f"recent days for {station_id} not read: {e}")
        return official


def recent_url(station_id: str, start: str, end: str) -> str:
    params = {"sid": station_id, "sdate": start, "edate": end, "elems": ["maxt", "mint", "pcpn"]}
    return f"{RECENT}?" + urllib.parse.urlencode({"params": json.dumps(params, separators=(",", ":"))})


def add_recent(official: list, answer: dict) -> list:
    """The official days, then the days after them from ACIS, in the same shape (deg F and inches to metric)."""
    last = max(r["DATE"] for r in official)
    out = list(official)
    for day, *values in answer.get("data") or []:
        if day <= last:
            continue
        row = {"DATE": day, "STATION": official[0].get("STATION"), "RECENT": "ACIS"}
        for name, text in zip(("TMAX", "TMIN", "PRCP"), values):
            try:
                x = 0.0 if text == TRACE else float(text)
            except (TypeError, ValueError):
                continue  # "M": missing; a flagged value is not used
            row[name] = str(round(x * 25.4, 1) if name == "PRCP" else round((x - 32) / 1.8, 1))
        if len(row) > 3:
            out.append(row)
    return out


def station_problem(payload) -> str | None:
    """Why an NCEI daily-summaries answer must not replace the saved copy, or None."""
    if not isinstance(payload, list) or not payload:
        return "answer without daily records"
    if not all(isinstance(r, dict) and r.get("DATE") for r in payload):
        return "daily record without a date"
    return None


def parse_daily(payload: list) -> pd.DataFrame:
    """Daily observations indexed by local date: tmax, tmin, pcp (deg C, mm).

    Matches backend/wxc/eccc.py parse_daily() shape and index naming.
    """
    if not payload:
        empty = pd.DataFrame(columns=["tmax", "tmin", "pcp"], dtype=float)
        empty.index.name = "date"
        return empty
    obs = pd.DataFrame(payload)
    for key in ("TMAX", "TMIN", "PRCP"):
        attr = key + "_ATTRIBUTES"
        if attr in obs:
            flags = obs[attr].fillna("").astype(str).str.split(",")
            obs[key] = _screen(obs.get(key, pd.Series(index=obs.index, dtype=float)),
                               flags.str[0], flags.str[1], flags.str[2], flags.str[3],
                               key == "PRCP")
    obs["date"] = pd.to_datetime(obs["DATE"]).dt.date
    obs = obs.set_index("date").reindex(columns=["TMAX", "TMIN", "PRCP"])
    obs = obs.replace({"PRCP": {"T": "0"}}).apply(pd.to_numeric, errors="coerce")
    obs = obs.mask(obs == -9999)
    obs["PRCP"] = obs.PRCP.where(obs.PRCP >= 0)
    obs.columns = ["tmax", "tmin", "pcp"]
    return obs.astype(float).sort_index()


def _screen(values, measure, quality, source, clock, rain):
    """Exclude failed QC, inferred totals and incompatible observation days."""
    good = (quality.fillna("").str.strip().eq("") &
            clock.fillna("").isin(["", "2400", "0000"]) &
            ~source.isin(["S", "2"]))
    values = values.astype("string").mask(measure.eq("T") & rain, "0")
    good &= ~(~measure.isin(["", "T"]) & rain)
    return values.where(good)


def daily_file(station):
    return f"{DAILY_FILES}/{station}.csv.gz"


def airport_runs_daily(payload, station, leads=range(1, 8)):
    """Aggregate UTC previous runs for pairing with this airport's daily record."""
    return previous_runs_daily(payload, offset_h=station["standard_offset_h"],
                               leads=leads, hour_ending_rain=True)


def hourly_file(station, year):
    return f"{HOURLY_FILES}/{year}/psv/GHCNh_{station}_{year}.psv"


def read_daily(data: bytes, station: str, start, end) -> pd.DataFrame:
    """GHCNd by_station gzip, inclusive LST dates. Keep gaps for rolling scores."""
    cols = ["id", "day", "element", "value", "m", "q", "s", "clock"]
    df = pd.read_csv(io.BytesIO(gzip.decompress(data)), names=cols, dtype=str,
                     na_filter=False, index_col=False)
    if df.empty or not df.id.eq(station).all():
        raise ValueError("wrong daily station or empty file")
    days = pd.date_range(start, end, name="date")
    keys = {"TMAX": "tmax", "TMIN": "tmin", "PRCP": "pcp"}
    df = df[df.element.isin(keys)].copy()
    df["date"] = pd.to_datetime(df.day, format="%Y%m%d")
    rain = df.element.eq("PRCP")
    values = _screen(df.value, df.m, df.q, df.s, df.clock, rain)
    values = pd.to_numeric(values, errors="coerce").astype(float)
    bad = values.eq(-9999) | (rain & values.lt(0))
    df["value"] = values.mask(bad) / 10
    out = df.pivot(index="date", columns="element", values="value")
    out = out.reindex(index=days, columns=list(keys)).rename(columns=keys)
    out.columns.name = None
    out.index = pd.Index(days.date, name="date")
    return out


def read_hourly(data: bytes, station: str, year: int, *, audit=False) -> pd.DataFrame:
    """Last routine METAR in each UTC hour, indexed by actual report time.

    No SPECI oversampling. Keep failed readings missing. Optional rain is
    for boundary diagnostics only, never a replacement for the daily gauge.
    """
    fields = ["temperature"] + (["precipitation"] if audit else [])
    cols = ["STATION", "DATE"] + [k + suffix for k in fields for suffix in
                                 ("", "_Quality_Code", "_Report_Type", "_Measurement_Code",
                                  "_Source_Code")]
    df = pd.read_csv(io.BytesIO(data), sep="|", usecols=cols, dtype=str, na_filter=False)
    df.index = pd.to_datetime(df.DATE, utc=True, errors="raise").rename("time")
    if (df.empty or not df.STATION.eq(station).all() or
            not (df.index.year == year).all()):
        raise ValueError("wrong hourly station, year or empty file")
    out = pd.DataFrame(index=df.index)
    for k in fields:
        # Legacy 5 means removed for 223, passed all checks for 343.
        source = df[k + "_Source_Code"]
        qc = df[k + "_Quality_Code"]
        ok = ((source.isin(["220", "221", "222", "223", "347", "348"]) & qc.eq("1")) |
              (source.isin(["313", "314", "315", "322", "335", "343", "344", "346"]) &
               qc.isin(["1", "5"])))
        ok &= df[k + "_Report_Type"].eq("FM15")
        value = pd.to_numeric(df[k], errors="coerce")
        if k == "precipitation":
            value = value.mask(df[k + "_Measurement_Code"].eq("T"), 0)
            ok &= value.ge(0)
        out[k] = value.where(ok & ~value.isin([-9999, 9999]))
    out = out[df.temperature_Report_Type.eq("FM15")].sort_index()
    return out[~out.index.floor("h").duplicated(keep="last")].rename(
        columns={"temperature": "temp", "precipitation": "pcp"})
