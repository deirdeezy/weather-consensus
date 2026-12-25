"""Town-point blend: weights from an airport station, habit fix at town.

To-do #71 (owner decisions 3 and 4 Dec 2026). Tested and chosen as candidate
(c) in docs/research/terrace_station/REPORT.md sections 8 and 9, with rules
committed before the run:
- Each model's weight comes from its record at the airport point against the
  airport's ECCC climate-archive daily high and low (the truth station).
- Each model's habit fix comes from its record at the town point against the
  town series: the town air station's daily max and min of hourly means,
  corrected to true extremes with the gap measured at Kitimat Forest Ave.
- Only highs and lows on days 1 to 7 are scored (SCORED_LEADS, SCORED_VARS).
  Days 8 to 14 and precipitation stay a plain average, without Certainty.

Never falls back to airport weights without the town habit fix (candidate
(a), which failed). Without enough town series the candidate scores are
rejected (wxc.score.why_unusable) and the last good scores stay.

Town station data: BC Ministry of Environment air network, Open Government
Licence - British Columbia (catalogue record checked 3 Dec 2026,
https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data).
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from . import consensus as cs
from .daily import hourly_to_daily

SCORED_LEADS = range(1, 8)
SCORED_VARS = ("tmax", "tmin")
AIRPORT_RAIN = "pcp_airport"  # scores.json key: each source's rain record at the airport gauge
METHOD = "town_v1"

# Gap between the true daily extreme and the extreme of on-the-hour values at
# Kitimat Forest Ave (ECCC 1064324), by calendar month: (high, low), deg C.
# Measured by docs/research/terrace_station/town_blend.py on 4 Dec 2026
# (1,530 complete days, Sep 2022 to Nov 2026). Recheck in summer 2027.
SPOT_GAP = {1: (0.289, -0.237), 2: (0.262, -0.245), 3: (0.36, -0.269), 4: (0.51, -0.23),
            5: (0.539, -0.198), 6: (0.585, -0.233), 7: (0.601, -0.214), 8: (0.507, -0.201),
            9: (0.467, -0.247), 10: (0.395, -0.271), 11: (0.283, -0.191), 12: (0.241, -0.198)}
# Extra smoothing of hourly means over on-the-hour values, same script, 29
# winter days of Forest Ave swob-realtime records (high, low), deg C.
MEAN_SMOOTHING = (0.003, -0.014)

# The Province's files (OGL-BC). RECENT: every station's last 30 days of
# hourly temperature (about 6 MB). YEAR_TO_DATE: one station's hourly values
# since the last validation date (about 13 MB), used only to seed history.
RECENT_URL = "https://www.env.gov.bc.ca/epd/bcairquality/aqo/csv/Hourly_Raw_Air_Data/Meteorological/TEMP.csv"
YEAR_TO_DATE_URL = "ftp://ftp.env.gov.bc.ca/pub/outgoing/AIR/Hourly_Raw_Air_Data/Year_to_Date/STATION_DATA/{id}.csv"
CREDIT = "Contains information licensed under the Open Government Licence – British Columbia."
# The truth station's daily highs and lows come from ECCC's climate archive,
# published under the Open Government Licence – Canada (open.canada.ca record
# 5f963c2d, checked 3 Dec 2026). The first sentence is the credit asked for in
# ECCC's data licence page (climate.weather.gc.ca/prods_servs/attachment1_e.html).
ECCC_ARCHIVE_CREDIT = ("Based on Environment and Climate Change Canada data. Contains information "
                       "licensed under the Open Government Licence – Canada.")
KEEP_DAYS = 400       # hours kept in the saved history
SEED_BELOW_DAYS = 100  # fewer saved days than this: seed from the year-to-date file
VALID_C = (-50.0, 45.0)


def is_town_blend(place: dict) -> bool:
    return bool(place.get("town_blend"))


def nearby_station(place: dict) -> bool:
    """Is the place's own truth a BC Ministry of Environment air station (MK Bay Marina: Kitimat Haisla
    Village, 0.8 km away; docs/ALGORITHM.md, 23 Dec 2026)? The usual method, daily highs and lows from
    its hours; no gauge there, so rain stays a plain average."""
    return ((place.get("truth") or {}).get("network") or "").upper() == "BC-ENV-AQ" and not is_town_blend(place)


def station_id(place: dict) -> str:
    return place["town_blend"]["town_station"]["id"] if is_town_blend(place) else place["truth"]["station_id"]


def scored(place: dict, lead: int, var: str) -> bool:
    """Is this lead and variable scored (weights, habit fix, Certainty)? Every
    one is at a place with a truth station and no town blend. A light place
    (job 31) is scored on days 1 to 7 only, all three variables. A place with
    scored_leads_by_var scores only the listed leads per variable."""
    by_var = place.get("scored_leads_by_var")
    if by_var is not None and not is_town_blend(place):
        return bool(place.get("truth")) and lead in (by_var.get(var) or ())
    if place.get("light") and not is_town_blend(place):
        return bool(place.get("truth")) and lead in SCORED_LEADS
    if not is_town_blend(place):
        return bool(place.get("truth"))
    return lead in SCORED_LEADS and var in SCORED_VARS


# --- the town station's hours -------------------------------------------------

def _get_text(url: str, tries: int = 4, sleep=time.sleep) -> str:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return r.read().decode("utf-8-sig", errors="replace")
        except Exception:
            if attempt == tries - 1:
                raise
            sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def hour_start_utc(date_pst: str) -> str:
    """DATE_PST is the end of the averaged hour in fixed PST (UTC-8)."""
    end = dt.datetime.strptime(date_pst.strip()[:16], "%Y-%m-%d %H:%M")
    return (end + dt.timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M")


def parse_hours(text: str, station_id: str) -> dict[str, float]:
    """Hour-start UTC -> deg C from either Province file. Rows of other
    stations, other units, other parameters, blanks and impossible values are dropped."""
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("EMS_ID") != station_id or not row.get("DATE_PST"):
            continue
        if "TEMP_MEAN" in row:  # year-to-date station file
            value, unit = row.get("TEMP_MEAN"), row.get("TEMP_MEAN_UNITS")
        else:                   # recent all-station TEMP file
            if row.get("PARAMETER") != "TEMP":
                continue
            value, unit = row.get("REPORTED_VALUE"), row.get("UNITS")
        if unit not in ("°C", "Deg.C", "degC"):
            continue
        try:
            t = float(value)
            key = hour_start_utc(row["DATE_PST"])
        except (TypeError, ValueError):
            continue
        if VALID_C[0] <= t <= VALID_C[1]:
            out[key] = t
    return out


def merge_hours(saved: dict, new: dict, now: int) -> dict:
    cutoff = (dt.datetime.fromtimestamp(now, dt.timezone.utc) - dt.timedelta(days=KEEP_DAYS)
              ).strftime("%Y-%m-%dT%H:%M")
    return {k: v for k, v in sorted({**saved, **new}.items()) if k >= cutoff}


def fetch_town_hours(place: dict, store: Path, now: int, log, stale: list | None = None,
                     get_text=None) -> dict[str, float]:
    """Update and return the saved hours of the town station
    (<place>/history/town_<id>.json, on the data branch). On a failed download
    the saved hours are used and the failure is listed in downloads_stale."""
    get_text = get_text or _get_text
    sid = station_id(place)
    path = store / place["id"] / "history" / f"town_{sid}.json"
    saved = json.loads(path.read_text()).get("hours", {}) if path.exists() else {}
    new: dict = {}
    days = len({k[:10] for k in saved})
    if days < SEED_BELOW_DAYS:
        try:
            new.update(parse_hours(get_text(YEAR_TO_DATE_URL.format(id=sid)), sid))
        except Exception as e:
            log(f"town_{sid}", "error", f"year-to-date file: {e}")
            if stale is not None:
                stale.append({"download": "town_station", "source": f"town_{sid}_year_to_date",
                              "why": "error", "used": "saved hours" if saved else None})
    try:
        recent = parse_hours(get_text(RECENT_URL), sid)
        if not recent:
            raise ValueError(f"no {sid} rows in the recent file")
        new.update(recent)
    except Exception as e:
        log(f"town_{sid}", "error", e)
        if stale is not None:
            stale.append({"download": "town_station", "source": f"town_{sid}",
                          "why": "error", "used": "saved hours" if saved else None})
    hours = merge_hours(saved, new, now)
    if new:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"station": sid, "network": "BC-ENV-AQ",
                                   "time": "hour start, UTC", "unit": "degC", "hours": hours},
                                  separators=(",", ":")))
        tmp.replace(path)
    return hours


def town_series(hours: dict[str, float]) -> pd.DataFrame:
    """Daily town truth (tmax, tmin, pcp NaN) on our climate day: the daily
    max and min of hourly means (22 of 24 hours), corrected to true extremes."""
    if not hours:
        return pd.DataFrame(columns=["tmax", "tmin", "pcp"], dtype=float)
    times = pd.to_datetime(pd.Index(list(hours)))
    E = hourly_to_daily(times, list(hours.values())).dropna(how="all")
    month = pd.to_datetime(pd.Index(E.index)).month
    hi = np.array([SPOT_GAP[m][0] for m in month]) + MEAN_SMOOTHING[0]
    lo = np.array([SPOT_GAP[m][1] for m in month]) - MEAN_SMOOTHING[1]
    return pd.DataFrame({"tmax": E.tmax + hi, "tmin": E.tmin + lo, "pcp": np.nan}, index=E.index)


# --- scores -------------------------------------------------------------------

def _as_of(frames: dict, issue: dt.date, lead: int, observed=("A", "T")):
    target = issue + dt.timedelta(days=lead)
    start = min(f.index.min() for f in frames.values() if len(f.index))
    idx = pd.Index(pd.date_range(start, target, freq="D").date)
    out = {k: f.reindex(idx) for k, f in frames.items()}
    before = pd.Series(idx < issue, index=idx)
    for k in observed:
        out[k] = out[k].where(before)
    return out, target


def town_consensus(Ft: pd.DataFrame, T: pd.Series, mse_air: pd.DataFrame, lead: int,
                   misses_air: pd.DataFrame | None = None):
    """Candidate (c) day by day: town habit fix, airport weights (inverse MSE,
    guardrails), the same arithmetic as consensus.blend for each row. misses_air:
    the airport misses after the habit fix, for rule R1 on its days."""
    bias = cs._trailing(Ft.sub(T, axis=0), lead, cs.BIAS_DAYS, 10)
    fbc = Ft - bias
    w = (1.0 / mse_air).where(fbc.notna())
    w = w.where(np.isfinite(w))
    w = w.div(w.sum(axis=1), axis=0)
    if misses_air is not None and lead in cs.JOINT_LEADS:
        w = cs.joint_rows(w, misses_air, lead)
    w = cs.apply_guardrails(w)
    has = w.notna().any(axis=1)
    cons = (fbc * w).sum(axis=1).where(has)
    spread = np.sqrt((w * fbc.sub(cons, axis=0).pow(2)).sum(axis=1)).where(has)
    return cons, spread, bias


def lead_stats(Fa: pd.DataFrame, Ft: pd.DataFrame, A: pd.Series, T: pd.Series, lead: int,
               issue: dt.date) -> dict:
    """As consensus.temperature_stats, for the town blend: mse from the
    airport (after the airport's own habit fix), habit_fix and every miss from town."""
    cols = list(Ft.columns)
    f, target = _as_of({"Fa": Fa.reindex(columns=cols), "Ft": Ft, "A": A, "T": T}, issue, lead)
    Fa, Ft, A, T = f["Fa"], f["Ft"], f["A"], f["T"]
    Ea = Fa.sub(A, axis=0)
    bias_a = cs._trailing(Ea, lead, cs.BIAS_DAYS, 10)
    mse = cs._trailing((Ea - bias_a).pow(2), lead, cs.WEIGHT_DAYS, 20)
    cons, spread, bias_t = town_consensus(Ft, T, mse, lead, Ea - bias_a)
    Et = Ft.sub(T, axis=0)
    ce = cons - T
    return {"habit_fix": bias_t.loc[target], "mse": mse.loc[target], "joint": cs.joint_at(Ea - bias_a, lead),
            "consensus_mae": cs.consensus_trailing_mae(cons, T, lead).loc[target],
            "spread_ref": cs.spread_reference(spread, lead).loc[target],
            "mae": cs._trailing(Et.abs(), lead, cs.WEIGHT_DAYS, 20).loc[target],
            "days": cs._trailing_count(Et, lead, cs.WEIGHT_DAYS).loc[target],
            "bias_days": cs._trailing_count(Et, lead, cs.BIAS_DAYS).loc[target],
            "weight_days": cs._trailing_count(Ea, lead, cs.WEIGHT_DAYS).loc[target],
            "consensus_days": cs._trailing_count(ce, lead, cs.WEIGHT_DAYS).loc[target]}
