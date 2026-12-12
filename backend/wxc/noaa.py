"""NOAA GHCN-Daily station observations via NCEI Access Data Service v1.

Endpoint (checked against NCEI Access Data Service API User Documentation):
https://www.ncei.noaa.gov/access/services/data/v1
Docs: https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation
Dataset: daily-summaries (GHCN-Daily), units=metric (TMAX and TMIN in deg C,
PRCP in mm), format=json.
Licence: US Government work, public domain (17 U.S.C. 105).

NCEI GHCN-Daily lags real time by roughly 10 days; missing recent days are
simply absent from the returned list and left as missing in the daily frame.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

import pandas as pd

from .obs import USER_AGENT

BASE = "https://www.ncei.noaa.gov/access/services/data/v1"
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
    return _get(daily_url(station_id, start, end))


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
