"""ECCC's public city forecast, scored in the shadow (owner decision 30 Nov 2026).

Why: on 30 Nov 2026 ECCC's 5 AM forecast for Kitimat named snow (2 cm), north
wind 20 km/h gusting 40 and a wind chill of -9 while every model we blend
showed no snow and light wind. This module finds out, on the same issue times
and the same station, whether ECCC's human forecast beats our Consensus at the
place. Zero weight: nothing here is published, shown in the app or used by
the blend. A verdict needs VERDICT_DAYS days (about 29 Jan 2027 for Kitimat)
and then a backtest before ECCC could join the blend (CLAUDE.md).

Inputs (nothing is downloaded):
- data/store/eccc_forecast_log/<site>/*.jsonl: every ECCC issue, with the
  XML's structured values (backend/wxc/citypage.py, log_forecast).
- data/store/<place>/issue_ledger.jsonl: what we published at the two fixed
  issue times a day (backend/wxc/publish.py, ledger_line).
- data/store/<place>/history/eccc_daily_<id>.json: the station's daily high,
  low and precipitation (the nightly's own download, the same truth score.py
  uses for the Consensus).
- data/store/<place>/swob/: the station's hourly records, for wind.

Pairing: for each ledger line, the ECCC issue we had read by the ledger
line's own publish time (the newest log line with fetched_at at or before it,
an amendment included), if it was issued at most MAX_ISSUE_GAP_H earlier.
Both are scored on the same target days and leads, on the days where both
have a value and the station has one.

Mapping ECCC's periods onto our climate day (CLIMATE_DAY_OFFSET_H = -6: day D
runs from D 06:00 UTC to D+1 06:00 UTC; at Kitimat's UTC-7 that is 23:00 the
evening before to 23:00 local). Each period gets its date from its weekday
label (citypage.period_dates, the same rule the fog lines use) and a window of
local hours: a day period 06:00 to 18:00, a night period 18:00 to 06:00 the
next morning, converted to UTC with the issue's own UTC offset. Then, for
climate day D:
- High: the "high" temperature of the day period whose midday (12:00 local)
  falls in D (at UTC-7 and UTC-8: the day period dated D, all 12 hours inside
  D). None if that period gives no high (for example only a falling
  temperature, class "low").
- Low: the "low" temperature of the night period whose end (06:00 local, the
  morning, when lows usually come) falls in D (at UTC-7: the night dated D-1,
  whose last 7 hours are inside D; its first 5 hours, 18:00 to 23:00 local,
  belong to D-1). None if that period gives no low (rising temperature).
- Precipitation: each overlapping period's stated accumulation, times the
  share of its 12 hours inside D (at UTC-7: 7/12 of night D-1, all of day D,
  5/12 of night D), summed. Snow in cm becomes water with the rule the app
  already uses (backend/wxc/nowcast.py, snow_share: 0.7 cm of snow per mm of
  water, so mm = cm / 0.7); amounts in mm count as they are. A period that
  expects precipitation (a stated chance, or an icon ECCC uses for
  precipitation) but states no amount makes the day unknown (None): ECCC only
  states amounts above a threshold. A period that expects none adds 0. Days
  not fully covered by the forecast's periods are unknown.
- Chance of precipitation: the larger chance of the two periods above (the
  night ending in D and the day period of D; at UTC-7 they hold 19 of D's 24
  hours); unknown when either is missing. A period's chance is
  ECCC's pop when stated; otherwise 100% when its icon is a precipitation icon
  (ECCC states precipitation without a percent when it expects it) and 0%
  when it is not. Scored with the Brier score against wet = 1 mm or more
  (consensus.WET_MM), as for the Consensus; ECCC's chance itself means 0.2 mm
  or more (ECCC glossary), which this does not correct for.
- Wind (best effort): the largest stated sustained speed in those two
  periods, against the station's largest hourly mean
  wind over D (at least MIN_WIND_HOURS hours). ECCC states wind only when it
  is not light; a day with no stated wind is not scored for ECCC (counted in
  `wind_not_stated`). Our own value is the ledger's peak hourly wind.

Before our ledger (owner decision 30 Nov 2026): the issue ledger starts
27 Nov 2026, but the forecast log holds ECCC issues from earlier (recovered
from the MSC Datamart's dated folders). Those are scored alone against the
same station at the ledger's own slot times (13:00 UTC morning, 01:00 UTC
evening, each with the issue date the ledger would give it), with the issue
read by the slot's start: rows with ledger = False and no Consensus values.
They are summarised apart ("before_ledger") and never enter the paired
numbers or the verdict date, which counts from the first ledger line paired
with an ECCC issue.

Outputs: data/store/<place>/eccc_shadow.csv (one row per ledger line or
earlier slot, lead and target day) and eccc_shadow.json (summary by slot and
lead). Numbers only from LIVE_MIN_DAYS days, as for our own live record.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import time
from pathlib import Path

import pandas as pd

from . import townblend as tb
from . import citypage as cp
from . import consensus as cs
from . import eccc
from . import swob_archive as sa
from .daily import CLIMATE_DAY_OFFSET_H
from .refresh import _write_json, iso
from .publish import EVENING_UTC_HOUR, MORNING_UTC_HOUR, issue_date_at
from .score import LEDGER, LEDGER_SLOTS, LIVE_MIN_DAYS

FORMAT = 1
SNOW_CM_PER_MM = 0.7    # backend/wxc/nowcast.py snow_share
PERIOD_H = 12
DAY_START_LOCAL_H, NIGHT_START_LOCAL_H = 6, 18
MAX_ISSUE_GAP_H = 18    # the ECCC issue must be at most this much older than our ledger line
MIN_WIND_HOURS = 20
VERDICT_DAYS = 60
LEADS = range(1, 7)     # ECCC's city forecast reaches about 6 days
# ECCC forecast icon codes that stand for precipitation (forecast_conditions_icon_code_descriptions_e.csv,
# https://collaboration.cmc.ec.gc.ca/cmc/cmos/public_doc/msc-data/citypage-weather/, checked 30 Nov 2026).
PRECIP_ICONS = frozenset({6, 7, 8, 9, 12, 13, 14, 15, 16, 17, 18, 19, 27, 28, 36, 37, 38, 39, 40})
CSV = "eccc_shadow.csv"
SUMMARY = "eccc_shadow.json"
COLS = ["ledger", "slot", "slot_start", "ledger_issued_at", "eccc_issued_at", "eccc_amendment", "lead", "target_date",
        "ours_high", "eccc_high", "obs_high", "ours_low", "eccc_low", "obs_low",
        "ours_precip_mm", "eccc_precip_mm", "obs_precip", "ours_chance", "eccc_chance", "eccc_chance_stated",
        "ours_wind", "eccc_wind", "obs_wind"]


def _t(stamp: str) -> dt.datetime:
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def climate_day_bounds(day: dt.date) -> tuple[dt.datetime, dt.datetime]:
    start = dt.datetime.combine(day, dt.time(), dt.timezone.utc) - dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)
    return start, start + dt.timedelta(hours=24)


def _climate_date(t: dt.datetime) -> dt.date:
    return (t + dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)).date()


def period_spans(line: dict) -> list[tuple[dict, bool, dt.datetime, dt.datetime]]:
    """(period, is_night, start UTC, end UTC) for every period with a date."""
    if line.get("utc_offset_h") is None or not line.get("issued_at"):
        return []
    tz = dt.timezone(dt.timedelta(hours=line["utc_offset_h"]))
    periods = line.get("periods") or []
    out = []
    for p, when in zip(periods, cp.period_dates(periods, _t(line["issued_at"]).astimezone(tz).date())):
        if when is None:
            continue
        day, night = when
        start = dt.datetime.combine(day, dt.time(NIGHT_START_LOCAL_H if night else DAY_START_LOCAL_H), tz)
        out.append((p, night, start.astimezone(dt.timezone.utc),
                    (start + dt.timedelta(hours=PERIOD_H)).astimezone(dt.timezone.utc)))
    return out


def _overlap_h(a0, a1, b0, b1) -> float:
    return max(0.0, (min(a1, b1) - max(a0, b0)).total_seconds() / 3600)


def _temp(p: dict, cls: str):
    return next((t.get("value") for t in p.get("temperatures") or [] if t.get("class") == cls), None)


def _icon(p: dict) -> int | None:
    try:
        return int(p.get("icon"))
    except (TypeError, ValueError):
        return None


def expects_precip(p: dict) -> bool:
    return p.get("pop") is not None or _icon(p) in PRECIP_ICONS


def chance(p: dict) -> float:
    """A period's chance of precipitation, 0 to 100 (rule in the module notes)."""
    if p.get("pop") is not None:
        return float(p["pop"])
    return 100.0 if _icon(p) in PRECIP_ICONS else 0.0


def amount_mm(p: dict) -> float | None:
    """Water in mm the period states; 0 when it expects none; None when it
    expects precipitation but states no amount."""
    acc = (p.get("precip") or {}).get("accumulation") or []
    total, any_amount = 0.0, False
    for a in acc:
        v = a.get("amount")
        if not isinstance(v, (int, float)):
            continue
        any_amount = True
        units = (a.get("units") or "").lower()
        total += v / SNOW_CM_PER_MM if units == "cm" else v if units == "mm" else math.nan
    if any_amount:
        return None if math.isnan(total) else total
    return None if expects_precip(p) else 0.0


def _wind(p: dict) -> float | None:
    speeds = [w.get("speed") for w in p.get("winds") or [] if isinstance(w.get("speed"), (int, float))]
    return max(speeds) if speeds else None


def day_values(line: dict) -> dict[dt.date, dict]:
    """ECCC's values for each climate day the issue's periods touch."""
    spans = period_spans(line)
    if not spans:
        return {}
    out = {}
    day = _climate_date(spans[0][2])
    last = _climate_date(spans[-1][3] - dt.timedelta(seconds=1))
    while day <= last:
        c0, c1 = climate_day_bounds(day)
        ov = [(p, night, _overlap_h(a, b, c0, c1)) for p, night, a, b in spans]
        ov = [x for x in ov if x[2] > 0]
        covered = sum(h for _, _, h in ov) >= 24 - 1e-6
        mid = next((p for p, night, a, b in spans if not night and c0 <= a + (b - a) / 2 < c1), None)
        end = next((p for p, night, a, b in spans if night and c0 < b <= c1), None)
        high = _temp(mid, "high") if mid else None
        low = _temp(end, "low") if end else None
        precip = None
        if covered:
            parts = [(amount_mm(p), h) for p, _, h in ov]
            if all(a is not None for a, _ in parts):
                precip = round(sum(a * h / PERIOD_H for a, h in parts), 2)
        major = [p for p in (end, mid) if p is not None]
        pop = max(chance(p) for p in major) if len(major) == 2 else None
        winds = [w for w in (_wind(p) for p in major) if w is not None]
        out[day] = {"high": high, "low": low, "precip_mm": precip, "chance": pop,
                    "chance_stated": any(p.get("pop") is not None for p in major),
                    "wind_kmh": max(winds) if winds else None}
        day += dt.timedelta(days=1)
    return out


# --- truth ----------------------------------------------------------------------

def station_daily(store: Path, place: dict) -> pd.DataFrame | None:
    p = store / place["id"] / "history" / f"eccc_daily_{place['truth']['climate_id']}.json"
    try:
        return eccc.parse_daily(json.loads(p.read_text())) if p.exists() else None
    except Exception:
        return None


def station_wind(store: Path, place_id: str) -> dict[dt.date, float]:
    """Largest hourly mean wind (km/h, avg_wnd_spd_10m_pst1hr) per climate day
    with at least MIN_WIND_HOURS hourly records (hour-ending times)."""
    fields = sa.load_fields(store, place_id)
    by_day: dict[dt.date, list[float]] = {}
    for path in sorted(sa.folder(store, place_id).glob("hourly-*.jsonl")):
        for t, rec in sa.read_month(path).items():
            props, _ = sa.expand(rec, fields)
            v = props.get("avg_wnd_spd_10m_pst1hr")
            if not isinstance(v, (int, float)) or props.get("avg_wnd_spd_10m_pst1hr-uom", "km/h") != "km/h":
                continue
            when = _t(t) - dt.timedelta(minutes=1)  # hour ending at t belongs to the day holding t - 1 min
            by_day.setdefault(_climate_date(when), []).append(float(v))
    return {d: max(v) for d, v in by_day.items() if len(v) >= MIN_WIND_HOURS}


# --- pairing and scoring --------------------------------------------------------

def _lines(path: Path) -> list[dict]:
    out = []
    if path.exists():
        for x in path.read_text().splitlines():
            try:
                out.append(json.loads(x))
            except ValueError:
                continue
    return out


def issue_for(log: list[dict], when: dt.datetime) -> dict | None:
    """The ECCC issue we had read by `when` (newest fetched_at at or before
    it), if issued at most MAX_ISSUE_GAP_H before `when`."""
    seen = [x for x in log if x.get("fetched_at") and _t(x["fetched_at"]) <= when
            and _t(x["issued_at"]) <= when]
    if not seen:
        return None
    best = max(seen, key=lambda x: (_t(x["fetched_at"]), _t(x["issued_at"]), x.get("amendment", 0)))
    return best if (when - _t(best["issued_at"])).total_seconds() <= MAX_ISSUE_GAP_H * 3600 else None


def _num(x):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def slots_before_ledger(log: list[dict], ledger: list[dict], now: dt.datetime) -> list[dict]:
    """The ledger's slot times from the first logged ECCC issue up to the
    first ledger line (or `now` when there is none): (slot, slot start,
    issue date) as the ledger would have written them."""
    if not log:
        return []
    first = min(_t(x["issued_at"]) for x in log)
    end = min((_t(x["slot_start"]) for x in ledger), default=now)
    out = []
    day = first.date()
    while True:
        for slot, hour in (("evening", EVENING_UTC_HOUR), ("morning", MORNING_UTC_HOUR)):
            start = dt.datetime.combine(day, dt.time(hour), dt.timezone.utc)
            if first <= start < end and start <= now:
                out.append({"slot": slot, "slot_start": iso(int(start.timestamp())),
                            "issue_date": issue_date_at(int(start.timestamp())).isoformat()})
        day += dt.timedelta(days=1)
        if dt.datetime.combine(day, dt.time(), dt.timezone.utc) >= min(end, now):
            return out


def rows(store: Path, place: dict, obs: pd.DataFrame | None, wind: dict,
         now: dt.datetime | None = None) -> pd.DataFrame:
    site = (place.get("eccc_city_forecast") or {}).get("site")
    log = cp.read_log(store, site) if site else []
    cache: dict[int, dict] = {}
    out = []
    ledger = _lines(store / place["id"] / LEDGER)
    now = now or dt.datetime.now(dt.timezone.utc)
    earlier = [{**x, "issued_at": None, "days": [[L, None, None, None, None] for L in LEADS], "ledger": False}
               for x in slots_before_ledger(log, ledger, now)]
    for led in earlier + ledger:
        paired = led.get("ledger", True)
        e = issue_for(log, _t(led["issued_at"] if paired else led["slot_start"]))
        if e is None:
            continue
        values = cache.setdefault(id(e), day_values(e))
        issue = dt.date.fromisoformat(led["issue_date"])
        winds = ((led.get("weather") or {}).get("wind_max_kmh")) or []
        for i, (lead, high, low, mm, ch, *_rest) in enumerate(led["days"]):
            if lead not in LEADS:
                continue
            target = issue + dt.timedelta(days=lead)
            v = values.get(target)
            if v is None:
                continue
            o = obs.loc[target] if obs is not None and target in obs.index else None
            out.append({"ledger": paired, "slot": led["slot"], "slot_start": led["slot_start"],
                        "ledger_issued_at": led["issued_at"],
                        "eccc_issued_at": e["issued_at"], "eccc_amendment": e.get("amendment", 0),
                        "lead": lead, "target_date": target,
                        "ours_high": high, "eccc_high": v["high"], "obs_high": _num(o["tmax"]) if o is not None else None,
                        "ours_low": low, "eccc_low": v["low"], "obs_low": _num(o["tmin"]) if o is not None else None,
                        "ours_precip_mm": mm, "eccc_precip_mm": v["precip_mm"],
                        "obs_precip": _num(o["pcp"]) if o is not None else None,
                        "ours_chance": ch, "eccc_chance": v["chance"], "eccc_chance_stated": v["chance_stated"],
                        "ours_wind": winds[i] if i < len(winds) else None, "eccc_wind": v["wind_kmh"],
                        "obs_wind": wind.get(target)})
    return pd.DataFrame(out, columns=COLS)


def _paired(x: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    return x[cols].apply(pd.to_numeric, errors="coerce").dropna()


def _pair_mae(x: pd.DataFrame, ours: str, theirs: str, truth: str) -> dict:
    d = _paired(x, [ours, theirs, truth])
    enough = len(d) >= LIVE_MIN_DAYS
    return {"days": int(len(d)),
            "ours_mae": round(float((d[ours] - d[truth]).abs().mean()), 3) if enough else None,
            "eccc_mae": round(float((d[theirs] - d[truth]).abs().mean()), 3) if enough else None}


def _mae(x: pd.DataFrame, theirs: str, truth: str) -> dict:
    d = _paired(x, [theirs, truth])
    enough = len(d) >= LIVE_MIN_DAYS
    return {"days": int(len(d)), "eccc_mae": round(float((d[theirs] - d[truth]).abs().mean()), 3) if enough else None}


def summary_alone(r: pd.DataFrame) -> dict:
    """ECCC alone at the ledger's slot times before the ledger starts."""
    out = {}
    for slot in LEDGER_SLOTS:
        s = r[r["slot"] == slot] if len(r) else r
        leads = {}
        for lead in LEADS:
            x = s[s["lead"] == lead] if len(s) else s
            if not len(x):
                leads[str(lead)] = {"days": 0}
                continue
            c = _paired(x, ["eccc_chance", "obs_precip"])
            wet = (c["obs_precip"] >= cs.WET_MM).astype(float)
            leads[str(lead)] = {
                "days": int(x["target_date"].nunique()),
                "high": _mae(x, "eccc_high", "obs_high"), "low": _mae(x, "eccc_low", "obs_low"),
                "precip": _mae(x, "eccc_precip_mm", "obs_precip"),
                "chance": {"days": int(len(c)),
                           "eccc_brier": round(float(((c["eccc_chance"] / 100 - wet) ** 2).mean()), 4)
                           if len(c) >= LIVE_MIN_DAYS else None},
                "wind": {**_mae(x, "eccc_wind", "obs_wind"), "wind_not_stated": int(x["eccc_wind"].isna().sum())}}
        out[slot] = leads
    return out


def summary(r: pd.DataFrame) -> dict:
    out = {}
    for slot in LEDGER_SLOTS:
        s = r[r["slot"] == slot] if len(r) else r
        leads = {}
        for lead in LEADS:
            x = s[s["lead"] == lead] if len(s) else s
            if not len(x):
                leads[str(lead)] = {"days": 0}
                continue
            e = {"days": int(x["target_date"].nunique()),
                 "high": _pair_mae(x, "ours_high", "eccc_high", "obs_high"),
                 "low": _pair_mae(x, "ours_low", "eccc_low", "obs_low"),
                 "precip": _pair_mae(x, "ours_precip_mm", "eccc_precip_mm", "obs_precip"),
                 "wind": {**_pair_mae(x, "ours_wind", "eccc_wind", "obs_wind"),
                          "wind_not_stated": int(x["eccc_wind"].isna().sum())}}
            c = _paired(x, ["ours_chance", "eccc_chance", "obs_precip"])
            wet = (c["obs_precip"] >= cs.WET_MM).astype(float)
            enough = len(c) >= LIVE_MIN_DAYS
            e["chance"] = {"days": int(len(c)),
                           "ours_brier": round(float(((c["ours_chance"] / 100 - wet) ** 2).mean()), 4) if enough else None,
                           "eccc_brier": round(float(((c["eccc_chance"] / 100 - wet) ** 2).mean()), 4) if enough else None,
                           "eccc_chance_stated_days": int(x["eccc_chance_stated"].fillna(False).astype(bool).sum())}
            leads[str(lead)] = e
        out[slot] = leads
    return out


def score(store: Path, place: dict, now: int | None = None) -> dict | None:
    """Write eccc_shadow.csv and eccc_shadow.json for a place with a truth
    station and a city page. None when there is nothing to score yet."""
    if not place.get("truth") or not place.get("eccc_city_forecast") or tb.nearby_station(place):
        return None
    now = int(time.time() if now is None else now)
    site = place["eccc_city_forecast"]["site"]
    log = cp.read_log(store, site)
    if not log:
        return None
    r = rows(store, place, station_daily(store, place), station_wind(store, place["id"]),
             now=dt.datetime.fromtimestamp(now, dt.timezone.utc))
    first = min((_t(x["issued_at"]) for x in log), default=None)
    led = r[r["ledger"].astype(bool)] if len(r) else r
    alone = r[~r["ledger"].astype(bool)] if len(r) else r
    first_paired = _t(led["ledger_issued_at"].min()) if len(led) else None
    paired_days = int(led.dropna(subset=["obs_high"])["target_date"].nunique()) if len(led) else 0
    out = {"format": FORMAT, "computed_at": iso(now), "place": place["id"], "site": site,
           "status": "shadow", "weight": 0, "published": False,
           "verdict": None, "verdict_needs_days": VERDICT_DAYS,
           "verdict_earliest": ((first_paired.date() + dt.timedelta(days=VERDICT_DAYS)).isoformat()
                                if first_paired else None),
           "verdict_counts_from": "the first ledger line paired with an ECCC issue",
           "min_days_for_a_number": LIVE_MIN_DAYS,
           "issues_logged": len(log), "first_issue": iso(int(first.timestamp())) if first else None,
           "target_days_with_station_data": paired_days,
           "truth": f"{place['truth']['station']} (ECCC daily; hourly records for wind)",
           "method": "backend/wxc/eccc_shadow.py (module notes): climate day 06 to 06 UTC; ECCC periods by overlap",
           "slots": summary(led),
           "before_ledger": {
               "note": ("ECCC alone at the ledger's slot times before our issue ledger starts: no Consensus "
                        "to compare, never in the paired numbers or the verdict"),
               "slot_times": int(alone["slot_start"].nunique()) if len(alone) else 0,
               "target_days_with_station_data": (int(alone.dropna(subset=["obs_high"])["target_date"].nunique())
                                                 if len(alone) else 0),
               "slots": summary_alone(alone)}}
    r.to_csv(store / place["id"] / CSV, index=False)
    _write_json(store / place["id"] / SUMMARY, out)
    return out
