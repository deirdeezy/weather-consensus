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

import json
import time
import urllib.parse
import urllib.request

import pandas as pd

from .obs import USER_AGENT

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
    obs["date"] = pd.to_datetime(obs["DATE"]).dt.date
    obs = obs.set_index("date").reindex(columns=["TMAX", "TMIN", "PRCP"])
    obs = obs.apply(pd.to_numeric, errors="coerce")
    obs.columns = ["tmax", "tmin", "pcp"]
    return obs.sort_index()
