"""Nightly track record behind the hourly wind, humidity and chance of rain
(docs/ALGORITHM.md, "The same method for every value", 23 Dec 2026).

Each source is compared with the place's own station over the 60 days known
tonight: its average and spread (wind and humidity are moved to the station's)
and the squared error left after that, or its record of wet or dry hours. The
results go into hourly_scores.json under "air"; backend/wxc/hourly.py uses them.

Forecasts: Open-Meteo Previous Runs (CC BY 4.0), two variables, kept beside the
other nightly copies (history/prev_air_<source>.json) so a normal night asks for
the last days only. Truth: ECCC climate-hourly for the place's truth station.
A town blend's airport is not the town (Terrace: 14.7 against 5.2 km/h over two
years), so it learns from its town station (BC Ministry of Environment, OGL-BC).
"""
from __future__ import annotations

import datetime as dt
import io
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import consensus as cs
from . import eccc
from . import openmeteo as om
from . import townblend as tb
from .refresh import api_id

VARIABLES = {"wind": "wind_speed_10m", "rh": "relative_humidity_2m"}
FIELDS = {"temp": "TEMP", "wind": "WIND_SPEED", "rh": "RELATIVE_HUMIDITY", "rain": "PRECIP_AMOUNT"}
TOP = {"wind": None, "rh": 100.0}
LEADS = range(1, 8)
DAYS, LEAST_HOURS, OVERLAP = cs.WEIGHT_DAYS, 400, 4
WET_HOUR_MM = 0.2
BUDGET_S = 240  # downloads here stop after this long in one run, for all places together: the job has a limit
_spent = [0.0]
MAX_STRETCH = 4.0


def truth_url(climate_id: str, start: str, end: str) -> str:
    return (f"{eccc.BASE}/climate-hourly/items?f=json&CLIMATE_IDENTIFIER={climate_id}"
            f"&datetime={start}/{end}&limit=2500&skipGeometry=true&sortby=LOCAL_DATE"
            "&properties=UTC_DATE,TEMP,WIND_SPEED,RELATIVE_HUMIDITY,PRECIP_AMOUNT")


def parse_truth(payload: dict) -> pd.DataFrame:
    rows = [f["properties"] for f in payload.get("features") or []]
    T = pd.DataFrame(rows, columns=["UTC_DATE", *FIELDS.values()])
    T.index = pd.to_datetime(T["UTC_DATE"].str[:16])
    T = T[list(FIELDS.values())].apply(pd.to_numeric, errors="coerce").set_axis(list(FIELDS), axis=1)
    return T[~T.index.duplicated()].sort_index()


def parse_town(text: str) -> pd.DataFrame:
    """The Province's one-station file: hourly means stamped at the hour's end, PST; wind in m/s. No
    hourly rain. Filed under the hour's start, as townblend.town_series: closer to the forecasts there."""
    d = pd.read_csv(io.StringIO(text), low_memory=False,
                    usecols=lambda c: c in ("DATE_PST", "TEMP_MEAN", "WSPD_SCLR", "HUMIDITY"))
    d = d.reindex(columns=["DATE_PST", "TEMP_MEAN", "WSPD_SCLR", "HUMIDITY"])  # some stations measure temperature only
    hour = d["DATE_PST"].str[11:13].astype(int)  # 24:00 closes the day
    T = pd.DataFrame({"temp": pd.to_numeric(d["TEMP_MEAN"], errors="coerce"),
                      "wind": pd.to_numeric(d["WSPD_SCLR"], errors="coerce") * 3.6,
                      "rh": pd.to_numeric(d["HUMIDITY"], errors="coerce"), "rain": np.nan})
    T.index = pd.to_datetime(d["DATE_PST"].str[:10]) + pd.to_timedelta(hour + 7, unit="h")
    return T[~T.index.duplicated()].sort_index()


def _merge(old: dict | None, new: dict, first: str) -> dict:
    """The saved hours with the new ones over them, from `first` on."""
    cols = [k for k in new["hourly"] if k != "time"]
    rows = {}
    for p in (old, new):
        if p:
            h = p["hourly"]
            for i, t in enumerate(h["time"]):
                rows[t] = [h.get(c, [None] * (i + 1))[i] for c in cols]
    times = sorted(t for t in rows if t >= first)
    return {"hourly": {"time": times, **{c: [rows[t][k] for t in times] for k, c in enumerate(cols)}}}


def forecasts(place: dict, cfg: dict, store: Path, issue: dt.date, get=om.get_json, log=print, *,
              variables=tuple(VARIABLES.values()), name: str = "air", days: int = DAYS, leads=LEADS,
              spent: list | None = None) -> dict:
    """{source: Previous Runs payload} for wind and humidity; a refused source keeps its saved copy.
    The keywords are for rule T1's cloud, wind and humidity history (score.fetch_sky), kept apart."""
    spent = _spent if spent is None else spent
    first = issue - dt.timedelta(days=days + 2)
    started, before = time.monotonic(), spent[0]

    def one(m):
        path = store / place["id"] / "history" / f"prev_{name}_{m}.json"
        try:
            old = json.loads(path.read_text())
            begin = max(first, dt.date.fromisoformat(old["hourly"]["time"][-1][:10]) - dt.timedelta(days=OVERLAP))
            if old["hourly"]["time"][0][:10] > (first + dt.timedelta(days=1)).isoformat():
                old, begin = None, first  # does not reach back far enough
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            old, begin = None, first
        try:
            if before + time.monotonic() - started > BUDGET_S:
                raise TimeoutError("tonight's time for this is used up; the next run carries on")
            new = get(om.previous_runs_url(place["lat"], place["lon"], place["elevation_m"],
                                           api_id(cfg, m), begin.isoformat(), issue.isoformat(),
                                           leads=leads, variables=variables))
            new = _merge(old, new, first.isoformat())
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(new, separators=(",", ":")))
            return m, new
        except Exception as e:
            log(f"  {place['id']} {m}: {'wind and humidity' if name == 'air' else name} history not refreshed: {e}")
            return m, old

    with ThreadPoolExecutor(2) as pool:  # Open-Meteo refuses more at once
        out = {m: p for m, p in pool.map(one, cfg["deterministic_pool"]) if p}
    spent[0] = before + time.monotonic() - started
    return out


def _column(payload: dict, name: str, index) -> pd.Series | None:
    h = (payload or {}).get("hourly") or {}
    if not h.get(name):
        return None
    return pd.Series(np.array(h[name], dtype=float), pd.to_datetime(h["time"])).reindex(index)


def match_stats(f: pd.Series, o: pd.Series) -> list | None:
    """[source mean, station mean, stretch, squared error left], or None on too few hours."""
    ok = f.notna() & o.notna()
    if ok.sum() < LEAST_HOURS:
        return None
    f, o = f[ok], o[ok]
    vf, vo = max(float(f.var(ddof=0)), 0.25), float(o.var(ddof=0))
    cov = float(((f - f.mean()) * (o - o.mean())).mean())
    r = min(max(cov / math.sqrt(vf * max(vo, 0.01)), 0.0), 0.99)
    k = min(math.sqrt(vo / vf), MAX_STRETCH)
    error = max(vo + k * k * vf - 2 * k * r * math.sqrt(vf * vo), 0.1)
    return [round(float(f.mean()), 3), round(float(o.mean()), 3), round(k, 4), round(error, 3)]


def build(air: dict, rain: dict, truth: pd.DataFrame, issue: dt.date) -> dict:
    """{"wind" | "rh": {source: {lead: match_stats}}, "wet": {source: {lead: Brier score}}}"""
    index = pd.date_range(issue - dt.timedelta(days=DAYS), dt.datetime.combine(issue, dt.time()), freq="h", inclusive="left")
    T = truth.reindex(index)
    out = {"wind": {}, "rh": {}, "wet": {}}
    for m in sorted(set(air) | set(rain)):
        for L in LEADS:
            for v, name in VARIABLES.items():
                f = _column(air.get(m), f"{name}_previous_day{L}", index)
                if f is not None and (s := match_stats(f, T[v])):
                    out[v].setdefault(m, {})[str(L)] = s
            f = _column(rain.get(m), f"precipitation_previous_day{L}", index)
            if f is not None:
                ok = f.notna() & T["rain"].notna()
                if ok.sum() >= LEAST_HOURS:
                    miss = (f[ok] >= WET_HOUR_MM) != (T["rain"][ok] >= WET_HOUR_MM)
                    out["wet"].setdefault(m, {})[str(L)] = round(float(miss.mean()), 5)
    return {k: v for k, v in out.items() if v}


def nightly(place: dict, cfg: dict, store: Path, issue: dt.date, get=om.get_json, fetch_truth=eccc._get, log=print,
            get_text=tb._get_text) -> tuple[dict | None, pd.DataFrame | None]:
    """The "air" block for hourly_scores.json and the station's hours; (None, None) where the
    place has no hourly station of its own."""
    t = place.get("truth") or {}
    if tb.nearby_station(place):  # hours for the temperature only: its wind has not been tested for this place
        hours = parse_town(get_text(tb.YEAR_TO_DATE_URL.format(id=t["station_id"])))
        return None, None if hours.empty else hours
    if not t.get("climate_id") or (t.get("network") or "ECCC").upper() != "ECCC":
        return None, None
    if tb.is_town_blend(place):
        truth = parse_town(get_text(tb.YEAR_TO_DATE_URL.format(id=place["town_blend"]["town_station"]["id"])))
    else:
        truth = parse_truth(fetch_truth(truth_url(t["climate_id"], (issue - dt.timedelta(days=DAYS + 1)).isoformat(),
                                                  issue.isoformat())))
    if truth.empty:
        return None, None
    rain = {}
    for m in cfg["deterministic_pool"]:
        try:
            rain[m] = json.loads((store / place["id"] / "history" / f"prev_{m}.json").read_text())
        except (OSError, ValueError):
            continue
    return build(forecasts(place, cfg, store, issue, get, log), rain, truth, issue) or None, truth


# --- use, one hour ---------------------------------------------------------------

def _cell(air: dict, kind: str, m: str, L: int):
    return ((air.get(kind) or {}).get(m) or {}).get(str(min(max(L, 1), 7)))


def value(vals: dict, air: dict, kind: str, L: int) -> tuple[float | None, pd.Series]:
    """The weighted value of the sources with a record and their weights; (None, empty) without any."""
    cells = {m: c for m, x in vals.items() if x is not None and (c := _cell(air, kind, m, L))}
    if not cells:
        return None, pd.Series(dtype=float)
    w = cs.rain_weights(pd.Series({m: c[3] for m, c in cells.items()}, dtype=float), pd.Series(True, index=list(cells))).dropna()
    moved = {m: max(0.0, cells[m][1] + cells[m][2] * (vals[m] - cells[m][0])) for m in w.index}
    if TOP[kind] is not None:
        moved = {m: min(x, TOP[kind]) for m, x in moved.items()}
    return float(sum(moved[m] * w[m] for m in w.index)), w


def chance(precs: dict, air: dict, L: int) -> float | None:
    """Share of the sources with a wet hour, each vote by its own hourly record; None without records."""
    e = pd.Series({m: b for m in precs if (b := _cell(air, "wet", m, L)) is not None}, dtype=float)
    if e.empty:
        return None
    w = cs.vote_weights(e, pd.Series(True, index=e.index))
    return float(sum(w[m] for m in e.index if precs[m] >= WET_HOUR_MM))
