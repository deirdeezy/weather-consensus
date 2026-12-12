"""Snow depth test, pre-registered 12 Dec 2026 (docs/ALGORITHM.md, "Snow depth
from each model's own snowfall"), run exactly as written.

    uv run python backend/scripts/snow_depth.py --discover   # ECCC: which BC stations qualify (no Open-Meteo)
    uv run python backend/scripts/snow_depth.py --cost       # weighted Open-Meteo calls the fetch would use
    uv run python backend/scripts/snow_depth.py --fetch      # Open-Meteo Previous Runs into data/cache/snow_depth/
    uv run python backend/scripts/snow_depth.py              # score from the cache, write docs/research/snow_depth/

Methods (days 1 to 5, climate day 06 to 06 UTC, daily.CLIMATE_DAY_OFFSET_H):
- S0 shipped: depth as the app shows it. publish.py makes precip_mm (inverse
  60-day MAE weights, no guardrails, 1 decimal), precip_chance (share of models
  with 1 mm or more) and hourly.day_condition's snow share (median over models
  with 1 mm or more of min(1, snowfall cm / 0.7 / precipitation mm), 2
  decimals); ValueText.swift DayRowText.amount turns them into cm: snow day
  the whole water (1 mm = 1 cm), mixed day water x share, rain or a dry word 0.
- S1 candidate: the same precipitation weights applied to each model's own
  snowfall (cm) over the climate day.
- S2 reference: S0 with water-to-snow 5 at 0 deg C or warmer, 10 at -5 or
  colder, straight line between, on the day's consensus mean temperature
  (mean of the consensus high and low, the same habit fix and weights as the
  published high and low).
Truth: ECCC climate-daily TOTAL_SNOW. Scored days: truth, S0 or S1 at 1 cm or more.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import consensus as cs  # noqa: E402
from wxc.daily import CLIMATE_DAY_OFFSET_H, MIN_HOURS  # noqa: E402
from wxc.obs import USER_AGENT  # noqa: E402  (names the project and repo only)

CACHE = ROOT / "data" / "cache" / "snow_depth"
OUT = ROOT / "docs" / "research" / "snow_depth"
CFG = json.loads((ROOT / "config" / "sources.json").read_text())
POOL = CFG["deterministic_pool"]
DOCS_IDS = {k: v for k, v in CFG.get("docs_ids", {}).items() if not k.startswith("_")}

LEADS = range(1, 6)
TERRACE_A = "1068134"
WINTERS = {"2024-25": (dt.date(2024, 11, 1), dt.date(2025, 3, 31)),
           "2025-26": (dt.date(2025, 11, 1), dt.date(2026, 3, 31))}
# Warm-up: a lead-5 weight for 1 Nov uses errors from 28 Aug to 26 Oct
# (cs._trailing: shift lead + 1, 60 days), so each winter's download starts on 28 Aug.
WARMUP_DAYS = cs.WEIGHT_DAYS + max(LEADS) + 1
QUALIFY_SHARE = 0.80
SNOW_CM = 1.0       # a snow day (truth or forecast) and the scored-day rule
BIG_MISS_CM = 5.0
BOOT_DRAWS, BOOT_SEED = 1000, 0
STATION_SLACK_CM = 0.5
WET_MISS_MM = 10.0  # report only: day 3 to 5 precipitation misses

ECCC = "https://api.weather.gc.ca/collections"
ECCC_GAP_S = 2.0
eccc_requests = [0]
_last_eccc = [float("-inf")]


# --- ECCC ---------------------------------------------------------------------

def winter_days() -> list[dt.date]:
    out = []
    for a, b in WINTERS.values():
        out += list(pd.date_range(a, b, freq="D").date)
    return out


def eccc_get(url: str, tries: int = 4) -> dict:
    """One ECCC GeoMet request, our User-Agent, at least ECCC_GAP_S apart."""
    for k in range(tries):
        wait = _last_eccc[0] + ECCC_GAP_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_eccc[0] = time.monotonic()
        eccc_requests[0] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))
    raise RuntimeError("unreachable")


def cached(path: Path, fetch):
    if path.exists():
        return json.loads(path.read_text())
    data = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


SAMPLE_DAYS = [dt.date(y, m, 15) for y, m in
               ((2024, 11), (2024, 12), (2025, 1), (2025, 2), (2025, 3),
                (2025, 11), (2025, 12), (2026, 1), (2026, 2), (2026, 3))]
SAMPLE_MIN = 5  # a candidate reports TOTAL_SNOW on at least 5 of the 10 sample days


def sample_day(day: dt.date) -> list[dict]:
    q = {"f": "json", "PROVINCE_CODE": "BC", "LOCAL_DATE": f"{day.isoformat()} 00:00:00",
         "limit": 3000, "skipGeometry": "true",
         "properties": "CLIMATE_IDENTIFIER,STATION_NAME,TOTAL_SNOW"}
    url = f"{ECCC}/climate-daily/items?" + urllib.parse.urlencode(q)
    d = cached(CACHE / "eccc" / f"sample_{day.isoformat()}.json", lambda: eccc_get(url))
    return [f["properties"] for f in d["features"]]


def candidates(samples: dict[dt.date, list[dict]], need: int = SAMPLE_MIN) -> list[str]:
    """Stations with a TOTAL_SNOW value (0 counts) on at least `need` sample days.
    A station reporting on 80% of days misses this screen with probability
    P(Binomial(10, 0.8) <= 4) = 0.6%."""
    n: dict[str, int] = {}
    for rows in samples.values():
        for r in rows:
            if r.get("TOTAL_SNOW") is not None:
                n[r["CLIMATE_IDENTIFIER"]] = n.get(r["CLIMATE_IDENTIFIER"], 0) + 1
    return sorted(c for c, k in n.items() if k >= need)


def bc_stations() -> dict[str, dict]:
    q = {"f": "json", "PROV_STATE_TERR_CODE": "BC", "limit": 5000, "skipGeometry": "true",
         "properties": "CLIMATE_IDENTIFIER,STATION_NAME,LATITUDE,LONGITUDE,ELEVATION,HAS_HOURLY_DATA,"
                       "HLY_LAST_DATE,DLY_LAST_DATE,STATION_TYPE,ENG_STN_OPERATOR_ACRONYM,TIMEZONE"}
    url = f"{ECCC}/climate-stations/items?" + urllib.parse.urlencode(q)
    d = cached(CACHE / "eccc" / "stations_bc.json", lambda: eccc_get(url))
    return {f["properties"]["CLIMATE_IDENTIFIER"]: f["properties"] for f in d["features"]}


def dms(v) -> float:
    """climate-stations gives LATITUDE and LONGITUDE as degrees, minutes and
    seconds packed into one integer, DDMMSSsss (checked: Terrace A 542807000
    = 54 deg 28' 07" = 54.4686 N, the point backtest.py uses)."""
    x = abs(float(v)) / 1000.0
    d = int(x // 10000)
    m = int((x // 100) % 100)
    sec = x - d * 10000 - m * 100
    return (1 if float(v) >= 0 else -1) * (d + m / 60 + sec / 3600)


def station_coords(p: dict) -> tuple[float, float, float | None]:
    elev = p.get("ELEVATION")
    return dms(p["LATITUDE"]), dms(p["LONGITUDE"]), None if elev in (None, "") else float(elev)


FETCH_SPAN = (dt.date(2024, 8, 28), dt.date(2026, 4, 1))


def station_daily(cid: str) -> pd.DataFrame:
    a, b = FETCH_SPAN
    q = {"f": "json", "CLIMATE_IDENTIFIER": cid, "datetime": f"{a}/{b}", "limit": 5000,
         "sortby": "LOCAL_DATE", "skipGeometry": "true",
         "properties": "LOCAL_DATE,TOTAL_SNOW,TOTAL_PRECIPITATION,MAX_TEMPERATURE,MIN_TEMPERATURE,SNOW_ON_GROUND"}
    url = f"{ECCC}/climate-daily/items?" + urllib.parse.urlencode(q)
    d = cached(CACHE / "eccc" / f"daily_{cid}.json", lambda: eccc_get(url))
    return parse_station(d)


def parse_station(payload: dict) -> pd.DataFrame:
    rows = [f["properties"] for f in payload.get("features", [])]
    cols = {"TOTAL_SNOW": "snow", "TOTAL_PRECIPITATION": "pcp", "MAX_TEMPERATURE": "tmax",
            "MIN_TEMPERATURE": "tmin", "SNOW_ON_GROUND": "sog"}
    if not rows:
        return pd.DataFrame(columns=list(cols.values()))
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["LOCAL_DATE"]).dt.date
    df = df.drop_duplicates("date").set_index("date").sort_index()
    out = pd.DataFrame(index=df.index)
    for k, v in cols.items():
        out[v] = pd.to_numeric(df[k], errors="coerce") if k in df else np.nan
    return out


def snow_share_reported(obs: pd.DataFrame, days=None) -> float:
    """Share of winter days (both winters) with a TOTAL_SNOW value (0 counts)."""
    days = winter_days() if days is None else days
    s = obs["snow"].reindex(days) if len(obs) else pd.Series(np.nan, index=days)
    return float(s.notna().mean())


def qualifies(obs: pd.DataFrame) -> bool:
    return snow_share_reported(obs) >= QUALIFY_SHARE


# --- Amendment (lead, 12 Dec 2026): stations on ECCC's 06 to 06 UTC day ---------
# A qualifying station stays in if ECCC climate-hourly has a reading for 80% or
# more of its winter hours in BOTH winters. A reading: an hourly record with at
# least one measured value. Winter hours: 1 Nov 00:00 to 31 Mar 23:00 in the
# record's LOCAL_DATE (local standard time), 3,624 a winter.

HOURLY_SHARE = 0.80
READING_FIELDS = ("TEMP", "DEW_POINT_TEMP", "RELATIVE_HUMIDITY", "WIND_SPEED", "WIND_DIRECTION",
                  "STATION_PRESSURE", "VISIBILITY", "PRECIP_AMOUNT")


def winter_hours(winter: str) -> int:
    a, b = WINTERS[winter]
    return ((b - a).days + 1) * 24


def _hourly_url(cid: str, winter: str, limit: int, fields=None) -> str:
    a, b = WINTERS[winter]
    q = {"f": "json", "CLIMATE_IDENTIFIER": cid, "datetime": f"{a}T00:00:00/{b}T23:59:59",
         "limit": limit, "skipGeometry": "true", "sortby": "LOCAL_DATE"}
    if fields:
        q["properties"] = ",".join(fields)
    return f"{ECCC}/climate-hourly/items?" + urllib.parse.urlencode(q)


def count_readings(features: list[dict], winter: str) -> int:
    """Distinct winter hours (LOCAL_DATE) with at least one measured value."""
    a, b = WINTERS[winter]
    hours = set()
    for f in features:
        p = f["properties"]
        t = p.get("LOCAL_DATE")
        if not t or not any(p.get(k) is not None for k in READING_FIELDS):
            continue
        d = dt.date.fromisoformat(t[:10])
        if a <= d <= b:
            hours.add(t[:13])
    return len(hours)


def hourly_coverage(cid: str, winter: str) -> float:
    """Share of the winter's hours with a reading. One small count request
    first; the full hours only when the record count could reach 80%."""
    n = winter_hours(winter)
    head = cached(CACHE / "eccc" / "hourly" / f"count_{cid}_{winter}.json",
                  lambda: eccc_get(_hourly_url(cid, winter, 1)))
    if (head.get("numberMatched") or 0) < HOURLY_SHARE * n:
        return (head.get("numberMatched") or 0) / n  # an upper bound, already under 80%
    full = cached(CACHE / "eccc" / "hourly" / f"hours_{cid}_{winter}.json",
                  lambda: eccc_get(_hourly_url(cid, winter, 5000, ("LOCAL_DATE",) + READING_FIELDS)))
    return count_readings(full["features"], winter) / n


def keeps_hourly(coverage: dict[str, float]) -> bool:
    return all(coverage.get(w, 0.0) >= HOURLY_SHARE for w in WINTERS)

# --- Open-Meteo Previous Runs (archived runs only) ------------------------------

VARIABLES = ("precipitation", "snowfall", "temperature_2m")
# Archive coverage, probed at Terrace A on 1 to 3 Dec 2024 and 2025 (18 weighted
# calls, 11 Dec 2026): ecmwf_ifs has nothing before 1 Oct 2025 (also
# docs/research/FIXED_RUNS_AND_CLIMATE_DAY.md); ecmwf_aifs025_single has
# precipitation from 17 Feb 2025 and never snowfall. Models with no data in a
# span are not asked for it (they would add only empty columns).
NO_DATA_BEFORE = {"ecmwf_ifs": dt.date(2025, 10, 1), "ecmwf_aifs025_single": dt.date(2025, 2, 17)}


def fetch_spans() -> dict[str, tuple[dt.date, dt.date]]:
    """Per winter: 28 Aug (warm-up) to 1 Apr (the 31 Mar climate day ends 06 UTC 1 Apr)."""
    return {w: (a - dt.timedelta(days=WARMUP_DAYS - 1 + (a - dt.date(a.year, 11, 1)).days), b + dt.timedelta(days=1))
            for w, (a, b) in WINTERS.items()}


def model_span(m: str, span: tuple[dt.date, dt.date]) -> tuple[dt.date, dt.date] | None:
    a, b = span
    first = NO_DATA_BEFORE.get(m)
    if first is not None and first > a:
        a = first
    return (a, b) if a <= b else None


def weighted_cost(n_vars: int, a: dt.date, b: dt.date) -> float:
    """Open-Meteo counts a call as variables / 10 x days / 14, at least 1
    (https://open-meteo.com/en/pricing; wxc/openmeteo.py). Matched the
    X-RateLimit-Cost header on every call here (11 Dec 2026): 15 variables over
    217 days 23.25, 5 variables over 217 days 7.75, 4 variables over 3 days 1.0."""
    days = (b - a).days + 1
    return max(1.0, (n_vars / 10) * (days / 14))


def plan(stations: list[str]) -> list[tuple[str, str, str, dt.date, dt.date]]:
    out = []
    for cid in stations:
        for w, span in fetch_spans().items():
            for m in POOL:
                s = model_span(m, span)
                if s:
                    out.append((cid, w, m, *s))
    return out


def plan_cost(stations: list[str]) -> float:
    n = len(VARIABLES) * len(LEADS)
    return sum(weighted_cost(n, a, b) for *_, a, b in plan(stations))


def prev_path(cid: str, winter: str, m: str) -> Path:
    return CACHE / "om" / cid / f"{winter}_{m}.json"


MINUTE_BUDGET = 450.0  # weighted calls in any 60 s (Open-Meteo allows 600 a minute)


def throttle(recent: list, cost: float, clock=time.monotonic, pause=time.sleep) -> None:
    """Wait until this call keeps the last 60 s under MINUTE_BUDGET weighted calls."""
    while True:
        now = clock()
        recent[:] = [(t, c) for t, c in recent if now - t < 60]
        if sum(c for _, c in recent) + cost <= MINUTE_BUDGET or not recent:
            recent.append((now, cost))
            return
        pause(60 - (now - recent[0][0]) + 0.1)


def point_of(cid: str, meta: dict[str, dict]) -> tuple[float, float, float | None]:
    """The forecast point for a station: its own coordinates (4 decimals, as
    backtest.py's Terrace A point) and elevation."""
    lat, lon, elev = station_coords(meta[cid])
    return round(lat, 4), round(lon, 4), elev


HOUR_BUDGET = 4500.0  # weighted calls a UTC clock hour from this machine (lead, 12 Dec 2026)
DAY_BUDGET = 9000.0   # ... and a UTC day; other jobs use the rest


class Pacer:
    """Keeps this run under HOUR_BUDGET a clock hour and DAY_BUDGET a UTC day,
    counting what was already spent (spent: {"YYYY-MM-DDTHH": cost})."""

    def __init__(self, spent: dict[str, float] | None = None, now=lambda: dt.datetime.now(dt.timezone.utc),
                 pause=time.sleep):
        self.spent = dict(spent or {})
        self.now, self.pause = now, pause

    def day_total(self, day: str) -> float:
        return sum(c for h, c in self.spent.items() if h.startswith(day))

    def take(self, cost: float) -> None:
        while True:
            t = self.now()
            hour, day = t.strftime("%Y-%m-%dT%H"), t.strftime("%Y-%m-%d")
            if self.day_total(day) + cost > DAY_BUDGET:
                raise SystemExit(f"UTC day budget reached ({self.day_total(day):.1f} of {DAY_BUDGET:.0f}): stopped")
            if self.spent.get(hour, 0.0) + cost <= HOUR_BUDGET:
                self.spent[hour] = self.spent.get(hour, 0.0) + cost
                return
            nxt = (t.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1, seconds=30))
            print(f"hour budget reached ({self.spent[hour]:.1f}): waiting until {nxt:%H:%M:%S} UTC", flush=True)
            self.pause((nxt - t).total_seconds())


def fetch_models(stations: list[str], meta: dict[str, dict], budget: float, pacer: Pacer | None = None) -> None:
    from wxc import openmeteo as om
    todo = [p for p in plan(stations) if not prev_path(p[0], p[1], p[2]).exists()]
    n = len(VARIABLES) * len(LEADS)
    cost = sum(weighted_cost(n, a, b) for *_, a, b in todo)
    print(f"to fetch: {len(todo)} calls, about {cost:.1f} weighted (budget {budget:.0f})")
    if cost > budget:
        raise SystemExit("over budget: nothing fetched")
    recent: list[tuple[float, float]] = []
    for cid, w, m, a, b in todo:
        lat, lon, elev = point_of(cid, meta)
        url = om.previous_runs_url(lat, lon, elev, DOCS_IDS.get(m, m),
                                   a.isoformat(), b.isoformat(), leads=LEADS, variables=VARIABLES)
        if pacer is not None:
            pacer.take(weighted_cost(n, a, b))
        throttle(recent, weighted_cost(n, a, b))
        data = om.get_json(url)
        p = prev_path(cid, w, m)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))
    print(om.usage_summary())


# --- daily values per model and lead (the climate day, as publish and hourly) --

def model_daily(payload: dict, leads=LEADS, offset_h: int = CLIMATE_DAY_OFFSET_H) -> dict[int, pd.DataFrame]:
    """Per lead: tmax, tmin, pcp (daily.hourly_to_daily: 22 of 24 hours), snow
    (cm, the same 22-hour rule), and share: hourly.day_condition's snow share
    (needs 20 hours of precipitation and of snowfall and 1 mm or more of
    precipitation; min(1, snowfall / 0.7 / precipitation))."""
    h = payload["hourly"]
    t = pd.to_datetime(h["time"]) + pd.Timedelta(hours=offset_h)
    date = t.date
    out = {}
    for L in leads:
        cols = {}
        for v, k in (("t", "temperature_2m"), ("p", "precipitation"), ("s", "snowfall")):
            vals = h.get(f"{k}_previous_day{L}")
            cols[v] = pd.to_numeric(pd.Series(vals if vals is not None else [None] * len(t), dtype="object"),
                                    errors="coerce").to_numpy(dtype=float)
        df = pd.DataFrame(cols)
        df["date"] = date
        if df[["t", "p", "s"]].notna().sum().sum() == 0:
            continue
        g = df.groupby("date")
        ok_t = g["t"].count() >= MIN_HOURS
        d = pd.DataFrame({"tmax": g["t"].max().where(ok_t), "tmin": g["t"].min().where(ok_t),
                          "pcp": g["p"].sum(min_count=MIN_HOURS), "snow": g["s"].sum(min_count=MIN_HOURS)})
        np_, ns_ = g["p"].count(), g["s"].count()
        sp, ss = g["p"].sum(), g["s"].sum()
        share = (ss / 0.7 / sp).clip(upper=1.0)
        d["share"] = share.where((np_ >= 20) & (ns_ >= 20) & (sp >= cs.WET_MM))
        out[L] = d
    return out


def load_models(cid: str) -> dict[str, dict[int, pd.DataFrame]]:
    """Every model's daily values at one station, both winters joined."""
    models: dict[str, dict[int, list]] = {}
    for w in WINTERS:
        for m in POOL:
            p = prev_path(cid, w, m)
            if not p.exists():
                continue
            for L, d in model_daily(json.loads(p.read_text())).items():
                models.setdefault(m, {}).setdefault(L, []).append(d)
    return {m: {L: pd.concat(v).sort_index().groupby(level=0).last() for L, v in ls.items()}
            for m, ls in models.items()}


# --- the methods ------------------------------------------------------------------

def precip_weights(P: pd.DataFrame, obs_pcp: pd.Series, lead: int) -> pd.DataFrame:
    """publish._precip / consensus.precip_consensus: inverse 60-day MAE (20 days
    at least), only past days for this lead, no guardrails; rows sum to 1 over
    the models with a forecast that day."""
    E = P.sub(obs_pcp, axis=0)
    mae = cs._trailing(E.abs(), lead, cs.WEIGHT_DAYS, 20)
    w = (1.0 / mae).replace([np.inf, -np.inf], np.nan).where(P.notna())
    return w.div(w.sum(axis=1), axis=0)


def weighted(F: pd.DataFrame, w: pd.DataFrame) -> pd.Series:
    """Weighted mean over models with both a weight and a value (renormalised)."""
    w = w.where(F.notna())
    has = w.notna().any(axis=1)
    return ((F * w).sum(axis=1) / w.sum(axis=1)).where(has)


def ratio_s2(t_mean: float) -> float:
    """S2 water-to-snow: 5 at 0 deg C or warmer, 10 at -5 or colder, straight line between."""
    if t_mean is None or not np.isfinite(t_mean):
        return float("nan")
    return float(np.clip(5.0 - t_mean, 5.0, 10.0))


def phase_from_share(share, temp=None):
    """hourly.phase_from_share."""
    if share is not None and np.isfinite(share):
        return "snow" if share >= 0.8 else "rain" if share <= 0.2 else "mixed"
    if temp is None or not np.isfinite(temp):
        return None
    return "snow" if temp <= 0 else "rain" if temp >= 2.0 else "mixed"


def shipped_day(precip_mm, chance_pct, shares: list[float], high, low) -> dict:
    """publish.py's day fields for depth: precip_mm (1 decimal), the condition
    and snow_share (2 decimals) as hourly.day_condition makes them. A dry word
    (chance under 50%) is returned as "dry" (the cloud word does not matter here)."""
    mm = None if precip_mm is None or not np.isfinite(precip_mm) else round(max(precip_mm, 0.0), 1)
    share = None
    if chance_pct is not None and chance_pct >= 50:
        sh = [s for s in shares if s is not None and np.isfinite(s)]
        if sh:
            share = float(np.median(sh))
            cls = phase_from_share(share)
        elif high is not None and low is not None and np.isfinite(high) and np.isfinite(low):
            cls = phase_from_share(None, (high + low) / 2)
        else:
            cls = None
    else:
        cls = "dry"
    return {"precip_mm": mm, "condition": cls, "snow_share": None if share is None else round(share, 2)}


def app_snow_water(day: dict) -> float | None:
    """The water (mm) ValueText.swift DayRowText.amount shows as snow: snow day
    the whole amount, mixed day with a share amount x share, otherwise 0.
    None when the file has no amount."""
    mm = day["precip_mm"]
    if mm is None:
        return None
    if mm == 0:
        return 0.0
    if day["condition"] == "snow":
        return mm
    if day["condition"] == "mixed" and day["snow_share"] is not None and 0 <= day["snow_share"] <= 1:
        return mm * day["snow_share"]
    return 0.0


def snow_depth_text(water_mm: float, unit: str = "mm") -> str:
    """ValueText.swift DayRowText.snowDepth: 1 mm of water = 1 cm of snow;
    "≈3 cm", "<1 cm", "≈1.2 in" (a no-break space before the unit)."""
    cm = water_mm
    if unit == "mm":
        return "<1 cm" if cm < 0.5 else f"≈{_swift_round(cm)} cm"
    inches = cm / 2.54
    return "<0.1 in" if inches < 0.05 else f"≈{inches:.1f} in"


def _swift_round(x: float) -> int:
    """Swift Double.rounded(): to nearest, halves away from zero."""
    return int(np.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def row_precipitation_mm(mm: float) -> str:
    """ValueText.rowPrecipitation in millimetres."""
    if mm == 0:
        return "Dry"
    return "<1\u00a0mm" if mm < 1 else f"{_swift_round(mm)}\u00a0mm"


def app_amount(day: dict, unit: str = "mm") -> tuple[str, str, str | None]:
    """ValueText.swift DayRowText.amount: (kind, text, snowText). The rain text
    is millimetres only (snow text in either unit); used to test the port."""
    mm = day.get("precip_mm")
    if mm is None:
        return "unknown", "\u2013", None  # ValueText.missing
    if mm == 0:
        return "dry", "Dry", None
    cond, share = day.get("condition"), day.get("snow_share")
    if cond == "snow":
        return "snow", snow_depth_text(mm, unit), None
    if cond == "mixed":
        if share is not None and 0 <= share <= 1:
            return "mixed", row_precipitation_mm(mm * (1 - share)), snow_depth_text(mm * share, unit)
        return "mixed", row_precipitation_mm(mm), None
    return "rain", row_precipitation_mm(mm), None


def station_methods(obs: pd.DataFrame, models: dict, leads=LEADS) -> pd.DataFrame:
    """S0, S1, S2 (cm) and the shipped precipitation for every target date and lead."""
    if not models:
        return pd.DataFrame()
    first = min(min(d.index.min() for d in ls.values()) for ls in models.values())
    last = max(max(d.index.max() for d in ls.values()) for ls in models.values())
    dates = pd.Index(pd.date_range(first, last, freq="D").date)
    o = obs.reindex(dates)
    rows = []
    for L in leads:
        get = lambda var: pd.DataFrame({m: ls[L][var] for m, ls in models.items() if L in ls}).reindex(dates)
        P, S, SH = get("pcp"), get("snow"), get("share")
        TX, TN = get("tmax"), get("tmin")
        w = precip_weights(P, o["pcp"], L)
        mm = weighted(P, w.where(P.notna()))
        s1 = weighted(S, w)
        hi = cs.temperature_consensus(TX, o["tmax"], L).consensus if TX.notna().any().any() else pd.Series(np.nan, index=dates)
        lo = cs.temperature_consensus(TN, o["tmin"], L).consensus if TN.notna().any().any() else pd.Series(np.nan, index=dates)
        n_pcp = P.notna().sum(axis=1)
        pop = ((P >= cs.WET_MM).sum(axis=1) / n_pcp).where(n_pcp > 0)
        for d in dates:
            chance = None if not np.isfinite(pop[d]) else int(round(100 * round(float(pop[d]), 6)))
            h = None if not np.isfinite(hi[d]) else round(float(hi[d]), 1)
            l_ = None if not np.isfinite(lo[d]) else round(float(lo[d]), 1)
            day = shipped_day(float(mm[d]), chance, list(SH.loc[d].values), h, l_)
            water = app_snow_water(day)
            tmean = None if h is None or l_ is None else (h + l_) / 2
            r = ratio_s2(tmean if tmean is not None else float("nan"))
            s0 = water
            s2 = None if water is None else (water * (r / 10.0) if np.isfinite(r) else water)
            rows.append({"date": d, "lead": L, "precip_mm": day["precip_mm"], "chance": chance,
                         "condition": day["condition"], "snow_share": day["snow_share"],
                         "high": h, "low": l_, "S0": s0, "S1": None if not np.isfinite(s1[d]) else max(float(s1[d]), 0.0),
                         "S2": s2, "n_snow_models": int((w.notna() & S.notna()).loc[d].sum())})
    return pd.DataFrame(rows)


# --- scoring ------------------------------------------------------------------------

METHODS = ("S0", "S1", "S2")


def winter_of(d: dt.date) -> str | None:
    for w, (a, b) in WINTERS.items():
        if a <= d <= b:
            return w
    return None


def week_of(d: dt.date) -> int:
    """Week blocks for the bootstrap: 7-day blocks from 1 Nov of each winter."""
    return (d - WINTERS[winter_of(d)][0]).days // 7


def station_rows(cid: str, obs: pd.DataFrame, models: dict) -> pd.DataFrame:
    """Methods joined with the station's truth on winter days."""
    m = station_methods(obs, models)
    if m.empty:
        return m
    m["winter"] = [winter_of(d) for d in m["date"]]
    m = m[m["winter"].notna()].copy()
    m["station"] = cid
    m["truth"] = obs["snow"].reindex(m["date"]).to_numpy()
    m["truth_pcp"] = obs["pcp"].reindex(m["date"]).to_numpy()
    return m


def scored(rows: pd.DataFrame) -> pd.DataFrame:
    """Scored days: truth, S0 and S1 present, and truth or S0 or S1 at 1 cm or more."""
    r = rows.dropna(subset=["truth", "S0", "S1"])
    keep = (r["truth"] >= SNOW_CM) | (r["S0"] >= SNOW_CM) | (r["S1"] >= SNOW_CM)
    r = r[keep].copy()
    for k in METHODS:
        r[f"err_{k}"] = r[k] - r["truth"]
    return r


def bootstrap_diff(r: pd.DataFrame, a: str = "S1", b: str = "S0",
                   draws: int = BOOT_DRAWS, seed: int = BOOT_SEED) -> tuple[float, float, float]:
    """Mean absolute error a minus b and its 95% week-block bootstrap interval:
    whole weeks (all stations and leads in them) drawn with replacement."""
    diff = (r[f"err_{a}"].abs() - r[f"err_{b}"].abs()).to_numpy()
    point = float(diff.mean())
    keys = pd.Series(list(zip(r["winter"], [week_of(d) for d in r["date"]])))
    codes, uniq = pd.factorize(keys)
    sums = np.bincount(codes, weights=diff, minlength=len(uniq))
    counts = np.bincount(codes, minlength=len(uniq)).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(draws)
    for i in range(draws):
        pick = rng.integers(0, len(uniq), len(uniq))
        stats[i] = sums[pick].sum() / counts[pick].sum()
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return point, float(lo), float(hi)


def summary(r: pd.DataFrame) -> dict:
    out = {"days": int(len(r))}
    truth_snow = r["truth"] >= SNOW_CM
    out["truth_snow_days"] = int(truth_snow.sum())
    for k in METHODS:
        e = r[f"err_{k}"]
        out[k] = {"mae": float(e.abs().mean()), "bias": float(e.mean()),
                  "big_miss": float((e.abs() >= BIG_MISS_CM).mean()),
                  "snow_days_shown": float((r.loc[truth_snow, k] >= SNOW_CM).mean()) if truth_snow.any() else float("nan")}
    return out


def per_station(r: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (cid, w), g in r.groupby(["station", "winter"]):
        rows.append({"station": cid, "winter": w, "days": len(g),
                     **{f"mae_{k}": g[f"err_{k}"].abs().mean() for k in METHODS},
                     "S1_minus_S0": g["err_S1"].abs().mean() - g["err_S0"].abs().mean()})
    return pd.DataFrame(rows)


def verdict(r: pd.DataFrame) -> dict:
    point, lo, hi = bootstrap_diff(r)
    s = summary(r)
    ps = per_station(r)
    worst = ps.loc[ps["S1_minus_S0"].idxmax()] if len(ps) else None
    parts = {
        "interval_below_0": hi < 0,
        "big_miss_not_higher": s["S1"]["big_miss"] <= s["S0"]["big_miss"],
        "no_station_worse_by_0_5": bool((ps["S1_minus_S0"] <= STATION_SLACK_CM).all()) if len(ps) else False,
    }
    return {"primary": {"S1_minus_S0": point, "ci95": [lo, hi]}, "summary": s, "parts": parts,
            "pass": all(parts.values()),
            "worst_station": None if worst is None else {"station": worst["station"], "winter": worst["winter"],
                                                         "S1_minus_S0": float(worst["S1_minus_S0"])}}


def precip_misses(rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Report only: day 3 to 5 shipped precipitation against station truth on
    wet days (truth 1 mm or more): how often the miss is 10 mm or more, and the
    mean error (forecast minus truth) by truth amount and by forecast amount, per winter."""
    r = rows[(rows["lead"] >= 3) & (rows["lead"] <= 5)].dropna(subset=["precip_mm", "truth_pcp"])
    r = r[r["truth_pcp"] >= cs.WET_MM].copy()
    r["err"] = r["precip_mm"] - r["truth_pcp"]
    big = r.groupby(["winter", "lead"]).agg(days=("err", "size"),
                                             miss_10mm=("err", lambda e: (e.abs() >= WET_MISS_MM).mean()),
                                             under_10mm=("err", lambda e: (e <= -WET_MISS_MM).mean()),
                                             over_10mm=("err", lambda e: (e >= WET_MISS_MM).mean())).reset_index()
    tot = r.groupby("winter").agg(days=("err", "size"),
                                  miss_10mm=("err", lambda e: (e.abs() >= WET_MISS_MM).mean()),
                                  under_10mm=("err", lambda e: (e <= -WET_MISS_MM).mean()),
                                  over_10mm=("err", lambda e: (e >= WET_MISS_MM).mean())).reset_index()
    tot["lead"] = "3-5"
    big = pd.concat([big.astype({"lead": str}), tot], ignore_index=True)
    edges = [1, 5, 10, 20, 40, np.inf]
    labels = ["1-5", "5-10", "10-20", "20-40", "40+"]
    out = []
    for by, col in (("truth", "truth_pcp"), ("forecast", "precip_mm")):
        b = pd.cut(r[col], edges, right=False, labels=labels)
        g = r.groupby([r["winter"], b], observed=True)["err"].agg(["size", "mean", "median"]).reset_index()
        g.columns = ["winter", "amount_mm", "days", "mean_error", "median_error"]
        g.insert(0, "binned_by", by)
        out.append(g)
    return big, pd.concat(out, ignore_index=True)


# --- Kitimat, report only (lead request 12 Dec 2026; not in the pass rule) -------
# Kitimat Forest Ave (1064324) reports no TOTAL_SNOW; it reports precipitation
# and snow on the ground. Forecasts for the Kitimat place point (config/places.json),
# as the app shows them. Temperature and precipitation come from the pilot cache
# (data/cache/prev_old to 31 Oct 2025, data/cache/prev after; Previous Runs at the
# same point); only snowfall is downloaded.

KITIMAT = "1064324"
KITIMAT_POINT = (54.0536, -128.6336, 98)


def kitimat_snow_path(winter: str, m: str) -> Path:
    return CACHE / "om" / "kitimat_snowfall" / f"{winter}_{m}.json"


def fetch_kitimat_snowfall(budget: float) -> None:
    from wxc import openmeteo as om
    todo = [(w, m, *model_span(m, span)) for w, span in fetch_spans().items() for m in POOL
            if model_span(m, span) and not kitimat_snow_path(w, m).exists()]
    cost = sum(weighted_cost(len(LEADS), a, b) for *_, a, b in todo)
    print(f"Kitimat snowfall to fetch: {len(todo)} calls, about {cost:.1f} weighted (budget {budget:.0f})")
    if cost > budget:
        raise SystemExit("over budget: nothing fetched")
    recent: list = []
    lat, lon, elev = KITIMAT_POINT
    for w, m, a, b in todo:
        url = om.previous_runs_url(lat, lon, elev, DOCS_IDS.get(m, m), a.isoformat(), b.isoformat(),
                                   leads=LEADS, variables=("snowfall",))
        throttle(recent, weighted_cost(len(LEADS), a, b))
        data = om.get_json(url)
        p = kitimat_snow_path(w, m)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))
    print(om.usage_summary())


def merge_hourly(parts: list[dict], snow: dict) -> dict:
    """One Previous Runs payload: temperature and precipitation from the cached
    parts, snowfall from the download, matched on the hour."""
    h: dict[str, dict] = {}
    for p in parts:
        hh = p["hourly"]
        for i, t in enumerate(hh["time"]):
            row = h.setdefault(t, {})
            for k, v in hh.items():
                if k != "time" and (k.startswith("temperature_2m_previous_day") or k.startswith("precipitation_previous_day")):
                    row[k] = v[i]
    sh = snow["hourly"]
    times = sh["time"]
    out = {"time": times}
    keys = sorted({k for r in h.values() for k in r})
    for k in keys:
        out[k] = [h.get(t, {}).get(k) for t in times]
    for k, v in sh.items():
        if k != "time":
            out[k] = v
    return {"hourly": out}


def load_kitimat_models(pilot_cache: Path) -> dict:
    parts = {m: [json.loads(f.read_text()) for f in (pilot_cache / "prev_old" / f"{m}.json",
                                                      pilot_cache / "prev" / f"{m}.json") if f.exists()]
             for m in POOL}
    models: dict[str, dict[int, list]] = {}
    for w in WINTERS:
        for m in POOL:
            p = kitimat_snow_path(w, m)
            if not p.exists() or not parts[m]:
                continue
            payload = merge_hourly(parts[m], json.loads(p.read_text()))
            for L, d in model_daily(payload).items():
                models.setdefault(m, {}).setdefault(L, []).append(d)
    return {m: {L: pd.concat(v).sort_index().groupby(level=0).last() for L, v in ls.items()}
            for m, ls in models.items()}


def sog_rise(sog: pd.Series, align: str) -> pd.Series:
    """Rise in snow on the ground (cm, rises only; a fall counts as 0).
    "next": snow on day D shows in the next day's reading (a morning reading);
    "same": in the same day's reading (an end-of-day reading)."""
    sog = sog.astype(float)
    d = sog.shift(-1) - sog if align == "next" else sog - sog.shift(1)
    return d.clip(lower=0)


def kitimat_report(obs: pd.DataFrame, models: dict) -> dict:
    m = station_methods(obs, models)
    m["winter"] = [winter_of(d) for d in m["date"]]
    m = m[m["winter"].notna()].copy()
    full = obs.reindex(pd.Index(pd.date_range(min(obs.index), max(obs.index), freq="D").date))
    out = {"forecast_days": int(len(m)), "alignments": {}}
    for align in ("next", "same"):
        rise = sog_rise(full["sog"], align)
        corr = float(pd.concat([rise, full["pcp"]], axis=1).dropna().corr().iloc[0, 1])
        m["truth"] = rise.reindex(m["date"]).to_numpy()
        m["truth_pcp"] = full["pcp"].reindex(m["date"]).to_numpy()
        r = scored(m)
        a = {"corr_rise_vs_station_pcp": corr, "rise": summary(r) if len(r) else None,
             "rise_by_winter": {w: summary(g) for w, g in r.groupby("winter")}}
        # (b) days with the snow on the ground rising 1 cm or more: station water at 1 mm = 1 cm
        b = m.dropna(subset=["truth", "truth_pcp", "S0", "S1"])
        b = b[b["truth"] >= SNOW_CM].copy()
        for k in METHODS:
            b[f"err_{k}"] = b[k] - b["truth_pcp"]
        a["rise_days_vs_water"] = {"days": int(len(b)), "station_water_mean_mm": float(b["truth_pcp"].mean()) if len(b) else None,
                                   "rise_mean_cm": float(b["truth"].mean()) if len(b) else None,
                                   **{k: {"mae": float(b[f"err_{k}"].abs().mean()), "bias": float(b[f"err_{k}"].mean()),
                                          "mean_cm": float(b[k].mean())} for k in METHODS}} if len(b) else {"days": 0}
        out["alignments"][align] = a
    return out


# --- the 16 Dec 2026 Kitimat case (report only) ----------------------------------

CASE_DAY = dt.date(2026, 12, 16)
CASE_ISSUE = dt.date(2026, 12, 12)


def kitimat_case(store: Path | None, now_unix: int | None, kitimat_obs: pd.DataFrame,
                 terrace_obs: pd.DataFrame) -> list[str]:
    """Forecasts saved 12 Dec for 16 Dec (lead 4) against Kitimat Forest Ave
    precipitation and snow on the ground and Terrace A's TOTAL_SNOW. Needs a
    data-branch checkout as of 12 Dec (store, the newest pull before now_unix)
    and the station days 16 and 17 Dec. The HRDPA archive
    (backend/scripts/hrdpa_archive.py) is compared by hand: not wired here."""
    lines = [f"Kitimat case: forecasts issued {CASE_ISSUE} for {CASE_DAY} (lead {(CASE_DAY - CASE_ISSUE).days})."]
    have = CASE_DAY in kitimat_obs.index and pd.notna(kitimat_obs.at[CASE_DAY, "pcp"])
    if not have:
        lines.append(f"No station truth for {CASE_DAY} yet (ECCC climate-daily posts the day after): not scored.")
        return lines
    if store is None or now_unix is None:
        lines.append("Truth is in, but no 12 Dec store was given (--case-store, --case-now): not scored.")
        return lines
    from wxc import nowcast
    from wxc.nowcast import hour_key
    L = (CASE_DAY - CASE_ISSUE).days
    srcs = nowcast.load_sources(store, "kitimat", POOL, now_unix)
    scores = json.loads((store / "kitimat" / "scores.json").read_text())
    st = (scores.get("leads", {}).get(str(L)) or {}).get("pcp", {}).get("sources", {})
    start = dt.datetime.combine(CASE_DAY, dt.time(0)) - dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)
    keys = [hour_key(start + dt.timedelta(hours=k)) for k in range(24)]
    P, S, SH = {}, {}, {}
    for m, s in srcs.items():
        pr = [s["precip"][k] for k in keys if k in s["precip"]]
        sn = [s["snowfall"][k] for k in keys if k in s["snowfall"]]
        if len(pr) >= MIN_HOURS:
            P[m] = sum(pr)
        if len(sn) >= MIN_HOURS:
            S[m] = sum(sn)
        if len(pr) >= 20 and len(sn) >= 20 and sum(pr) >= cs.WET_MM:
            SH[m] = min(1.0, sum(sn) / 0.7 / sum(pr))
    mae = pd.Series({m: v.get("mae") for m, v in st.items()}, dtype=float)
    w = (1.0 / mae).replace([np.inf, -np.inf], np.nan).dropna()
    Pw = pd.Series(P, dtype=float)
    wp = w.reindex(Pw.index).dropna()
    mm = float((Pw[wp.index] * wp).sum() / wp.sum()) if len(wp) else float("nan")
    Sw = pd.Series(S, dtype=float)
    ws = w.reindex(Sw.index).dropna()
    s1 = float((Sw[ws.index] * ws).sum() / ws.sum()) if len(ws) else float("nan")
    chance = int(round(100 * float((Pw >= cs.WET_MM).mean()))) if len(Pw) else None
    day = shipped_day(mm, chance, list(SH.values()), None, None)
    s0 = app_snow_water(day)
    o = kitimat_obs
    rise = sog_rise(o["sog"].reindex(pd.Index(pd.date_range(CASE_DAY - dt.timedelta(days=1),
                                                            CASE_DAY + dt.timedelta(days=1)).date)), "next")
    lines += [f"S0 (shipped, recomputed from the store): {s0:.1f} cm; S1: {s1:.1f} cm; water {day['precip_mm']} mm, "
              f"condition {day['condition']}, snow share {day['snow_share']}.",
              f"Kitimat Forest Ave: precipitation {o.at[CASE_DAY, 'pcp']} mm, snow on the ground rise "
              f"{rise.get(CASE_DAY)} cm (next-morning reading).",
              f"Terrace A TOTAL_SNOW: {terrace_obs['snow'].get(CASE_DAY)} cm."]
    return lines


# --- the run --------------------------------------------------------------------------

def discover() -> tuple[pd.DataFrame, dict]:
    """Every BC station screened by the sample days, its share of winter days
    with TOTAL_SNOW, and whether it meets the 80% rule. Terrace A always listed."""
    samples = {d: sample_day(d) for d in SAMPLE_DAYS}
    meta = bc_stations()
    kitimat = {c for c, p in meta.items() if "KITIMAT" in (p.get("STATION_NAME") or "")}
    ids = sorted(set(candidates(samples)) | {TERRACE_A} | kitimat)
    rows = []
    for cid in ids:
        obs = station_daily(cid)
        p = meta.get(cid, {})
        lat, lon, elev = station_coords(p) if p else (np.nan, np.nan, np.nan)
        share = snow_share_reported(obs)
        rows.append({"climate_id": cid, "name": p.get("STATION_NAME"), "lat": round(lat, 4), "lon": round(lon, 4),
                     "elevation_m": elev, "station_type": p.get("STATION_TYPE"),
                     "hourly_data": p.get("HAS_HOURLY_DATA"), "snow_reported_share": round(share, 3),
                     "daily_last_date": (p.get("DLY_LAST_DATE") or "")[:10],
                     "qualifies": share >= QUALIFY_SHARE})
        cov = {w: hourly_coverage(cid, w) for w in WINTERS} if share >= QUALIFY_SHARE else {}
        for w in WINTERS:
            rows[-1][f"hourly_readings_{w}"] = round(cov[w], 3) if w in cov else None
        rows[-1]["kept"] = bool(cov) and keeps_hourly(cov)
    return pd.DataFrame(rows), meta


def cached_complete(cid: str) -> bool:
    return all(prev_path(c, w, m).exists() for c, w, m, *_ in plan([cid]))


def fmt(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def pct(x):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.1f}%"


def summary_table(s: dict) -> list[str]:
    lines = ["| Method | Mean abs. error, cm (in) | Bias, cm | Big misses (5 cm+) | Truth snow days shown as snow |",
             "|---|---|---|---|---|"]
    for k in METHODS:
        v = s[k]
        lines.append(f"| {k} | {fmt(v['mae'])} ({fmt(v['mae'] / 2.54)}) | {fmt(v['bias'])} | {pct(v['big_miss'])} | "
                     f"{pct(v['snow_days_shown'])} |")
    return lines


def precip_section(rows: pd.DataFrame, where: str, tag: str) -> list[str]:
    """Report only: day 3 to 5 wet-day misses of 10 mm or more and the error by amount."""
    big, bias = precip_misses(rows)
    big.round(3).to_csv(OUT / f"precip_misses_{tag}.csv", index=False)
    bias.round(3).to_csv(OUT / f"precip_bias_{tag}.csv", index=False)
    L = [f"## Report only: day 3 to 5 precipitation misses of 10 mm or more ({where})", "",
         "Wet days (station 1 mm or more), shipped amount (`precip_mm`) against ECCC TOTAL_PRECIPITATION.", "",
         "| Winter | Lead | Wet days | Miss 10 mm+ | Under by 10+ | Over by 10+ |", "|---|---|---|---|---|---|"]
    for x in big.itertuples():
        L.append(f"| {x.winter} | {x.lead} | {x.days} | {pct(x.miss_10mm)} | {pct(x.under_10mm)} | {pct(x.over_10mm)} |")
    L += ["", "Mean error (forecast minus station, mm) by amount, leads 3 to 5. Binned by station amount, "
          "small days look over and big days under even without a habit (the bins select on the truth); "
          "binned by forecast amount is the fairer read of a habit the forecast could correct.", "",
          "| Binned by | Amount, mm | " + " | ".join(f"{w} days | {w} mean | {w} median" for w in WINTERS) + " |",
          "|---|---|" + "---|---|---|" * len(WINTERS)]
    for (by, amt), g in bias.groupby(["binned_by", "amount_mm"], observed=True, sort=False):
        cells = []
        for w in WINTERS:
            x = g[g["winter"] == w]
            cells += ["0", "n/a", "n/a"] if x.empty else [str(int(x["days"].iloc[0])), fmt(x["mean_error"].iloc[0], 1),
                                                           fmt(x["median_error"].iloc[0], 1)]
        L.append(f"| {by} | {amt} | " + " | ".join(cells) + " |")
    return L + [""]


MF = "meteofrance_seamless"


def without_mf(r: pd.DataFrame, rows_nomf: pd.DataFrame) -> dict:
    """Report only: S0 and S1 on the registered scored days with Meteo-France
    left out of every step (weights, chance, share, snowfall)."""
    key = ["station", "date", "lead"]
    j = r.merge(rows_nomf[key + ["S0", "S1", "condition"]], on=key, suffixes=("", "_nomf"))
    out = {"days": int(len(j)), "word_changed": float((j["condition"] != j["condition_nomf"]).mean())}
    for k in ("S0", "S1"):
        for lab, col in (("with", k), ("without", f"{k}_nomf")):
            e = j[col] - j["truth"]
            out[f"{k}_{lab}"] = {"mae": float(e.abs().mean()), "bias": float(e.mean()), "mean_cm": float(j[col].mean()),
                                 "big_miss": float((e.abs() >= BIG_MISS_CM).mean())}
    d_with = (j["S1"] - j["truth"]).abs() - (j["S0"] - j["truth"]).abs()
    d_wo = (j["S1_nomf"] - j["truth"]).abs() - (j["S0_nomf"] - j["truth"]).abs()
    out["S1_minus_S0_with"], out["S1_minus_S0_without"] = float(d_with.mean()), float(d_wo.mean())
    return out


def run(pilot_cache: Path, case_store: Path | None, case_now: int | None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    st, meta = discover()
    st.to_csv(OUT / "stations.csv", index=False)
    qual = st[st["qualifies"]]
    q = st[st["kept"]]
    names = dict(zip(st["climate_id"], st["name"]))
    complete = [c for c in q["climate_id"] if cached_complete(c)]
    missing = [c for c in q["climate_id"] if c not in complete]
    n15 = len(VARIABLES) * len(LEADS)
    cost_missing = sum(weighted_cost(n15, a, b) for *_, a, b in plan(missing))
    L = ["# Snow depth from each model's own snowfall: results",
         "",
         "Pre-registered 12 Dec 2026 in `docs/ALGORITHM.md` (commit 6c5d0cda), before any result; truth set "
         "amended by the lead (b3434b13) to stations on ECCC's 06 to 06 UTC day before any station other than "
         "Terrace A and Kitimat was scored. Written by `backend/scripts/snow_depth.py`; every number below is "
         "that script's output.",
         "",
         f"Stations: {len(qual)} BC stations report TOTAL_SNOW on 80% or more of the {len(winter_days())} winter days; "
         f"{len(q)} of them have an ECCC climate-hourly reading for 80% or more of the winter hours in both "
         f"winters (amendment) and form the truth set (`stations.csv`, columns `hourly_readings_*` and `kept`).",
         ""]
    if not missing and len(q):
        rows_all, rows_nomf, totals = [], [], {}
        wdays = set(winter_days())
        for cid in q["climate_id"]:
            obs, models = station_daily(cid), load_models(cid)
            for m, ls in models.items():
                if 1 in ls:
                    d = ls[1][[x in wdays for x in ls[1].index]]
                    t = totals.setdefault(m, [0.0, 0.0])
                    t[0] += float(d["snow"].sum())
                    t[1] += float(d["pcp"].sum())
            rows_all.append(station_rows(cid, obs, models))
            rows_nomf.append(station_rows(cid, obs, {m: v for m, v in models.items() if m != MF}))
        rows = pd.concat(rows_all, ignore_index=True)
        r = scored(rows)
        v = verdict(r)
        ps = per_station(r)
        ps.insert(1, "name", ps["station"].map(names))
        ps.round(3).to_csv(OUT / "per_station.csv", index=False)
        lo, hi = v["primary"]["ci95"]
        s = v["summary"]
        L += [f"## Verdict: {'PASS' if v['pass'] else 'FAIL'} (keep S0)" if not v["pass"] else "## Verdict: PASS", "",
              f"- Primary: S1 minus S0 mean absolute error {fmt(v['primary']['S1_minus_S0'])} cm "
              f"({fmt(v['primary']['S1_minus_S0'] / 2.54)} in), 95% week-block interval {fmt(lo)} to {fmt(hi)} cm "
              f"({len(r)} scored days, {r['station'].nunique()} stations, leads 1 to 5). Interval entirely below 0: "
              f"{'yes' if v['parts']['interval_below_0'] else 'no'}.",
              f"- Big misses (5 cm or more): S0 {pct(s['S0']['big_miss'])}, S1 {pct(s['S1']['big_miss'])}. "
              f"S1 not higher: {'yes' if v['parts']['big_miss_not_higher'] else 'no'}.",
              f"- No station worse by more than 0.5 cm in either winter: "
              f"{'yes' if v['parts']['no_station_worse_by_0_5'] else 'no'} (largest S1 minus S0: "
              f"{fmt(v['worst_station']['S1_minus_S0'])} cm, {names.get(v['worst_station']['station'])} "
              f"{v['worst_station']['winter']}).",
              f"- Truth snow days (1 cm or more): {s['truth_snow_days']}; shown as snow (1 cm or more): "
              f"S0 {pct(s['S0']['snow_days_shown'])}, S1 {pct(s['S1']['snow_days_shown'])}, S2 {pct(s['S2']['snow_days_shown'])}.",
              ""]
        L += summary_table(s) + [""]
        p2, lo2, hi2 = bootstrap_diff(r, "S2", "S0")
        L += [f"Reference only: S2 minus S0 {fmt(p2)} cm, 95% week-block interval {fmt(lo2)} to {fmt(hi2)} cm."]
        best = min(METHODS, key=lambda k: s[k]["mae"])
        if best == "S2" and hi2 < 0:
            L += ["S2 is better than S0 here. Per the amendment it is not shipped from this test: "
                  "it becomes a new candidate, to be pre-registered and tested on data this test did not use."]
        elif best == "S2":
            L += ["S2's mean absolute error is the lowest of the three, but its interval against S0 includes 0: "
                  "not clearly better than the shipped depth. Per the amendment S2 is never shipped from this test."]
        L.append("")
        L += ["### By winter (all kept stations)", "", "| Winter | Days | S0 | S1 | S2 | S1 minus S0 | Big misses S0 / S1 |",
              "|---|---|---|---|---|---|---|"]
        for w, g in r.groupby("winter"):
            sw = summary(g)
            L.append(f"| {w} | {len(g)} | {fmt(sw['S0']['mae'])} | {fmt(sw['S1']['mae'])} | {fmt(sw['S2']['mae'])} | "
                     f"{fmt(sw['S1']['mae'] - sw['S0']['mae'])} | {pct(sw['S0']['big_miss'])} / {pct(sw['S1']['big_miss'])} |")
        L += ["", "### By lead", "", "| Lead | Days | S0 | S1 | S2 |", "|---|---|---|---|---|"]
        for lead, g in r.groupby("lead"):
            L.append(f"| {lead} | {len(g)} | " + " | ".join(fmt(g[f'err_{k}'].abs().mean()) for k in METHODS) + " |")
        L += ["", "### By station and winter (mean absolute error, cm; `per_station.csv`)", "",
              "| Station | Winter | Days | S0 | S1 | S2 | S1 minus S0 |", "|---|---|---|---|---|---|---|"]
        for x in ps.itertuples():
            flag = " (over 0.5)" if x.S1_minus_S0 > STATION_SLACK_CM else ""
            L.append(f"| {x.name} ({x.station}) | {x.winter} | {x.days} | {fmt(x.mae_S0)} | {fmt(x.mae_S1)} | "
                     f"{fmt(x.mae_S2)} | {fmt(x.S1_minus_S0)}{flag} |")
        L += ["", f"Day words on all {len(rows)} forecast days: " +
              ", ".join(f"{k} {n}" for k, n in rows["condition"].fillna("none").value_counts().items()) + ".", ""]
        L += precip_section(rows, f"all {len(q)} kept stations", "kept")
        mf = without_mf(r, pd.concat(rows_nomf, ignore_index=True))
        (OUT / "meteofrance_note.json").write_text(json.dumps(mf, indent=1) + "\n")
        L += ["## Note, report only: Meteo-France's snowfall", "",
              "Each model's archived day 1 snowfall and precipitation, summed over the winter days at the "
              f"{len(q)} kept stations (a model counts only on days it has data):", "",
              "| Model | Snowfall, cm | Precipitation, mm |", "|---|---|---|"]
        for m in POOL:
            if m in totals:
                L.append(f"| {m} | {totals[m][0]:,.0f} | {totals[m][1]:,.0f} |")
        L += ["", "Same scored days, Meteo-France left out of every step (weights, chance, share, snowfall):", "",
              "| | Mean abs. error, cm | Bias, cm | Mean depth, cm | Big misses |", "|---|---|---|---|---|"]
        for k in ("S0", "S1"):
            for lab in ("with", "without"):
                x = mf[f"{k}_{lab}"]
                L.append(f"| {k} {lab} Meteo-France | {fmt(x['mae'])} | {fmt(x['bias'])} | {fmt(x['mean_cm'])} | {pct(x['big_miss'])} |")
        L += ["", f"S1 minus S0: {fmt(mf['S1_minus_S0_with'])} cm with, {fmt(mf['S1_minus_S0_without'])} cm without. "
              f"The shipped day word changes on {pct(mf['word_changed'])} of the {mf['days']} days.", ""]
    else:
        L += ["## Status: not run (inputs missing)", "",
              f"- {len(complete)} of the {len(q)} kept stations have their archived runs cached; "
              f"the rest cost about {cost_missing:,.0f} weighted Open-Meteo calls.", ""]
    # Kitimat, report only.
    if all(kitimat_snow_path(w, m).exists() for w, span in fetch_spans().items() for m in POOL if model_span(m, span)) \
            and (pilot_cache / "prev").exists():
        kr = kitimat_report(station_daily(KITIMAT), load_kitimat_models(pilot_cache))
        (OUT / "kitimat_report.json").write_text(json.dumps(kr, indent=1, default=float) + "\n")
        L += ["## Report only: Kitimat (Kitimat Forest Ave 1064324, lead request 12 Dec 2026)", "",
              "Not in the primary measure or the pass rule. Forest Ave reports no TOTAL_SNOW, and no other Kitimat "
              "ECCC station reported it in either winter: every station named Kitimat is in `stations.csv` "
              "at 0% (Kitimat Townsite's daily record ends 31 Aug 2022, Kitimat Hatchery's 17 Jul 2024). Forecasts are for the Kitimat place point the app uses. "
              "Truth (a) is the day's rise in snow on the ground (rises only). Settling, melt and rain on snow "
              "make this an undercount of new snow, most of all near 0 °C (32 °F). Truth (b) is the station's "
              "precipitation on days the snow on the ground rose 1 cm or more, at 1 mm = 1 cm.", ""]
        for align, a in kr["alignments"].items():
            lab = "next morning's reading" if align == "next" else "same day's reading"
            L += [f"### Rise counted from the {lab} (correlation of rise with station precipitation "
                  f"{fmt(a['corr_rise_vs_station_pcp'])})", ""]
            if a["rise"]:
                L += [f"(a) against the rise, {a['rise']['days']} scored days:", ""] + summary_table(a["rise"]) + [""]
                for w, s in a["rise_by_winter"].items():
                    L.append(f"- {w}: {s['days']} days; mean abs. error S0 {fmt(s['S0']['mae'])}, "
                             f"S1 {fmt(s['S1']['mae'])}, S2 {fmt(s['S2']['mae'])} cm.")
                L.append("")
            b = a["rise_days_vs_water"]
            if b.get("days"):
                L += [f"(b) {b['days']} days with a rise of 1 cm or more: station water {fmt(b['station_water_mean_mm'], 1)} mm "
                      f"and rise {fmt(b['rise_mean_cm'], 1)} cm on average.", "",
                      "| Method | Mean forecast, cm | Mean abs. error vs water, cm | Bias vs water, cm |", "|---|---|---|---|"]
                for k in METHODS:
                    L.append(f"| {k} | {fmt(b[k]['mean_cm'])} | {fmt(b[k]['mae'])} | {fmt(b[k]['bias'])} |")
                L.append("")
    L += ["## Report only: the 16 Dec 2026 Kitimat case", ""]
    L += ["- " + x for x in kitimat_case(case_store, case_now, station_daily(KITIMAT), station_daily(TERRACE_A))] + [""]
    L += ["## Climate day check", "",
          "Ours: 06 UTC to 06 UTC (`backend/wxc/daily.py` `CLIMATE_DAY_OFFSET_H = -6`). ECCC's glossary "
          "(https://climate.weather.gc.ca/glossary_e.html, page modified 2026-11-30, read 11 Dec 2026): the "
          "climatological day runs from the 0601 UTC observation to the 0600 UTC observation; for 24-hour "
          "stations total precipitation ends at 0600Z the next day. Matches ours. For sites with two "
          "observations a day, a day's snowfall is that afternoon's reading plus the next morning's (morning to "
          "morning local, several hours after 06 UTC); for once-a-day sites the calendar day applies. So the day "
          "matches at stations that observe around the clock and is offset by several hours at the others. The "
          f"amendment keeps the {len(q)} stations with a climate-hourly reading for 80% or more of the winter "
          "hours in both winters.", ""]
    L += ["## Inputs and counts", "",
          f"- ECCC requests this run (new, not cached): {eccc_requests[0]}. Cached under `data/cache/snow_depth/eccc/`.",
          f"- Station screen: {len(SAMPLE_DAYS)} sample days (the 15th of each winter month); a station reporting "
          f"TOTAL_SNOW on {SAMPLE_MIN} or more was checked on every day. {len(st)} stations checked, {len(qual)} qualify, "
          f"{len(q)} kept by the amendment (`stations.csv`). Climate-hourly: one count request per qualifying station "
          "and winter, the full hours only where the count could reach 80% (cached under `data/cache/snow_depth/eccc/hourly/`).",
          "- Open-Meteo Previous Runs (https://open-meteo.com/en/docs/previous-runs-api): archived runs only, "
          "`_previous_dayN` = the run made N days before. Snowfall archive gaps seen: ECMWF AIFS has no snowfall; "
          "NOAA GFS has no snowfall in winter 2024-25; ECMWF IFS starts 1 Oct 2025; Meteo-France has days 1 to 3 only.",
          "- S1 where a model has precipitation but no snowfall: that model is left out and the precipitation "
          "weights of the others are renormalised (as the shipped amount does for a missing model).",
          "- S2 with no consensus temperature: 10 to 1 (S0's ratio).", ""]
    (OUT / "results.md").write_text("\n".join(L))
    print("\n".join(L))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--discover", action="store_true")
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--fetch", nargs="*", metavar="CLIMATE_ID",
                    help="download archived runs for these stations (default: every qualifying station)")
    ap.add_argument("--fetch-kitimat", action="store_true")
    ap.add_argument("--budget", type=float, default=0.0, help="refuse a fetch above this many weighted calls")
    ap.add_argument("--spent", action="append", default=[], metavar="YYYY-MM-DDTHH=COST",
                    help="weighted calls already used from this machine in that UTC hour (for the pacer)")
    ap.add_argument("--pilot-cache", type=Path, default=ROOT / "data" / "cache")
    ap.add_argument("--case-store", type=Path)
    ap.add_argument("--case-now", type=int)
    a = ap.parse_args(argv)
    if a.discover or a.cost:
        st, _ = discover()
        q = st[st["kept"]]
        print(st.to_string(index=False))
        todo = [c for c in q["climate_id"] if not cached_complete(c)]
        print(f"{int(st['qualifies'].sum())} qualify, {len(q)} kept (amendment); {len(todo)} not cached; fetch cost about "
              f"{sum(weighted_cost(len(VARIABLES) * len(LEADS), x, y) for *_, x, y in plan(todo)):,.1f} weighted calls")
    elif a.fetch is not None:
        st, meta = discover()
        ids = a.fetch or list(st[st["kept"]]["climate_id"])
        spent = {k: float(v) for k, v in (x.split("=") for x in a.spent)}
        fetch_models(ids, meta, a.budget, Pacer(spent))
    elif a.fetch_kitimat:
        fetch_kitimat_snowfall(a.budget)
    else:
        run(a.pilot_cache, a.case_store, a.case_now)


if __name__ == "__main__":
    main()
