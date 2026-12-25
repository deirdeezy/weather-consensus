"""Publish: the latest Consensus for one place as a small public JSON file.

Inputs (all under data/store/<place>/):
- scores.json (nightly, backend/wxc/score.py): habit fixes and errors per
  source, lead and variable, as known on its issue date.
- state.json and the raw pulls it points to (hourly, backend/wxc/refresh.py):
  the newest run of every deterministic source.
- history/normal_records_<id>.json: the 1991 to 2020 normal (days 8 to 14).
  Its high and low are also published for every day ("normal" in each day
  and the "normals" block; to-do 34): the same values the forecast uses as a
  source, shown for comparison only.
- eccc_forecast.json (obs.py, backend/wxc/citypage.py): Environment Canada's
  public city forecast, for the "fog" block: each period whose text names
  fog or mist, and fog advisories, as ECCC sent them (to-do 35); and for the
  "alerts" block every event on the city page, as sent, with
  eccc_checked.json (when the city page was last checked) for its freshness
  (owner decision 30 Nov 2026).
- now.json (hourly, backend/wxc/obs.py): the latest station observation, for
  places with an approved station only. Published in "now" as is, plus
  "condition" and "basis" (backend/wxc/nowcast.py: measured first, the
  forecast's current hour only for cloud).
- sky/models.jsonl and sky/truth.jsonl of the four starting places and
  data/store/sky/trial.json (backend/scripts/sky_nightly.py, sky_trial.py):
  the live sky word for days 1 to 3 on dry days (backend/wxc/sky_habit.py,
  pre-registered in docs/ALGORITHM.md, owner approved 11 Dec 2026), unless the
  trial switched back. Each publish writes sky/latest.json with the published
  and the shipped word for the nightly trial.
- data/backtest/<place>.json (in the repo, backend/scripts/backtest.py): the
  backtest numbers, published as their own file public/backtest/<place>.json
  (they change only when the backtest is run again); the place file carries
  a small pointer, "backtest_file" (path, SHA-256, bytes).

Also appends to data/store/<place>/now_log.jsonl what "now" said and a
shadow 6-hour strip (backend/wxc/nowcast.py; not published). Also writes
data/store/<place>/consensus_log.jsonl: one line per issue date
with what we published (our own live record, scored nightly by score.py),
and appends to issue_ledger.jsonl what was published at two fixed issue
times a day (the first publish from 13:00 UTC and from 01:00 UTC): values,
weights and each source's run time, so the live record can be scored at a
fixed lead time as well as at the last publish of the day.

Output: public/<place>.json, described in docs/JSON_SCHEMA.md and checked
against docs/place-v1.schema.json by the tests.

Method: the same code the backtest checks (consensus.blend, certainty.certainty)
with the rules in docs/ALGORITHM.md. Day N is the ECCC climate day N days
after the issue date (lead N), as in the backtest. Ensembles get no weight.

Nothing local goes into the file: no paths, no URLs we called, no machine
names. Only place data from config/places.json, forecast numbers and credits.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .places import UNVERIFIED, plain
from . import certainty as cert
from . import consensus as cs
from . import eccc
from . import horizon as hz
from . import hourly as hr
from . import noaa, noaa_obs
from . import bcair, citypage, geomet_alerts, nowblend, nowcast, obs, placeday, sky
from . import sky_habit as sh
from . import sky_store
from . import townblend as tb
from .daily import CLIMATE_DAY_OFFSET_H, SKY, hourly_means
from .region import is_us
from .refresh import _write_json, iso, load_state, refusal_logger
from .score import ALL_LEADS, LEDGER, LIVE_MIN_DAYS, NORMAL, WEATHER_SLOPES, _daily_from_pull, _read

SCHEMA_VERSION = 1
STALE_AFTER_H = 6     # no new pull for this long: stale (CLAUDE.md, reliability)
LATE_RUN_H = 24       # a source whose newest run is this much older than the
                      # newest run of any source is late: its share goes to the rest
NORMAL_LABEL = "1991 to 2020 normal"
NORMALS_METHOD = ("Mean of the station's daily highs and lows on the 15 calendar days centred on the "
                  "date, 1991 to 2020 (ECCC daily climate records). The same normal the forecast uses "
                  "as one more source from day 8.")
OPEN_METEO = {"text": "Weather data by Open-Meteo.com",
              "licence": "CC BY 4.0",
              "url": "https://open-meteo.com/",
              "licence_url": "https://creativecommons.org/licenses/by/4.0/"}
ECCC_ARCHIVE = {"text": tb.ECCC_ARCHIVE_CREDIT,
                "licence": "Open Government Licence – Canada",
                "url": "https://open.canada.ca/data/en/dataset/5f963c2d-d4ed-5a79-8a31-c9c582ca5098",
                "licence_url": "https://open.canada.ca/en/open-government-licence-canada"}
ECCC = {"text": eccc.CREDIT,
        "licence": "ECCC Data Servers End-use Licence",
        "url": "https://eccc-msc.github.io/open-data/licence/readme_en/",
        "licence_url": "https://eccc-msc.github.io/open-data/licence/readme_en/"}
NOAA = {"text": noaa.CREDIT,
        "licence": "Public Domain (US Government work)",
        "url": "https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily",
        "licence_url": "https://www.noaa.gov/disclaimer"}


def issue_date_at(now: int, zone: str | None = None) -> dt.date:
    return placeday.date_at(dt.datetime.fromtimestamp(now, dt.timezone.utc).replace(tzinfo=None), zone)


def _r(x, nd: int):
    if x is None:
        return None
    x = float(x)
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def _pct(p):
    p = _r(p, 6)
    return None if p is None else int(round(100 * p))


def _certainty_pct(p):
    v = _pct(p)
    return None if v is None else min(v, cert.MAX_PCT)


# --- inputs from the store ----------------------------------------------------

def load_pulls(store: Path, place_id: str, pool: list[str], log=None, *, hour_ending_rain: bool = False) -> dict:
    """Newest saved pull of every deterministic source: daily values, run and
    fetch time (Unix seconds), and its daily mean cloud, wind and humidity (rule T1)."""
    state = load_state(store, place_id)
    out = {}
    for m in pool:
        s = state.get(m)
        if not s:
            continue
        try:
            rec = json.loads((store / s["file"]).read_text())
            daily = _daily_from_pull(rec, hour_ending_rain=hour_ending_rain)
            h = rec["response"]["hourly"]
            means = hourly_means(h["time"], {k: h[v] for k, v in SKY.items() if v in h})
        except Exception as e:
            if log:
                log(m, "publish", f"saved pull unreadable: {e}")
            continue
        if daily is None:
            continue
        runs = s.get("runs") or {}
        out[m] = {"daily": daily, "sky": means, "run_unix": max(runs.values()) if runs else s["fetched_unix"],
                  "fetched_unix": s["fetched_unix"]}
    return out


def load_normal(store: Path, place: dict) -> pd.DataFrame | None:
    cid = (place.get("normal") or {}).get("climate_id")
    path = store / place["id"] / "history" / f"normal_records_{cid}.json"
    if not cid or not path.exists():
        return None
    return hz.daily_normal(json.loads(path.read_text()))


# --- the forecast -----------------------------------------------------------

def _stats(scores: dict, lead: int, var: str) -> dict:
    return (scores.get("leads", {}).get(str(lead)) or {}).get(var, {}).get("sources", {})


def _mean(values):
    available = values.dropna()
    weights = pd.Series(1.0 / len(available), index=available.index) if len(available) else available
    return available.mean(), weights


def _temperature(F: pd.Series, st: dict, joint: pd.DataFrame | None = None):
    hf = pd.Series({m: v.get("habit_fix") for m, v in st.items()}, dtype=float)
    mse = pd.Series({m: v.get("mse") for m, v in st.items()}, dtype=float)
    F = F[[m for m in F.index if m in st]]
    return cs.blend(F, hf, mse, joint=joint)


def _weather(scores: dict, lead: int, var: str) -> dict | None:
    """Rule T1's numbers for a lead and variable as score.py saved them; None without them."""
    return (scores.get("leads", {}).get(str(lead)) or {}).get(var, {}).get("t1")


def _slopes(slopes: dict | None, scores: dict, place_id: str, lead: int, var: str) -> dict | None:
    """The place's slopes and the rule's own recent miss from the nightly pooling (score.pool_weather);
    None unless they were made from these scores."""
    if not slopes or slopes.get("issue_date") != scores.get("issue_date"):
        return None
    return (((slopes.get("leads") or {}).get(str(lead)) or {}).get(var) or {}).get("places", {}).get(place_id)


def _sky(used: dict, T, rain: pd.Series) -> dict:
    """Rule T1's weather for one day: the median source's cloud, wind, humidity and log(1 + rain)."""
    out = {k: pd.Series({m: p["sky"][k].get(T, np.nan) for m, p in used.items()
                         if p.get("sky") is not None and k in p["sky"]}, dtype=float).median() for k in SKY}
    return {**out, "rain": np.log1p(max(rain.median(), 0.0))}


def _weathered(F: pd.Series, t: dict, weather: dict, own: dict):
    """Rule T1 for one day: the consensus after the faded habit, its own spread, the shares, each source's
    habit, and the deg C the weather-day correction takes off (None when one of its six values is missing)."""
    flat, habit, mse = (pd.Series(t[k], t["sources"], dtype=float) for k in ("flat", "habit", "mse"))
    joint = pd.DataFrame(t["joint"], t["sources"], t["sources"], dtype=float) if t.get("joint") else None
    a, spread, w, live_spread = cs.faded_blend(F[[m for m in F.index if m in t["sources"]]], flat, habit, mse, joint)
    usual = {**t["usual"], "change": t["last"]}
    off = cs.weather_correction({**weather, "change": a, "spread": live_spread}, usual, own["slopes"])
    return a, spread, w, habit, off


def _add_source_highs(day, values, stats):
    """Mirror the subtraction in consensus.blend, before rounding for display."""
    if day["high"] is None:
        return
    day["high_by_source"] = []
    for share in day["weights"]:
        m = share["id"]
        fix = stats[m]["habit_fix"] if stats is not None else 0
        day["high_by_source"].append({**share, "high": _r(values[m] - fix, 1)})


def _stat(st: dict, key: str, sources) -> pd.Series:
    return pd.Series({m: (st.get(m) or {}).get(key) for m in sources}, dtype=float)


def _chance(F: pd.Series, st: dict) -> float:
    """Share of the sources with a wet day, each vote counted by its own record (consensus.vote_weights)
    where the scores hold one, otherwise one vote each."""
    F = F.dropna()
    if F.empty:
        return float("nan")
    wet, brier = F >= cs.WET_MM, _stat(st, "brier", F.index)
    live = float(cs.vote_weights(brier, brier.notna())[wet].sum()) if brier.notna().any() else float(wet.mean())
    cut = _stat(st, "cut", F.index)
    # Rule M: every source votes at its own wet-day cut-off.
    return cs.matched_chance(F, cut, _stat(st, "cut_brier", F.index), live) if cut.notna().any() else live


def _precip(F: pd.Series, st: dict, adaptive: bool = False):
    """The amount among sources present and the shares used: consensus.rain_weights where the
    scores hold squared misses (days 1 to 5), otherwise inverse MAE as consensus.precip_consensus.
    When no source has missed at all (60 dry days in the desert) nothing ranks them: a plain mean."""
    F = F[[m for m in F.index if m in st]].dropna()
    mse = _stat(st, "mse", F.index)
    if adaptive and mse.notna().any():
        w = cs.rain_weights(mse, mse.notna()).dropna()
        return (float((F[w.index] * w).sum()), w) if len(w) else _mean(F[mse == 0])
    mae = pd.Series({m: v.get("mae") for m, v in st.items()}, dtype=float)
    w = (1.0 / mae.reindex(F.index)).replace([np.inf, -np.inf], np.nan).dropna()
    if w.empty:
        return _mean(F[mae.reindex(F.index) == 0])
    return float((F[w.index] * w).sum() / w.sum()), w / w.sum()


def build(place: dict, cfg: dict, scores: dict, pulls: dict, normal: pd.DataFrame | None,
          now: int, now_block: dict | None = None, backtest: dict | None = None,
          used_out: dict | None = None, hourly_inputs: dict | None = None,
          station_block: dict | None = None, fog: dict | None = None,
          alerts: dict | None = None, words: dict | None = None, slopes: dict | None = None) -> dict:
    """The public document for one place. Pure: no reading or writing.
    used_out, if given, gets the weights and any pre-trim amount per lead for
    the issue ledger. hourly_inputs ({"sources", "hourly_scores"}, from
    publish()) adds the beta blocks: today, hourly, blocks, each day's
    condition and the verification marker (backend/wxc/hourly.py). Without
    it the document is as before 28 Nov 2026. station_block: the place's own
    station's block before the blend (backend/wxc/nowblend.py); the hourly
    nudge and today's so-far values use it, so a blended "now" leaves every
    forecast unchanged. Default: now_block. fog: the "fog" block, words: the
    "named_weather" block (citypage.words_block), alerts: the
    "alerts" block (backend/wxc/citypage.py), each added as is when given.
    slopes: weather_slopes.json (score.pool_weather) for rule T1's weather-day correction."""
    pool = cfg["deterministic_pool"]
    zone = placeday.zone_of(place)
    issue = issue_date_at(now, zone)
    newest_run = max((p["run_unix"] for p in pulls.values()), default=None)
    used = {m: p for m, p in pulls.items()
            if newest_run is not None and newest_run - p["run_unix"] <= LATE_RUN_H * 3600}
    fresh = max((p["fetched_unix"] for p in pulls.values()), default=None)
    stale = fresh is None or now - fresh > STALE_AFTER_H * 3600
    stale_run_h = place.get("stale_run_hours")
    if stale_run_h is not None and (newest_run is None or now - newest_run > stale_run_h * 3600):
        stale = True
        if newest_run is not None and (fresh is None or newest_run < fresh):
            fresh = newest_run
    stale_truth_d = place.get("stale_truth_days")
    if stale_truth_d is not None:
        obs_through = scores.get("obs_through")
        if not obs_through or (issue - dt.date.fromisoformat(obs_through)).days > stale_truth_d:
            stale = True

    targets = [issue + dt.timedelta(days=L) for L in ALL_LEADS]
    unverified = plain(place)
    town = tb.is_town_blend(place)  # to-do #71: only some leads and variables scored
    partial = town or (bool(place.get("light") or place.get("scored_leads_by_var") is not None) and not unverified)
    N = hz.normal_for(normal, targets) if normal is not None and not unverified and not partial else None
    labels = cfg.get("labels", {})
    shown = set()
    used_weights = {}
    trim_enabled = cfg.get("rain_trim") and not unverified and not partial
    rain_factors = {}
    # Opt-in per place: BCWIDE2 passed on held-out BC stations but hurt Kitimat's
    # long backtest (docs/ALGORITHM.md), so the 12 flagship places stay off.
    # Partial places (Stage A: highs and lows scored, rain not) halve only on scored low leads.
    half_enabled = cfg.get("half_cooling_lows") and place.get("half_cooling_lows") is True and not unverified
    ease_enabled = cfg.get("valley_lows") and place.get("valley_lows") and not unverified and not partial
    days = []
    for L, T in zip(ALL_LEADS, targets):
        row = {}
        for var in ("tmax", "tmin", "pcp"):
            row[var] = pd.Series({m: p["daily"][var].get(T, np.nan) if var in p["daily"] else np.nan
                                  for m, p in used.items()}, dtype=float)
        highs = row["tmax"]
        high_stats = None
        if unverified:
            hi, w = _mean(row["tmax"])
            lo, w_lo = _mean(row["tmin"])
            mm, w_pcp = _mean(row["pcp"])
        elif partial:
            spread = float("nan")
            if tb.scored(place, L, "tmax"):
                high_stats = _stats(scores, L, "tmax")
                hi, spread, w = _temperature(highs, high_stats, cs.saved_joint(scores, L, "tmax"))
            else:
                hi, w = _mean(row["tmax"])
            if tb.scored(place, L, "tmin"):
                lo, _, w_lo = _temperature(row["tmin"], _stats(scores, L, "tmin"), cs.saved_joint(scores, L, "tmin"))
            else:
                lo, w_lo = _mean(row["tmin"])
            if tb.scored(place, L, "pcp"):
                mm, w_pcp = _precip(row["pcp"], _stats(scores, L, "pcp"), L in cs.ADAPTIVE_RAIN_LEADS)
            elif L in cs.ADAPTIVE_RAIN_LEADS and _stats(scores, L, tb.AIRPORT_RAIN):
                mm, w_pcp = _precip(row["pcp"], _stats(scores, L, tb.AIRPORT_RAIN), True)
            else:
                mm, w_pcp = _mean(row["pcp"])
        else:
            highs = _with_normal(row["tmax"], N, T, "tmax", L)
            high_stats = _stats(scores, L, "tmax")
            hi, spread, w = _temperature(highs, high_stats, cs.saved_joint(scores, L, "tmax"))
            lo, _, w_lo = _temperature(_with_normal(row["tmin"], N, T, "tmin", L), _stats(scores, L, "tmin"),
                                       cs.saved_joint(scores, L, "tmin"))
            mm, w_pcp = _precip(_with_normal(row["pcp"], N, T, "pcp", L, hz.PCP_NORMAL_FROM_LEAD),
                                _stats(scores, L, "pcp"), L in cs.ADAPTIVE_RAIN_LEADS)
        # Rule T1 (docs/ALGORITHM.md, 25 Dec 2026), where score.py saved its numbers: the faded habit in
        # place of the flat one, then the weather-day correction. A low is halved or eased first, on its
        # habit fix alone, and corrected after.
        off, own_high = {}, None
        if L in cs.T1_LEADS and not unverified:
            weather = _sky(used, T, row["pcp"])
            for var in ("tmax", "tmin"):
                t = _weather(scores, L, var)
                if not t or (partial and not tb.scored(place, L, var)):
                    continue
                own = _slopes(slopes, scores, place["id"], L, var)
                if not (own or {}).get("slopes") or scores.get("issue_date") != issue.isoformat():
                    continue  # the faded habit alone did not pass its test: the method before T1 until tonight's scoring
                a, own_spread, wt, habit, off[var] = _weathered(row[var], t, weather, own)
                if var == "tmin":
                    lo, w_lo = a, wt
                    continue
                hi, spread, w = a - (off[var] or 0.0), own_spread, wt
                high_stats = {m: {"habit_fix": habit[m] + (off[var] or 0.0)} for m in wt.dropna().index}
                # Certainty: the recent miss and usual disagreement of the consensus shown, not the one before T1.
                own_high = {"consensus_mae": own["consensus_mae"], "spread_ref": t["spread_ref"]}
        used_weights[L] = {"tmax": w, "tmin": w_lo, "pcp": w_pcp}
        low_scored = not partial or tb.scored(place, L, "tmin")
        halve = half_enabled and low_scored
        if (halve or ease_enabled) and L in cs.LOW_LEADS and not math.isnan(lo):
            raw = float((row["tmin"].reindex(w_lo.index) * w_lo).sum())
            if halve:
                halved = cs.half_cooling(raw, lo)
                used_weights[L]["low_before_halving_c"] = _r(lo, 1) if halved != lo else None
                lo = halved
            if ease_enabled:
                eased = cs.ease_low(raw, lo)
                used_weights[L]["low_before_easing_c"] = _r(lo, 1) if eased != lo else None
                lo = eased
        if off.get("tmin") is not None:
            lo -= off["tmin"]
        for var, key in (("tmax", "high_weather_correction_c"), ("tmin", "low_weather_correction_c")):
            if var in off:  # the correction applied, deg C; null when rule T1 ran on its faded habit alone
                used_weights[L][key] = None if off[var] is None else _r(-off[var], 2) + 0.0
        if trim_enabled and L in cs.RAIN_LEADS:
            trim = scores.get("leads", {}).get(str(L), {}).get("pcp", {}).get("trim")
            if trim:
                temperature = cs.rain_temperature(row["tmax"], row["tmin"])
                g = cs.rain_multiplier(mm, temperature, trim)
                rain_factors[L] = g
                used_weights[L]["precip_before_trim_mm"] = _r(mm, 1) if g != 1 else None
                mm *= g
        rain = _stats(scores, L, "pcp") or _stats(scores, L, tb.AIRPORT_RAIN)
        pop = _chance(row["pcp"], rain if L in cs.ADAPTIVE_CHANCE_LEADS else {})
        if N is not None and L >= hz.POP_MIX_FROM_LEAD and not math.isnan(pop):
            wet_normal = float(N.at[T, "wet_share"])
            share = 0.5
            if L >= hz.RAIN_TEST_FROM_LEAD:
                mode = place.get("experimental_long_rain_chance")
                if mode == "normal":
                    share = 0.0
                elif mode == "learned":
                    fitted = (scores.get("leads", {}).get(str(L), {}).get("pcp") or {}).get("vote_share")
                    if fitted is not None and 0 <= fitted <= 1:
                        share = fitted
            pop = share * pop + (1 - share) * wet_normal

        # Rule Z: no amount on a day we call dry. The word reads the rounded chance (hourly.day_condition).
        if any("cut" in v for v in rain.values()) and not math.isnan(pop) and _pct(pop) < 50 and mm > 0:
            used_weights[L]["precip_before_dry_mm"] = _r(mm, 1)
            mm = 0.0

        # Certainty is about the high: no high, no Certainty (review finding 3).
        c = None
        if not unverified and not math.isnan(hi) and (not partial or tb.scored(place, L, "tmax")):
            st = own_high or (scores.get("leads", {}).get(str(L)) or {}).get("tmax", {})
            p = cert.certainty(pd.Series([st.get("consensus_mae")], dtype=float),
                               pd.Series([spread], dtype=float),
                               pd.Series([st.get("spread_ref")], dtype=float)).iloc[0]
            c = _certainty_pct(p)
        weights = sorted(((m, _r(x, 3)) for m, x in w.dropna().items()), key=lambda t: -t[1])
        shown.update(m for m, _ in weights)
        by_source = []
        for m in pool:
            if m not in used:
                continue
            hi_m = _r(row["tmax"].get(m), 1)
            lo_m = _r(row["tmin"].get(m), 1)
            pcp_m = _r(row["pcp"].get(m), 1)
            if pcp_m is not None:
                pcp_m = max(0.0, pcp_m)
            if hi_m is None and lo_m is None and pcp_m is None:
                continue
            by_source.append({"id": m, "high": hi_m, "low": lo_m, "precip_mm": pcp_m})
        days.append({
            "day": L,
            "date": T.isoformat(),
            "high": _r(hi, 1),
            "low": _r(lo, 1),
            "precip_mm": _r(max(mm, 0.0), 1) if not math.isnan(mm) else None,
            "precip_chance": _pct(pop),
            "certainty": c,
            "tier": None if c is None else cert.tier(c / 100),
            "weights": [{"id": m, "weight": x} for m, x in weights],
            "source_counts": {"high": int(w.notna().sum()), "low": int(w_lo.notna().sum()),
                              "precip": int(w_pcp.notna().sum())},
            "by_source": by_source,
        })
        # Searched points use the on-device document format, including in parity fixtures.
        if place["id"] != "point" and not place["id"].startswith("point-"):
            _add_source_highs(days[-1], highs, high_stats)
        if partial:  # additive (to-do #71): which of this day's values are scored
            days[-1]["scored"] = {"high": tb.scored(place, L, "tmax"), "low": tb.scored(place, L, "tmin"),
                                  "precip": tb.scored(place, L, "pcp")}
        if N is not None:  # additive (29 Nov 2026): the normal itself, for comparison only
            days[-1]["normal"] = {"high": _r(N.at[T, "tmax"], 1), "low": _r(N.at[T, "tmin"], 1)}

    truth = place.get("truth")
    sources = [{"id": m, "label": labels.get(m, m)} for m in pool if m in shown]
    if NORMAL in shown:
        sources.append({"id": NORMAL, "label": NORMAL_LABEL})
    doc = {
        "schema_version": SCHEMA_VERSION,
        "place": {
            "id": place["id"],
            "name": place["name"],
            "lat": place["lat"],
            "lon": place["lon"],
            "elevation_m": place.get("elevation_m"),
            "timezone": place.get("timezone"),
            "truth_station": None if not truth else {
                "network": truth.get("network"), "id": truth.get("station_id") or truth.get("climate_id"),
                "name": truth.get("station"),
                **({"town_correction": {k: place["town_blend"]["town_station"][k]
                                        for k in ("network", "id", "name")}} if town else {})},
            "consensus_only": not truth,
        },
        "issued_at": iso(now),
        "issue_date": issue.isoformat(),
        "newest_run_at": iso(newest_run) if newest_run is not None else None,
        "fresh_data_at": iso(fresh) if fresh is not None else None,
        "stale": stale,
        "stale_after_hours": STALE_AFTER_H,
        "weights_as_of": scores.get("issue_date"),
        "scores_computed_at": scores.get("computed_at"),
        "units": {"temperature": "degC", "precipitation": "mm", "chance": "percent"},
        "sources": sources,
        "days": days,
        "credits": [OPEN_METEO, ECCC] + ([bcair.CREDIT] if (now_block or {}).get("blend") else []),
    }
    if unverified:
        doc["credits"] = [OPEN_METEO] + ([ECCC] if now_block else [])
        doc["place"]["verification_note"] = UNVERIFIED
    elif town:
        doc["credits"] = [OPEN_METEO, ECCC_ARCHIVE, bcair.CREDIT]  # town station: same OGL-BC dataset
    elif tb.nearby_station(place):  # the station beside it: same OGL-BC dataset
        doc["credits"] = [OPEN_METEO] + ([ECCC] if now_block else []) + [bcair.CREDIT]
    elif ((truth or {}).get("network") or "").upper() == "NOAA":
        doc["credits"] = ([OPEN_METEO, NOAA]
                          + ([noaa_obs.CREDIT] if ((now_block or {}).get("station") or {}).get("network") == "NOAA" else [])
                          + ([ECCC] if N is not None
                             or ((now_block or {}).get("station") or {}).get("network") == "ECCC" else [])
                          + ([bcair.CREDIT] if (now_block or {}).get("blend") else []))
    doc["credits"].append({
        "text": ("Forecasts are a consensus of Open-Meteo model data. "
                 + ("This place uses an uncorrected model average. " if unverified else
                    "Temperatures and rain amounts are bias-corrected where station history supports it. "
                    if rain_factors else "Temperatures are bias-corrected where station history supports it. ")
                 + "Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0."),
        "licence": "CC BY-SA 4.0",
        "url": "https://open-meteo.com/en/docs/ukmo-api",
        "licence_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    })
    if N is not None:
        nm = place.get("normal") or {}
        doc["normals"] = {"station": {"network": "ECCC", "id": nm.get("climate_id"), "name": nm.get("station")},
                          "years": [hz.NORMAL_YEARS[0], hz.NORMAL_YEARS[1]],
                          "window_days": 2 * hz.NORMAL_HALF_WINDOW + 1, "method": NORMALS_METHOD}
    if used_out is not None:
        used_out.update(used_weights)
    record = track_record(scores, used_weights, [s["id"] for s in sources])
    if record:
        doc["track_record"] = record
    if backtest:  # data/backtest/<place>.json, written by backend/scripts/backtest.py
        doc["backtest_file"] = backtest_pointer(place["id"], backtest_bytes(backtest))
    if now_block:  # only for a place with an approved station (backend/wxc/obs.py)
        doc["now"] = now_block
    # To-do #75: a place without station scores for the hours (a catalogue place, or a
    # town blend, scored on days only) gets the same beta blocks as a plain average.
    if hourly_inputs and hourly_inputs.get("sources"):
        # Days 1 to 4 scored and a record by hour of day: the hours get the full method too
        # (docs/ALGORITHM.md, 23 Dec 2026: 1.62 to 1.25 deg C at Terrace A).
        by_hour = (hourly_inputs.get("hourly_scores") or {}).get("sources")
        plain_hours = unverified or (partial and not (by_hour and all(
            tb.scored(place, L, v) and _stats(scores, L, v) for L in range(1, 5) for v in ("tmax", "tmin"))))
        hourly_scores = hr.PLAIN if plain_hours else scores
        inputs = {**hourly_inputs, "hourly_scores": {}} if plain_hours else hourly_inputs
        station = station_block if station_block is not None else now_block
        hour0 = dt.datetime.fromtimestamp(now - now % 3600, dt.timezone.utc).replace(tzinfo=None)
        if ((unverified or partial or hr.today_from(station, now, issue, zone) < hour0)
                and hourly_inputs.get("store") is not None):
            nowcast.fill_earlier_hours(hourly_inputs["store"], place["id"], inputs["sources"], now)
        # A town or light place can have daily phase fixes even with plain hourly temperatures.
        add_beta(doc, inputs, hourly_scores, now, issue, station,
                 place=place, cfg=cfg, phase_scores=scores if partial else hourly_scores,
                 rain_factors=rain_factors)
        if ((now_block or {}).get("blend") or {}).get("status") == "blended":
            doc["verification"]["unverified"].append("now.blend")
    if fog is not None:
        doc["fog"] = fog
    if words is not None:
        doc["named_weather"] = words
    if alerts is not None:
        doc["alerts"] = alerts
    return doc


VERIFICATION_NOTE = ("Beta. Not yet checked against station history. No accuracy claim is made "
                     "for these values (docs/BUILD_PLAN.md).")
BETA_BLOCKS = ["days.condition", "days.snow_share", "days.sky_breaks", "today", "hourly", "blocks", "now.condition"]


def add_beta(doc: dict, inputs: dict, scores: dict, now: int, issue: dt.date, now_block,
             place: dict | None = None, cfg: dict | None = None, phase_scores=None,
             rain_factors=None) -> None:
    """Additive beta fields (28 Nov 2026), all unverified."""
    srcs = inputs["sources"]
    zone = placeday.zone_of(doc["place"])
    if phase_scores is None:
        phase_scores = scores
    b = hr.build(srcs, scores, inputs.get("hourly_scores") or {}, now, issue, now_block, doc["days"],
                 wind_bias_kmh=inputs.get("wind_bias_kmh"), phase_scores=phase_scores,
                 rain_factors=rain_factors, us=is_us(doc["place"].get("timezone")), zone=zone)
    k_by_lead = (place or {}).get("sky_breaks_k") or {}
    models = (cfg or {}).get("deterministic_pool") or []
    lat, lon = doc["place"]["lat"], doc["place"]["lon"]
    sky_in = inputs.get("sky_habit") or {}
    sky_method = sky_in.get("method", sh.METHOD)
    shadow = sky_in.get("shadow")
    for d in doc["days"]:
        day = dt.date.fromisoformat(d["date"])
        fixes = hr.phase_fixes(srcs, phase_scores, d["day"])
        dc = hr.day_condition(srcs, day, d["precip_chance"], d["high"], d["low"], fixes=fixes,
                              precip_mm=d.get("precip_mm"), zone=zone)
        d["condition"] = dc["class"]
        if dc.get("snow_share") is not None:
            d["snow_share"] = dc["snow_share"]
        if dc.get("snow_cm") is not None:
            d["snow_cm"] = dc["snow_cm"]
        k = k_by_lead.get(str(d["day"]))
        if 1 <= d["day"] <= 3 and k is not None and models:
            n_brk, used = sky.breaks_count(srcs, day, lat, lon, models, zone)
            if sky.sunny_breaks(d["condition"], n_brk, used, k):
                d["sky_breaks"] = True
        if sky_in and 1 <= d["day"] <= 3:
            _sky_word(d, day, srcs, models, k, lat, lon, sky_in.get("fixes") or {}, sky_method, shadow)
    meta = {"method": hr.PLAIN_METHOD if hr.is_plain(scores) else hr.METHOD, "verified": False}
    doc["today"] = b["today"]
    doc["hourly"] = {"from": b["hourly"][0]["time"], "step_h": 1, **meta, **hr._columns(b["hourly"])}
    if b["blocks"]:
        doc["blocks"] = {"from": b["blocks"][0]["time"], "step_h": hr.BLOCK_H, **meta, **hr._columns(b["blocks"])}
    doc["verification"] = {
        "verified": [], "unverified": [x for x in BETA_BLOCKS if x != "now.condition" or now_block],
        "conditions_verified": [],
        "day_condition_hours": placeday.described(zone),
        "note": VERIFICATION_NOTE,
    }
    if any("snow_cm" in d for d in doc["days"]):
        doc["verification"]["unverified"].append("days.snow_cm")
    if sky_in:  # a place published from the store (publish()); searched-place documents are unchanged
        doc["verification"]["sky_method"] = sky_method


def _sky_word(d: dict, day: dt.date, srcs: dict, models: list, k, lat: float, lon: float,
              fixes: dict, method: str, shadow: list | None) -> None:
    """Days 1 to 3 on a dry day (the shipped class is clear, partly or cloudy): the live
    sky word (backend/wxc/sky_habit.py, equal weights after the pooled habit fix) replaces
    condition and sky_breaks when it can be made and the trial has not switched back.
    A wet day, or fewer than 5 models with a habit fix, keeps the shipped word. The
    shipped and the published word both go to `shadow` (store sky/latest.json)."""
    shipped = {"condition": d["condition"], "sky_breaks": bool(d.get("sky_breaks"))}
    dry = d["condition"] in sh.DRY_CLASSES
    w = None
    if dry and models:
        C = {m: sh.daylit_cloud((srcs.get(m) or {}).get("cloud") or {}, lat, lon, day) for m in models}
        w = sh.day_word(C, {m: f["b"] for m, f in (fixes.get(d["day"]) or {}).items()}, k)
    if w is not None and method == sh.METHOD:
        d["condition"] = w["class"]
        if w["sky_breaks"]:
            d["sky_breaks"] = True
        else:
            d.pop("sky_breaks", None)
    if shadow is not None:
        shadow.append({"day": d["day"], "date": d["date"], "dry": dry,
                       "published": {"condition": d["condition"], "sky_breaks": bool(d.get("sky_breaks"))},
                       "shipped": shipped,
                       "habit": None if w is None else {"condition": w["class"], "sky_breaks": w["sky_breaks"],
                                                        "cloud": round(w["cloud"], 1), "models": w["models"]}})


def _live_consensus(summary: dict | None, leads: list[int]) -> list | None:
    """Our own published consensus scored nightly (score.consensus_summary),
    shaped like archive.consensus. None before the first nightly with the log."""
    if summary is None:
        return None
    out = []
    for L in leads:
        x = summary.get(str(L)) or {}
        e = {"lead": L}
        for name in ("high", "low", "rain"):
            v = x.get(name) or {}
            e[name] = {"miss": _r(v.get("mae"), 2), "days": v.get("days", 0)}
        out.append(e)
    return out


# --- the backtest card --------------------------------------------------------

def load_backtest(results_dir: Path | None, place_id: str) -> dict | None:
    """The year-long test's numbers for a place, if backtest.py has written them."""
    path = results_dir / f"{place_id}.json" if results_dir else None
    if not path or not path.exists():
        return None
    r = json.loads(path.read_text())
    return r if r.get("place") == place_id and r.get("basis") == "backtest" else None


def backtest_block(r: dict) -> dict:
    """As backtest.py wrote it, minus the place id and script path."""
    method = {k: v for k, v in (r.get("method") or {}).items() if k != "script"}
    return {"basis": "backtest", "station": r.get("station"), "scored_from": r["scored_from"],
            "scored_to": r["scored_to"], "warmup_from": r.get("warmup_from"), "method": method,
            "baseline": r.get("baseline"), "leads": r["leads"]}


BACKTEST_DIR = "backtest"  # public/backtest/<place>.json on Pages, next to the place files


def backtest_bytes(r: dict) -> bytes:
    """The published backtest file, byte for byte. Compact and in a fixed key
    order, so the same results always give the same bytes and the same hash."""
    return json.dumps(backtest_block(r), separators=(",", ":"), sort_keys=True).encode()


def backtest_pointer(place_id: str, data: bytes) -> dict:
    """What the place file carries instead of the block: where the file is and
    its SHA-256, so the app downloads it again only when it changed."""
    return {"path": f"{BACKTEST_DIR}/{place_id}.json", "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data)}


# --- our own consensus, one line a day (scored nightly by score.py) -----------

CONSENSUS_LOG = "consensus_log.jsonl"


def log_line(doc: dict) -> dict:
    """One compact line: the issue date, when it was published, and per lead
    [lead, high, low, precip_mm, precip_chance, certainty] (docs/JSON_SCHEMA.md)."""
    return {"issue_date": doc["issue_date"], "issued_at": doc["issued_at"],
            "days": [[d["day"], d["high"], d["low"], d["precip_mm"], d["precip_chance"], d["certainty"]]
                     for d in doc["days"]]}


def log_consensus(store: Path, place_id: str, doc: dict) -> int:
    """Keep the last publish of each issue date (as the sources' live record
    keeps the last pull): replace today's line, keep every earlier one.
    Returns the line's size in bytes."""
    path = store / place_id / CONSENSUS_LOG
    line = json.dumps(log_line(doc), separators=(",", ":"))
    lines = path.read_text().splitlines() if path.exists() else []
    lines = [x for x in lines if x and json.loads(x).get("issue_date") != doc["issue_date"]]
    lines.append(line)
    lines.sort(key=lambda x: json.loads(x)["issue_date"])
    tmp = path.with_suffix(".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text("\n".join(lines) + "\n")
    tmp.replace(path)
    return len(line) + 1


# --- the issue ledger: what was published at two fixed times a day -----------

# Each slot opens at this UTC hour and runs until the other one opens; the first
# publish in a slot is recorded. 13:00 UTC is 05:00 in Kitimat (PST) and 01:00
# UTC is 17:00 the day before: a morning and an evening issue of one issue date.
MORNING_UTC_HOUR = 13
EVENING_UTC_HOUR = 1


def ledger_slot(now: int) -> tuple[str, str]:
    """(slot name, slot start as UTC time) for a publish at `now`."""
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    if t.hour >= MORNING_UTC_HOUR:
        name, day, hour = "morning", t.date(), MORNING_UTC_HOUR
    elif t.hour >= EVENING_UTC_HOUR:
        name, day, hour = "evening", t.date(), EVENING_UTC_HOUR
    else:  # after midnight, before the evening slot opens: still yesterday's morning slot
        name, day, hour = "morning", t.date() - dt.timedelta(days=1), MORNING_UTC_HOUR
    start = dt.datetime.combine(day, dt.time(hour), dt.timezone.utc)
    return name, iso(int(start.timestamp()))


def _permille(w, m):
    return None if w is None or m not in w.index or pd.isna(w[m]) else int(round(1000 * float(w[m])))


def ledger_line(doc: dict, used: dict, pulls: dict, now: int) -> dict:
    """One compact line. `src` names the sources once; `run` is each one's
    newest run time (null for the normal); each day is [lead, high, low,
    precip_mm, precip_chance, certainty, high weights, low weights, precip
    weights], the weights in thousandths in `src` order, null where a source
    had no weight. Values exactly as published."""
    slot, start = ledger_slot(now)
    ids = list(pulls)  # pool order (load_pulls)
    variables = ("tmax", "tmin", "pcp")
    if any(NORMAL in u[v].index for u in used.values() for v in variables if u.get(v) is not None):
        ids.append(NORMAL)
    days = []
    for d in doc["days"]:
        u = used.get(d["day"]) or {}
        days.append([d["day"], d["high"], d["low"], d["precip_mm"], d["precip_chance"], d["certainty"]]
                    + [[_permille(u.get(v), m) for m in ids] for v in variables])
    line = {"slot": slot, "slot_start": start, "issue_date": doc["issue_date"],
            "issued_at": doc["issued_at"], "weights_as_of": doc["weights_as_of"],
            "scores_computed_at": doc.get("scores_computed_at"), "stale": doc["stale"],
            "src": ids, "run": [iso(pulls[m]["run_unix"]) if m in pulls else None for m in ids],
            "days": days}
    if any("precip_before_trim_mm" in u for u in used.values()):
        line["precip_before_trim_mm"] = [used[d["day"]].get("precip_before_trim_mm") for d in doc["days"]]
    for key in ("low_before_halving_c", "low_before_easing_c", "high_weather_correction_c", "low_weather_correction_c"):
        if any(key in u for u in used.values()):
            line[key] = [(used.get(d["day"]) or {}).get(key) for d in doc["days"]]
    if any("condition" in d for d in doc["days"]):
        strip = doc.get("hourly", {})
        wind = dict(zip(strip.get("time", []), strip.get("wind_kmh", [])))
        peaks = []
        for d in doc["days"]:
            start_utc = dt.datetime.fromisoformat(d["date"]) - dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)
            speeds = [wind.get((start_utc + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:00:00Z"))
                      for h in range(24)]
            peaks.append(max(speeds) if all(v is not None for v in speeds) else None)
        line["weather"] = {"condition": [d.get("condition") for d in doc["days"]],
                           "snow_share": [d.get("snow_share") for d in doc["days"]],
                           "wind_max_kmh": peaks}
    return line


def log_issue(store: Path, place_id: str, line: dict) -> int:
    """Append the line if its slot has no line yet (append-only: earlier lines
    are never changed). Returns the bytes added, 0 if the slot was taken."""
    path = store / place_id / LEDGER
    if path.exists():
        for x in path.read_text().splitlines():
            if x.strip() and json.loads(x).get("slot_start") == line["slot_start"]:
                return 0
    text = json.dumps(line, separators=(",", ":")) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(text)
    return len(text.encode())


# --- the track record (Consensus tab, steps 2 and 3) --------------------------

TRACK_LEADS = (1, 7, 13)  # the leads the Consensus tab shows (as its day 1, 7 and 13 bars)
VARS = (("high", "tmax"), ("low", "tmin"), ("rain", "pcp"))


def _entry(st: dict, weight, temperature: bool) -> dict:
    e = {"weight": _r(weight, 3), "miss": _r(st.get("mae"), 2), "days": st.get("days")}
    if temperature:
        e["bias"] = _r(st.get("habit_fix"), 2)
        e["bias_days"] = st.get("bias_days")
    return e


def track_record(scores: dict, used: dict, order: list[str]) -> dict | None:
    """Each source's recent miss, today's weight and habit fix at TRACK_LEADS,
    labelled by where the numbers come from:
    - archive: the nightly scoring of each source's archived forecasts (Open-
      Meteo Previous Runs, days 1 to 7; Single Runs, days 8 to 14) against the
      station; the same numbers the weights and habit fixes come from.
    - live: our own saved forecasts against the station (since 25 Nov 2026);
      a miss only once LIVE_MIN_DAYS are in, otherwise the count alone.
    Never mixed: a reader picks one. None until scores.json has the fields
    (score.py SCORES_FORMAT 2), so an older scores.json publishes no block."""
    if scores.get("format", 1) < 2 or "windows" not in scores:
        return None
    rank = {m: i for i, m in enumerate(order)}
    leads = [L for L in TRACK_LEADS if str(L) in scores.get("leads", {})]
    consensus, sources = [], []
    for L in leads:
        stats = scores["leads"][str(L)]
        c = {"lead": L}
        for name, var in VARS:
            v = stats.get(var) or {}
            c[name] = {"miss": _r(v.get("consensus_mae"), 2), "days": v.get("consensus_days")}
        consensus.append(c)
        ids = sorted({m for _, var in VARS for m in (stats.get(var) or {}).get("sources", {})},
                     key=lambda m: (rank.get(m, len(rank)), m))
        for m in ids:
            e = {"id": m, "lead": L}
            for name, var in VARS:
                st = ((stats.get(var) or {}).get("sources") or {}).get(m)
                if st is None:
                    continue
                w = (used.get(L) or {}).get(var)
                weight = None if w is None or m not in w.index or pd.isna(w[m]) else w[m]
                e[name] = _entry(st, weight, var != "pcp")
            if any(e.get(n) and (e[n]["miss"] is not None or e[n]["weight"] is not None)
                   for n, _ in VARS):
                sources.append(e)
    live = scores.get("live") or {}
    live_leads = live.get("leads") or {}
    live_sources = []
    for L in leads:
        for m, vs in sorted((live_leads.get(str(L)) or {}).get("sources", {}).items(),
                            key=lambda t: (rank.get(t[0], len(rank)), t[0])):
            e = {"id": m, "lead": L}
            for name, var in VARS:
                if var in vs:
                    e[name] = {"miss": _r(vs[var].get("mae"), 2), "days": vs[var].get("days")}
            live_sources.append(e)
    return {
        "leads": leads,
        "scored_on": scores.get("issue_date"),
        "station_through": scores.get("obs_through"),
        "archive": {
            "basis": "archive",
            "miss_window": scores["windows"]["miss"],
            "bias_window": scores["windows"]["bias"],
            "min_days": LIVE_MIN_DAYS,
            "consensus": consensus,
            "sources": sources,
        },
        "live": {
            "basis": "live",
            "since": live.get("since"),
            "window": live.get("window") or scores["windows"]["miss"],
            "min_days": live.get("min_days", LIVE_MIN_DAYS),
            "days": [{"lead": L, "days": (live_leads.get(str(L)) or {}).get("days", 0)}
                     for L in leads],
            "consensus": _live_consensus(live.get("consensus"), leads),
            "sources": live_sources,
        },
    }


def _with_normal(F: pd.Series, N, T, var: str, lead: int,
                 first: int = hz.NORMAL_FROM_LEAD) -> pd.Series:
    if N is None or lead < first:
        return F
    return pd.concat([F, pd.Series({NORMAL: N.at[T, var]}, dtype=float)])


# --- the job ----------------------------------------------------------------

PENDING_NOTE = "no scores.json yet: published as a plain average until scoring runs"
STATION_KEYS = ("truth", "town_blend", "normal", "obs_station", "nearby_stations")


def scores_pending(place: dict, store: Path) -> bool:
    """A scored place whose first nightly scoring has not written scores.json
    yet (4 Dec 2026: Terrace became scored and the hourly ran first)."""
    return not plain(place) and not (store / place["id"] / "scores.json").exists()


def as_plain(place: dict) -> dict:
    """The place as a plain catalogue place (wxc.places.plain): no truth
    station, town blend, normal or station "now", so build() publishes the
    uncorrected model average with no Certainty, as for Lakelse Lake."""
    return {**{k: v for k, v in place.items() if k not in STATION_KEYS},
            "status": "catalogue", "truth": None}

def sky_inputs(store: Path, pid: str, issue: dt.date) -> dict:
    """The live sky word's inputs for add_beta: the rule in force (the nightly trial may
    have switched back), habit fixes per lead and model from the store, and an empty
    shadow list that add_beta fills with the published and shipped words."""
    method = sky_store.method_in_force(store)
    fixes = sky_store.fixes_for(store, pid, issue) if method == sh.METHOD else {}
    return {"method": method, "fixes": fixes, "shadow": []}


def publish(place: dict, cfg: dict, store: Path, out_dir: Path, now: int | None = None,
            echo=print, backtest_dir: Path | None = None, now_only: bool = False,
            hourly_wind_fit: dict | None = None, ledger_out: list | None = None,
            alerts_only: bool = False) -> dict:
    """Write public/<place>.json and the logs. now_only (the light run at about
    minute 55): the same file and the now log, but the consensus log and the
    issue ledger are left alone (they belong to the hourly refresh).
    alerts_only (.github/workflows/alerts.yml): when public/<place>.json already
    exists for this place, rewrite only its alerts block; on a fresh runner where
    public/ is empty, rebuild the place file from saved state without touching
    consensus_log, issue_ledger, now_log, sky/latest.json or the nearby stations'
    check state (bc_air/checks.json): that job runs beside the hourly and nightly
    jobs, so a file both write is a conflict on the data branch.
    ledger_out (to-do #57): when given, the issue ledger line is appended to
    it as (store, place id, line) instead of being written, so the caller
    records it only once every place of the run has published.
    A scored place with no scores.json yet (scores_pending) is published as
    a plain place (as_plain) with a refusal line, and writes no consensus log
    or issue ledger line. No saved pulls is an error (RuntimeError)."""
    now = int(time.time() if now is None else now)
    pid = place["id"]
    if alerts_only:
        existing_path = out_dir / f"{pid}.json"
        if existing_path.is_file():
            try:
                existing = json.loads(existing_path.read_text())
            except Exception:
                existing = None
            if isinstance(existing, dict) and (existing.get("place") or {}).get("id") == pid:
                alerts = geomet_alerts.enrich(citypage.load_alerts(store, place, now), store, place, now)
                if alerts is not None:
                    existing["alerts"] = alerts
                _write_json(existing_path, existing)
                return existing
    log = refusal_logger(store, pid, echo)
    pending = scores_pending(place, store)
    if pending:
        log("publish", "publish", PENDING_NOTE)
        place = as_plain(place)
    scores = {} if plain(place) else json.loads((store / pid / "scores.json").read_text())
    pulls = load_pulls(store, pid, cfg["deterministic_pool"], log,
                       hour_ending_rain=scores.get("method", {}).get("hour_ending_rain", False))
    if not pulls:
        log("publish", "publish", "no saved pulls: run refresh.py first")
        raise RuntimeError("no saved pulls, nothing published")
    backtest = load_backtest(backtest_dir, pid)
    used: dict = {}
    sources = nowcast.load_sources(store, pid, cfg["deterministic_pool"], now)
    now_block = obs.load_now(store, place)
    hscores = hr.load_scores(store, pid)
    sky_in = sky_inputs(store, pid, issue_date_at(now))
    blended = nowblend.run(place, store, now_block, sources, scores, hscores, now, issue_date_at(now),
                           save=not alerts_only)
    now_station = nowcast.with_condition(
        now_block, sources, now, fixes=hr.phase_fixes(sources, scores, 1),
        station_values=(blended or {}).get("values")) if now_block else None
    now_pub = nowblend.apply(now_station, blended) if blended else now_station
    fog = citypage.load_fog(store, place, now)
    if now_pub is not None:
        now_pub = nowcast.with_fog_hint(now_pub, fog, now)
    doc = build(place, cfg, scores, pulls, load_normal(store, place), now,
                now_pub, backtest, used_out=used,
                hourly_inputs={"sources": sources, "hourly_scores": hscores, "store": store, "sky_habit": sky_in,
                               "wind_bias_kmh": hr.wind_bias(hourly_wind_fit, place, now)},
                station_block=now_station, fog=fog, words=citypage.load_words(store, place, now),
                alerts=geomet_alerts.enrich(citypage.load_alerts(store, place, now), store, place, now),
                slopes=_read(store / WEATHER_SLOPES))
    if backtest:  # written first, so the pointer never names a file that is not there yet
        path = out_dir / BACKTEST_DIR / f"{pid}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(backtest_bytes(backtest))
        tmp.replace(path)
    _write_json(out_dir / f"{pid}.json", doc)
    if alerts_only:
        return doc
    if sky_in["shadow"]:
        _write_json(sky_store.sky_dir(store, pid) / "latest.json",
                    {"issued_at": doc["issued_at"], "issue_date": doc["issue_date"],
                     "sky_method": sky_in["method"], "days": sky_in["shadow"]})
    if not now_only and not pending:  # a plain average is not the scored method's live record
        log_consensus(store, pid, doc)
        line = ledger_line(doc, used, pulls, now)
        if ledger_out is None:
            log_issue(store, pid, line)
        else:
            ledger_out.append((store, pid, line))
    nowcast.log_now(store, pid, nowcast.log_line(now_pub, sources, now, doc.get("hourly"),
                                                 blend_detail=nowblend.log_detail(blended)))
    return doc
