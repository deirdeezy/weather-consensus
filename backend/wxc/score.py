"""Nightly scoring: station truth in, habit fixes and weights out.

1. Pull ECCC daily observations for the place's truth station.
2. Pull Open-Meteo Previous Runs for every deterministic source, leads 1 to 7,
   over the last HISTORY_DAYS. This is the same kind of history the backtest
   uses, so live weights come from exactly the tested method. Our own stored
   pulls only start on 25 Nov 2026 (UTC); once they cover 60+ days we can
   test switching to them (backtest first).
3. Work out, as known on the issue date, each source's habit fix and error at
   each lead (consensus.temperature_stats / precip_stats) and write
   data/store/<place>/scores.json for publish.py.
4. Match every stored live pull to the station by lead and write
   data/store/<place>/live_scores.csv (the shadow-run record).
5. Match our own published consensus (consensus_log.jsonl, one line a day
   from publish.py) to the station the same way: live_consensus.csv, and a
   summary in scores.json (live.consensus). The same for the issue ledger
   (issue_ledger.jsonl, the morning and evening issues): live_issues.csv and
   live.issues.morning / live.issues.evening.

With fast_nightly (backend/wxc/previous_history.py) step 2 asks only for the
last seven UTC days and stitches them to a signed saved copy. Every Sunday
(issue date) it downloads the full window instead, replaces the saved copies,
and appends one line to <place>/history/rebuild_drift.jsonl: how many saved
values the provider had revised and the largest change that made to any
learned weight. A refused rebuild falls back to the seven-day path and is
retried every night until it succeeds (<place>/history/rebuild.json).

If a download fails, the last saved copy is used and the failure is logged in
data/store/refusals.jsonl. Every download that could not be refreshed is also
listed in scores.json as downloads_stale (why "limit" for an Open-Meteo
rate-limit refusal, "error" otherwise), so a later nightly run rescores
(already_scored) and the workflow can retry on a fresh runner and fail the
run if limit refusals still left data missing (limit_losses). Single Runs
Open-Meteo answered it does not have are expected gaps, not stale.

New scores are a candidate. They replace scores.json only if every lead 1 to
7 has usable highs and lows (why_unusable(): at least one source with a habit fix
and an error, and the consensus's own recent miss), and (to-do #57) every lead
1 to 14 has precipitation (a source with an error) and every lead 8 to 14 has
highs and lows (a source other than the normal with a habit fix and an
error). Otherwise the last good
scores.json stays, the reasons go to scores_rejected.json and the refusal log,
and score() raises ScoresRejected so the nightly run fails (or, when Open-Meteo
refused calls for a rate limit, the retry job on a fresh runner decides). This
stops an empty download cache plus refused downloads from replacing good
scores with ones that only cover days 8 to 14 (review finding 2, 27 Nov 2026).

A promoted candidate replaces the five score files together (to-do #57):
scores.json, hourly_scores.json (backend/wxc/hourly.py), live_scores.csv,
live_consensus.csv and live_issues.csv are all built in memory, written to
temporary files, then renamed; if any step fails, the files already renamed
get their old bytes back, so a failure never leaves a mix of old and new.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import airscore
from . import consensus as cs
from . import eccc
from . import horizon as hz
from . import hourly as hr
from . import noaa
from . import openmeteo as om
from . import previous_history
from . import townblend as tb
from .retention import pull_paths, read_pull
from .daily import CLIMATE_DAY_OFFSET_H, SKY, hourly_to_daily, previous_runs_daily, previous_runs_means
from .refresh import _write_json, api_id, iso, pull_problem, refusal_logger

HISTORY_DAYS = 200  # 60-day windows on top of 60 + 30 days of windows, plus leads
LEADS = range(1, 8)  # Previous Runs API offers previous_day1 to previous_day7
LONG_LEADS = range(8, 15)  # from Single Runs (backend/wxc/horizon.py)
ALL_LEADS = range(1, 15)
LIVE_LEADS = ALL_LEADS
NORMAL = "normal"
SCORES_FORMAT = 2     # 2: track-record fields (mae, days, bias_days, windows, live)
LIVE_MIN_DAYS = 20    # fewest days for a miss: the minimum the 60-day weight window needs
                      # (min_periods in consensus.py), for our live record as for the archive


def issue_date_now(now: int | None = None) -> dt.date:
    """Today's ECCC climate date (UTC shifted by the climate-day offset)."""
    t = dt.datetime.fromtimestamp(time.time() if now is None else now, dt.timezone.utc)
    return (t + dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)).date()


def _int(x):
    x = _num(x)
    return None if x is None else int(round(x))


def windows(issue: dt.date) -> dict:
    """Target dates each window covers for a forecast issued on `issue`, at
    every lead: the errors used end the day before the issue date
    (consensus._trailing shifts by lead + 1)."""
    last = issue - dt.timedelta(days=1)
    return {name: {"from": (last - dt.timedelta(days=n - 1)).isoformat(), "to": last.isoformat(),
                   "days": n}
            for name, n in (("miss", cs.WEIGHT_DAYS), ("bias", cs.BIAS_DAYS))}


def _num(x, nd: int | None = 4):
    """nd=None: as it is (rule T1 is checked against its script to 1e-6)."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else x if nd is None else round(x, nd)


# --- downloads ---------------------------------------------------------------

# Climate-day switches (29 Nov 2026 merge of chatgpt/03-batch2), both off by
# default, set per run by backend/scripts/score.py: freshest_day requests
# Previous Runs through the issue date; hour_ending_rain counts the precipitation
# stamped 06 UTC (05 to 06 UTC) in the climate day that closes then.
CLIMATE_DAY_FLAGS = ("freshest_day", "hour_ending_rain")


def _why(e: BaseException) -> str:
    return "limit" if om.is_limit(e) else "error"


def station_problem(payload) -> str | None:
    """Why an ECCC climate-daily answer must not replace the saved copy, or None."""
    feats = payload.get("features") if isinstance(payload, dict) else None
    if not isinstance(feats, list) or not feats:
        return "answer without daily records"
    if not all(isinstance(f, dict) and isinstance(f.get("properties"), dict)
               and f["properties"].get("LOCAL_DATE") for f in feats):
        return "daily record without a date"
    return None


def _fetch_or_stale(name: str, path: Path, fetch, log, stale: list | None = None,
                    download: str = "", *, read_saved=None, check=None) -> dict | None:
    """Download and save; on failure, fall back to the last saved copy.
    A failure is appended to stale (scores.json downloads_stale). check(payload)
    (to-do #57) names a problem with the answer, or None: an answer with a
    problem counts as a failure, so it never replaces the saved copy."""
    try:
        payload = fetch()
        problem = check(payload) if check is not None else None
        if problem:
            raise ValueError(f"malformed answer: {problem}")
    except Exception as e:
        log(name, "error", e)
        rec = {"download": download or name, "source": name, "why": _why(e), "used": None}
        if stale is not None:
            stale.append(rec)
        if path.exists():
            saved = read_saved() if read_saved is not None else json.loads(path.read_text())
            if read_saved is None or saved is not None:
                rec["used"] = f"saved copy from {iso(int(path.stat().st_mtime))}"
                log(name, "used_stale", f"using {rec['used']}")
                return saved
        return None
    _write_json(path, payload)
    return payload


REBUILD_STATE = "rebuild.json"          # in <place>/history/, on the data branch
REBUILD_DRIFT = "rebuild_drift.jsonl"   # one line per rebuild night, on the data branch
REBUILD_WEEKDAY = 6                     # Sunday (issue date)


def rebuild_due(entry: dict, issue: dt.date) -> bool:
    """The weekly full rebuild of a model's history: on the Sunday nightly, on
    any night after a refused rebuild until one succeeds, and on the first
    night after a missed Sunday (7 or more days since the last rebuild)."""
    last, pending = entry.get("last"), entry.get("pending_since")
    if pending:
        return True
    if issue.weekday() == REBUILD_WEEKDAY:
        return last != issue.isoformat()
    return last is not None and (issue - dt.date.fromisoformat(last)).days >= 7


def truth_source(place: dict) -> dict:
    """Dispatch station truth fetching, parsing, validation, cache prefix and credit by network."""
    truth = place["truth"]
    net = (truth.get("network") or "ECCC").upper()
    sid = truth.get("station_id") or truth.get("climate_id")
    if net == "NOAA":
        return {"network": "NOAA", "id": sid, "fetch": noaa.fetch_daily, "parse": noaa.parse_daily,
                "check": noaa.station_problem, "prefix": "noaa", "credit": noaa.CREDIT}
    return {"network": "ECCC", "id": sid, "fetch": eccc.fetch_daily, "parse": eccc.parse_daily,
            "check": station_problem, "prefix": "eccc", "credit": eccc.CREDIT}


def fetch_history(place: dict, cfg: dict, store: Path, issue: dt.date,
                  get=om.get_json, fetch_obs=None, log=None,
                  stale: list | None = None, rebuild: dict | None = None, *,
                  history_subdir: str | None = None, with_obs: bool = True) -> tuple:
    """Station observations and Previous Runs for every deterministic source.
    With fast_nightly, rebuild (when given) is filled with the weekly full
    rebuild's outcome: due, rebuilt, refused, not_compared (no saved copy to
    stitch), models (value drift per model) and stitched (the warm path's
    history for each rebuilt model, for the weight comparison in score()).
    history_subdir: keep these copies in <place>/history/<subdir>/ (a town
    blend's airport point, to-do #71). with_obs=False: Previous Runs only."""
    hist = store / place["id"] / "history"
    if history_subdir:
        hist = hist / history_subdir
    start = (issue - dt.timedelta(days=HISTORY_DAYS)).isoformat()
    # freshest_day (off by default): the final six UTC hours of yesterday's
    # climate day fall on the issue date; without them yesterday has 18 of 24
    # hours and drops out of training.
    end = issue.isoformat() if cfg.get("freshest_day") else (issue - dt.timedelta(days=1)).isoformat()
    obs = None
    if with_obs:
        src = truth_source(place)
        sid = src["id"]
        fn = src["fetch"] if fetch_obs is None else fetch_obs
        obs = _fetch_or_stale(f"{src['prefix']}_{sid}", hist / f"{src['prefix']}_daily_{sid}.json",
                              lambda: fn(sid, start, issue.isoformat()), log, stale, "station",
                              check=src["check"])
    fast = bool(cfg.get("fast_nightly"))
    weekly = fast and cfg.get("weekly_rebuild", True)
    state = (_read(hist / REBUILD_STATE) or {}) if weekly else {}
    if not isinstance(state, dict):
        state = {}
    out = rebuild if rebuild is not None else {}
    out.update(due=[], rebuilt=[], refused=[], not_compared=[], models={}, stitched={})
    prev = {}
    for m in cfg["deterministic_pool"]:
        model = api_id(cfg, m)
        path = hist / f"prev_{m}.json"

        def request(begin, finish):
            url = om.previous_runs_url(place["lat"], place["lon"], place["elevation_m"], model,
                                       begin, finish, leads=LEADS)
            return get(url, log=lambda k, d: log(m, k, d))

        if fast:
            # The signature also binds a stored copy to the query's model, grid and variables.
            key = om.previous_runs_url(place["lat"], place["lon"], place["elevation_m"], model,
                                       "START", "END", leads=LEADS)
            cached = previous_history.read_saved(path, key)
            rejected = cached is None and previous_history.signed(path)
            if rejected:
                # Failed its integrity or request check: never used, not even after a
                # refusal (review, 30 Nov 2026). The full download below replaces it.
                log(m, "history_rejected", "saved copy failed its signature check; not used")
            entry = state.get(m) if isinstance(state.get(m), dict) else {}
            due = weekly and rebuild_due(entry, issue)
            if due:
                out["due"].append(m)

            def fetch(m=m, key=key, cached=cached, entry=entry, due=due):
                if not due:
                    return previous_history.update(cached, key, start, end, request)
                try:
                    full = previous_history.update(None, key, start, end, request)
                except Exception as e:
                    # Retried every night until it succeeds; tonight falls back to the
                    # warm path (no second full request if there is no saved copy).
                    log(m, "rebuild_refused", e)
                    out["refused"].append({"model": m, "why": _why(e)})
                    state[m] = {"last": entry.get("last"),
                                "pending_since": entry.get("pending_since") or issue.isoformat()}
                    if cached is None:
                        raise
                    return previous_history.update(cached, key, start, end, request)
                state[m] = {"last": issue.isoformat(), "pending_since": None}
                out["rebuilt"].append(m)
                warm = previous_history.stitched(cached, full, start, end)
                if warm is None:
                    out["not_compared"].append(m)
                else:
                    out["stitched"][m] = warm
                    out["models"][m] = previous_history.drift(warm, full)
                return full

            # On a refusal, use the verified copy; before one exists (first enabled
            # night), an unsigned copy from the default path that validates and
            # answers this place's request. A rejected signed copy: nothing.
            p = _fetch_or_stale(m, path, fetch, log, stale, "previous_runs",
                                read_saved=lambda cached=cached, rejected=rejected:
                                cached if cached is not None else None if rejected
                                else previous_history.read_legacy(path, place["lat"], place["lon"],
                                                                  place["elevation_m"]),
                                check=pull_problem)
        else:
            p = _fetch_or_stale(m, path, lambda: request(start, end), log, stale, "previous_runs",
                                check=pull_problem)
        if p is not None:
            prev[m] = p
    if out["due"]:
        _write_json(hist / REBUILD_STATE, state)
    return obs, prev


def largest_weight_change(stitched: dict, full: dict) -> dict | None:
    """The largest change in any learned weight between scores built from the
    stitched (warm path) histories and from the full download."""
    best = None
    for lead, by_var in (full.get("leads") or {}).items():
        for var, stats in by_var.items():
            other = (((stitched.get("leads") or {}).get(lead) or {}).get(var) or {}).get("sources") or {}
            for source, x in (stats.get("sources") or {}).items():
                a, b = (other.get(source) or {}).get("weight"), x.get("weight")
                if a is None or b is None:
                    continue
                change = round(abs(b - a), 4)
                if best is None or change > best["change"]:
                    best = {"lead": int(lead), "variable": var, "source": source,
                            "stitched": a, "full": b, "change": change}
    return best


def _append_drift(store: Path, place_id: str, record: dict) -> None:
    path = store / place_id / "history" / REBUILD_DRIFT
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(record, separators=(",", ":")) + "\n")


def drift_record(rebuild: dict, issue: dt.date, now: int, weight_change: dict | None) -> dict:
    """One short line for <place>/history/rebuild_drift.jsonl: did provider
    revisions older than the seven-day overlap change the history or the weights?"""
    models = rebuild["models"]
    total = {k: sum(d[k] for d in models.values())
             for k in ("values_compared", "values_changed", "values_filled", "values_cleared")}
    return {"issue_date": issue.isoformat(), "computed_at": iso(now),
            "rebuilt": rebuild["rebuilt"], "refused": rebuild["refused"],
            "not_compared": rebuild["not_compared"], **total,
            "unchanged": sorted(m for m, d in models.items()
                                if not (d["values_changed"] or d["values_filled"] or d["values_cleared"])),
            "models": {m: d for m, d in sorted(models.items())
                       if d["values_changed"] or d["values_filled"] or d["values_cleared"]},
            "largest_weight_change": weight_change}


def long_days(issue: dt.date) -> list[dt.date]:
    """Run dates Single Runs needs for days 8 to 14 on `issue`."""
    first = max(hz.SINGLE_RUNS_FROM, issue - dt.timedelta(days=HISTORY_DAYS))
    return [first + dt.timedelta(days=i) for i in range((issue - first).days)]


def fetch_long(place: dict, cfg: dict, store: Path, issue: dt.date, get=om.get_json,
               fetch_normal=hz.fetch_normal_records, log=None, echo=print,
               stale: list | None = None) -> tuple:
    """Single Runs for days 8 to 14 (only runs not yet saved) and the normal."""
    days = long_days(issue)
    got = hz.fetch_single_runs(place, cfg["deterministic_pool"], days, store, get=get, log=log,
                         echo=lambda *a: None,
                         api_ids={m: api_id(cfg, m) for m in cfg["deterministic_pool"]})
    if stale is not None:
        stale += [{"download": "single_run", "used": None, **x} for x in got.get("lost", [])]
    long = {m: hz.single_runs_daily(store, place["id"], m, leads=LONG_LEADS,
                                    hour_ending_rain=cfg.get("hour_ending_rain", False))
            for m in cfg["deterministic_pool"]}
    long = {m: d for m, d in long.items() if d}
    cid = (place.get("normal") or {}).get("climate_id")
    normal = None
    if cid:
        path = store / place["id"] / "history" / f"normal_records_{cid}.json"
        recs = _fetch_or_stale(f"normal_{cid}", path, lambda: fetch_normal(cid), log, stale, "normal") \
            if not path.exists() else json.loads(path.read_text())
        if recs:
            normal = hz.daily_normal(recs)
    return long, normal


# --- habit fixes and weights ------------------------------------------------

def _joint(C: pd.DataFrame | None) -> dict:
    """{"joint": the pair matrix of rule R1} for scores.json, {} outside its days."""
    return {} if C is None else {"joint": {"sources": list(C.columns), "matrix": [[_num(v) for v in r] for r in C.to_numpy()]}}


SKY_SPENT = [0.0]  # seconds this run spent on rule T1's downloads, for all places together (airscore.BUDGET_S)


def fetch_sky(place: dict, cfg: dict, store: Path, issue: dt.date, get=om.get_json, log=print) -> dict:
    """Each source's daily cloud, wind and humidity by lead over the history window, for rule T1.
    Open-Meteo Previous Runs, three variables on T1's leads, kept as history/prev_sky_<source>.json the
    way airscore keeps wind and humidity: a normal night asks for the last days only, a refused source
    keeps its saved copy, and the downloads have their own time limit. {} when nothing could be read."""
    got = airscore.forecasts(place, cfg, store, issue, get, log, variables=tuple(SKY.values()), name="sky",
                             days=HISTORY_DAYS, leads=cs.T1_LEADS, spent=SKY_SPENT)
    sky = {m: previous_runs_means(p, cs.T1_LEADS) for m, p in got.items()}
    return {m: d for m, d in sky.items() if d}


def sky_frame(sky: dict, models: dict, lead: int) -> pd.DataFrame:
    """Rule T1's weather by target day at one lead: the median source's cloud, wind and humidity, and
    log(1 + the median source's rain)."""
    out = {k: pd.DataFrame({m: d[lead][k] for m, d in sky.items() if lead in d and k in d[lead]}).median(axis=1)
           for k in SKY}
    rain = pd.DataFrame({m: d[lead]["pcp"] for m, d in models.items() if lead in d and "pcp" in d[lead]}).median(axis=1)
    return pd.DataFrame({**out, "rain": np.log1p(rain.clip(lower=0))})


def _weather(st: dict, names: list[str]) -> dict:
    """{"t1": rule T1's numbers for publish} for scores.json, {} without them. Unrounded, and with the
    flat habit, squared misses and pair matrix again, so the live day equals the tested script to 1e-6.
    last: the station's value on the day before the issue date."""
    t = st.get("t1")
    if t is None:
        return {}
    C = st["joint"]
    return {"t1": {"sources": names, "flat": [_num(st["habit_fix"][m], None) for m in names],
                   "habit": [_num(t["habit"][m], None) for m in names],
                   "mse": [_num(st["mse"][m], None) for m in names],
                   "joint": None if C is None else [[_num(v, None) for v in r]
                                                    for r in C.reindex(index=names, columns=names).to_numpy()],
                   "usual": {k: _num(v, None) for k, v in t["usual"].items()}, "last": _num(t["last"], None),
                   "consensus_mae": _num(t["consensus_mae"]), "consensus_days": _int(t["consensus_days"]),
                   "spread_ref": _num(t["spread_ref"])}}


def _weather_rows(t: dict) -> dict:
    """One lead and variable of weather_rows.json: the place's sums and newest days for pool_weather."""
    return {"n": t["n"], "G": [[_num(v, None) for v in r] for r in t["G"]], "h": [_num(v, None) for v in t["h"]],
            "rows": [[_num(v, 6) for v in r] for r in t["rows"]]}


def _rain_source(st: dict, m: str) -> dict:
    return {"mae": _num(st["mae"][m]), "mse": _num(st["mse"][m]), "brier": _num(st["brier"][m]),
            **({"cut": _num(st["cut"][m]), "cut_brier": _num(st["cut_brier"][m])} if "cut" in st else {})}


def build_scores(obs: pd.DataFrame, prev: dict, pool: list[str], issue: dt.date,
                 long: dict | None = None, normal: pd.DataFrame | None = None,
                 rain_chance_mode: str | None = None, *,
                 hour_ending_rain: bool = False, freshest_day: bool = False,
                 rain_trim: bool = False, sky: dict | None = None, rows: dict | None = None) -> dict:
    """Stats per lead and variable as known on the issue date.
    Days 1 to 7 from Previous Runs, days 8 to 14 from Single Runs, plus the
    normal as one more source from NORMAL_FROM_LEAD. sky (fetch_sky): adds rule T1's
    numbers ("t1") to highs and lows on its leads, and fills rows for pool_weather."""
    short = {m: previous_runs_daily(p, leads=LEADS, hour_ending_rain=hour_ending_rain) for m, p in prev.items()}
    long = long or {}
    start = obs.index.min()
    span = pd.date_range(start, issue + dt.timedelta(days=max(ALL_LEADS)), freq="D").date
    N = hz.normal_for(normal, span) if normal is not None else None
    leads_out = {}
    for lead in ALL_LEADS:
        models = short if lead in LEADS else long
        if not any(lead in d for d in models.values()):
            continue
        out = {}
        raw = {}
        weather = sky_frame(sky, models, lead) if sky and lead in cs.T1_LEADS else None
        for var in ("tmax", "tmin", "pcp"):
            first = hz.PCP_NORMAL_FROM_LEAD if var == "pcp" else hz.NORMAL_FROM_LEAD
            use_normal = N is not None and lead >= first
            names = pool + ([NORMAL] if use_normal else [])
            F = pd.DataFrame({m: d[lead][var] for m, d in models.items() if lead in d})
            if use_normal:
                F[NORMAL] = N[var]
            F = F.reindex(columns=names)
            if var == "pcp":
                temperature = (cs.rain_temperature(raw["tmax"], raw["tmin"])
                               if rain_trim and lead in cs.RAIN_LEADS else None)
                st = cs.precip_stats(F, obs[var], lead, issue, temperature)
                w = (cs.rain_weights(st["mse"], st["mse"].notna()) if lead in cs.ADAPTIVE_RAIN_LEADS
                     else cs.weights_from_error(st["mae"], guardrails=False))
                out[var] = {"consensus_mae": _num(st["consensus_mae"]),
                            "consensus_days": _int(st["consensus_days"]),
                            "sources": {m: {**_rain_source(st, m), "weight": _num(w[m]), "days": _int(st["days"][m])}
                                        for m in names}}
                if "trim" in st:
                    out[var]["trim"] = st["trim"]
            else:
                raw[var] = F
                st = cs.temperature_stats(F, obs[var], lead, issue, weather)
                w = cs.temperature_weights(st["mse"], st["mse"].notna(), st["joint"])
                out[var] = {"consensus_mae": _num(st["consensus_mae"]),
                            "consensus_days": _int(st["consensus_days"]),
                            "spread_ref": _num(st["spread_ref"]), **_joint(st["joint"]), **_weather(st, names),
                            "sources": {m: {"habit_fix": _num(st["habit_fix"][m]),
                                            "mse": _num(st["mse"][m]), "weight": _num(w[m]),
                                            "mae": _num(st["mae"][m]), "days": _int(st["days"][m]),
                                            "bias_days": _int(st["bias_days"][m])}
                                        for m in names}}
                if rows is not None and "t1" in st:
                    rows.setdefault(str(lead), {})[var] = _weather_rows(st["t1"])
        if rain_chance_mode == "learned" and lead >= hz.RAIN_TEST_FROM_LEAD and N is not None:
            rain = pd.DataFrame({m: daily[lead]["pcp"] for m, daily in models.items()
                                 if lead in daily and "pcp" in daily[lead]})
            out["pcp"]["vote_share"] = hz.fit_rain_vote_share(
                hz.model_wet_vote(rain), N["wet_share"], obs["pcp"], issue)
        leads_out[str(lead)] = out
    seen = obs[(obs.index < issue)].dropna(how="all")
    targets = [issue + dt.timedelta(days=L) for L in ALL_LEADS]
    normal_out = None
    if N is not None:
        normal_out = {d.isoformat(): {k: _num(N.at[d, k]) for k in ("tmax", "tmin", "pcp", "wet_share")}
                      for d in targets}
    pop_note = ("from pop_mix_from_lead, chance of precip = (share of sources "
                "with 1 mm or more + normal wet_share) / 2")
    if N is not None and rain_chance_mode in ("normal", "learned"):
        description = ("normal wet-day share" if rain_chance_mode == "normal" else
                       "past-data fitted vote share, falling back to half the vote")
        pop_note += f". From day {hz.RAIN_TEST_FROM_LEAD} the experiment uses {description}."
    return {
        "format": SCORES_FORMAT,
        "issue_date": issue.isoformat(),
        "obs_through": seen.index.max().isoformat() if len(seen) else None,
        "windows": windows(issue),
        "sources_with_history": sorted(short),
        "sources_missing": [m for m in pool if m not in short],
        "long_sources_with_history": sorted(long),
        "method": {**{k: True for k, on in (("freshest_day", freshest_day),
                                                ("hour_ending_rain", hour_ending_rain)) if on},
                   "history": "Open-Meteo Previous Runs API (days 1 to 7), "
                              "Single Runs API 00 UTC (days 8 to 14)",
                   "bias_days": cs.BIAS_DAYS, "weight_days": cs.WEIGHT_DAYS,
                   "floor": cs.FLOOR, "cap": cs.CAP, "climate_day_offset_h": CLIMATE_DAY_OFFSET_H,
                   "normal_from_lead": hz.NORMAL_FROM_LEAD if N is not None else None,
                   "pcp_normal_from_lead": hz.PCP_NORMAL_FROM_LEAD if N is not None else None,
                   "pop_mix_from_lead": hz.POP_MIX_FROM_LEAD if N is not None else None,
                   "pop_note": pop_note,
                   "ensembles": "pulled, stored and scored every refresh; no weight until 60+ "
                                "days of our own record and a backtest shows they help",
                   "weight_note": "weight = share if every source has a forecast; "
                                  "publish re-splits among sources present"},
        "normal": normal_out,
        "leads": leads_out,
    }


def airport_point(place: dict) -> dict:
    """The place with the truth station's point in place of the town's (a
    town blend's weights come from there, to-do #71)."""
    a = place["town_blend"]["airport"]
    return {**place, "lat": a["lat"], "lon": a["lon"], "elevation_m": a["elevation_m"]}


def build_town_scores(obs_air: pd.DataFrame, town: pd.DataFrame, prev_air: dict, prev_town: dict,
                      pool: list[str], issue: dt.date, *, hour_ending_rain: bool = False) -> dict:
    """Scores for a town blend (backend/wxc/townblend.py, candidate (c)): only
    the scored leads and variables. Each source's weight from its record at the
    airport point against the truth station; its habit fix, its miss and the
    consensus's own miss (for Certainty) at the town point against the town series."""
    air = {m: previous_runs_daily(p, leads=LEADS, hour_ending_rain=hour_ending_rain)
           for m, p in prev_air.items()}
    short = {m: previous_runs_daily(p, leads=LEADS, hour_ending_rain=hour_ending_rain)
             for m, p in prev_town.items()}
    leads_out = {}
    for lead in tb.SCORED_LEADS:
        out = {}
        for var in tb.SCORED_VARS:
            Ft = pd.DataFrame({m: d[lead][var] for m, d in short.items() if lead in d}).reindex(columns=pool)
            Fa = pd.DataFrame({m: d[lead][var] for m, d in air.items() if lead in d}).reindex(columns=pool)
            if not len(Ft.index) or not len(town.index) or not len(obs_air.index):
                continue
            st = tb.lead_stats(Fa, Ft, obs_air[var], town[var], lead, issue)
            w = cs.temperature_weights(st["mse"], st["mse"].notna(), st["joint"])
            out[var] = {"consensus_mae": _num(st["consensus_mae"]),
                        "consensus_days": _int(st["consensus_days"]),
                        "spread_ref": _num(st["spread_ref"]), **_joint(st["joint"]),
                        "sources": {m: {"habit_fix": _num(st["habit_fix"][m]),
                                        "mse": _num(st["mse"][m]), "weight": _num(w[m]),
                                        "mae": _num(st["mae"][m]), "days": _int(st["days"][m]),
                                        "bias_days": _int(st["bias_days"][m]),
                                        "weight_days": _int(st["weight_days"][m])}
                                    for m in pool}}
        Fa = pd.DataFrame({m: d[lead]["pcp"] for m, d in air.items() if lead in d}).reindex(columns=pool)
        if out and "pcp" in obs_air and len(Fa.index) and len(obs_air.index):
            # The town has no rain gauge: each source's rain record comes from the airport's (23 Dec 2026).
            st = cs.precip_stats(Fa, obs_air["pcp"], lead, issue)
            out[tb.AIRPORT_RAIN] = {"sources": {m: {**_rain_source(st, m), "days": _int(st["days"][m])} for m in pool}}
        if out:
            leads_out[str(lead)] = out
    seen = town[(town.index < issue)].dropna(how="all")
    seen_air = obs_air[(obs_air.index < issue)].dropna(how="all")
    return {
        "format": SCORES_FORMAT,
        "issue_date": issue.isoformat(),
        "obs_through": seen.index.max().isoformat() if len(seen) else None,
        "airport_obs_through": seen_air.index.max().isoformat() if len(seen_air) else None,
        "windows": windows(issue),
        "sources_with_history": sorted(short),
        "sources_missing": [m for m in pool if m not in short],
        "airport_sources_with_history": sorted(air),
        "long_sources_with_history": [],
        "scored": {"leads": list(tb.SCORED_LEADS), "vars": list(tb.SCORED_VARS)},
        "method": {**({"hour_ending_rain": True} if hour_ending_rain else {}),
                   "town_blend": tb.METHOD,
                   "history": "Open-Meteo Previous Runs API (days 1 to 7) at the town point "
                              "and at the truth station's point",
                   "weights": "inverse 60-day squared error at the truth station's point, after "
                              "that point's own habit fix, against the truth station",
                   "habit_fix": "30-day bias at the town point against the town series",
                   "town_series": "town station daily max and min of hourly means, corrected to "
                                  "true extremes (backend/wxc/townblend.py SPOT_GAP)",
                   "rain": "weights from each source's record at the airport gauge (days 1 to 5)",
                   "unscored": "days 8 to 14: plain average, no Certainty; precipitation is not scored at the town",
                   "bias_days": cs.BIAS_DAYS, "weight_days": cs.WEIGHT_DAYS,
                   "floor": cs.FLOOR, "cap": cs.CAP, "climate_day_offset_h": CLIMATE_DAY_OFFSET_H,
                   "weight_note": "weight = share if every source has a forecast; "
                                  "publish re-splits among sources present"},
        "normal": None,
        "leads": leads_out,
    }


# --- our own stored pulls vs the station ------------------------------------

def _daily_from_pull(rec: dict, *, hour_ending_rain: bool = False) -> pd.DataFrame | None:
    h = rec["response"]["hourly"]
    if rec["kind"] == "deterministic":
        if "temperature_2m" not in h:
            return None
        return hourly_to_daily(h["time"], h["temperature_2m"], h.get("precipitation"),
                               hour_ending_rain=hour_ending_rain)
    # ensemble: daily values per member, then the member average
    days = []
    for k in h:
        if k.startswith("temperature_2m"):
            suffix = k[len("temperature_2m"):]
            days.append(hourly_to_daily(h["time"], h[k], h.get("precipitation" + suffix),
                                       hour_ending_rain=hour_ending_rain))
    return pd.concat(days).groupby(level=0).mean() if days else None


def live_scores(store: Path, place_id: str, obs: pd.DataFrame, *, hour_ending_rain: bool = False) -> pd.DataFrame:
    """Every stored pull's daily forecast next to the station, by lead."""
    rows = []
    for f in pull_paths(store / place_id, "????-??-??/*.json"):
        rec = read_pull(f)
        daily = _daily_from_pull(rec, hour_ending_rain=hour_ending_rain)
        if daily is None:
            continue
        fetched = dt.datetime.strptime(rec["fetched_at"], "%Y-%m-%dT%H:%M:%SZ")
        issue = (fetched + dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)).date()
        for target, r in daily.iterrows():
            lead = (target - issue).days
            if lead not in LIVE_LEADS or target not in obs.index:
                continue
            for var in ("tmax", "tmin", "pcp"):
                fc, ob = r.get(var), obs.at[target, var]
                if pd.notna(fc) and pd.notna(ob):
                    rows.append({"issue_date": issue, "fetched_at": rec["fetched_at"],
                                 "source": rec["source"], "kind": rec["kind"], "lead": lead,
                                 "target_date": target, "var": var, "forecast": round(fc, 2),
                                 "obs": ob, "error": round(fc - ob, 2)})
    cols = ["issue_date", "fetched_at", "source", "kind", "lead", "target_date", "var",
            "forecast", "obs", "error"]
    return pd.DataFrame(rows, columns=cols)


def live_summary(store: Path, place_id: str, live: pd.DataFrame, issue: dt.date,
                 leads=ALL_LEADS) -> dict:
    """Our own record: every stored deterministic pull scored against the
    station, per source, lead and variable, over the same 60 target days as
    the archive window. One forecast per source, issue date and target: the
    last pull fetched that issue date. A miss is given only with
    LIVE_MIN_DAYS or more days; before that only the count."""
    pulls = sorted(p.name for p in (store / place_id).glob("????-??-??") if p.is_dir())
    since = pulls[0] if pulls else None
    w = windows(issue)["miss"]
    d = live[live["kind"] == "deterministic"].copy() if len(live) else live
    if len(d):
        d["target_date"] = pd.to_datetime(d["target_date"]).dt.date
        d = d[(d["target_date"] >= dt.date.fromisoformat(w["from"]))
              & (d["target_date"] <= dt.date.fromisoformat(w["to"]))]
        d = d.sort_values("fetched_at").groupby(
            ["source", "lead", "var", "issue_date", "target_date"], as_index=False).last()
    out = {"since": since, "window": w, "min_days": LIVE_MIN_DAYS, "leads": {}}
    for lead in leads:
        x = d[d["lead"] == lead] if len(d) else d
        lead_out = {"days": int(x["target_date"].nunique()) if len(x) else 0, "sources": {}}
        for (m, var), g in (x.groupby(["source", "var"]) if len(x) else []):
            n = int(g["target_date"].nunique())
            lead_out["sources"].setdefault(m, {})[var] = {
                "mae": _num(g["error"].abs().mean()) if n >= LIVE_MIN_DAYS else None, "days": n}
        out["leads"][str(lead)] = lead_out
    return out


CONSENSUS_LOG = "consensus_log.jsonl"   # written by publish.py
CERTAINTY_TOLERANCE_C = 2.0             # certainty.py: within 2 deg C


CONSENSUS_COLS = ["issue_date", "issued_at", "lead", "target_date", "high", "obs_high", "low", "obs_low",
                  "precip_mm", "precip_chance", "obs_precip", "certainty"]


def _lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in (path.read_text().splitlines() if path.exists() else []) if x.strip()]


def _match(rec: dict, obs: pd.DataFrame, extra: dict) -> list[dict]:
    """One logged issue's days next to the station. Each day starts
    [lead, high, low, precip_mm, precip_chance, certainty]; anything after
    (the ledger's weights) is not scored here."""
    issue = dt.date.fromisoformat(rec["issue_date"])
    rows = []
    for lead, high, low, mm, chance, certainty, *_ in rec["days"]:
        target = issue + dt.timedelta(days=lead)
        if target not in obs.index:
            continue
        o = obs.loc[target]
        rows.append({**extra, "issue_date": issue, "issued_at": rec["issued_at"], "lead": lead,
                     "target_date": target,
                     "high": high, "obs_high": _num(o["tmax"]),
                     "low": low, "obs_low": _num(o["tmin"]),
                     "precip_mm": mm, "precip_chance": chance, "obs_precip": _num(o["pcp"]),
                     "certainty": certainty})
    return rows


def consensus_scores(store: Path, place_id: str, obs: pd.DataFrame) -> pd.DataFrame:
    """Every logged consensus (one line per issue date, the last publish of
    that date) next to the station, by lead."""
    rows = [r for rec in _lines(store / place_id / CONSENSUS_LOG) for r in _match(rec, obs, {})]
    return pd.DataFrame(rows, columns=CONSENSUS_COLS)


LEDGER = "issue_ledger.jsonl"           # written by publish.py
LEDGER_SLOTS = ("morning", "evening")


def ledger_scores(store: Path, place_id: str, obs: pd.DataFrame) -> pd.DataFrame:
    """Every ledger line (the first publish from 13:00 UTC, "morning", and from
    01:00 UTC, "evening") next to the station, by lead. Same columns as
    consensus_scores plus the slot and its start."""
    rows = [r for rec in _lines(store / place_id / LEDGER)
            for r in _match(rec, obs, {"slot": rec["slot"], "slot_start": rec["slot_start"]})]
    return pd.DataFrame(rows, columns=["slot", "slot_start"] + CONSENSUS_COLS)


def consensus_summary(rows: pd.DataFrame, issue: dt.date, leads=ALL_LEADS) -> dict:
    """Our own consensus scored like the sources: the same 60 target days, a
    number only from LIVE_MIN_DAYS on. Also the chance of precipitation
    (Brier score, wet = 1 mm or more) and Certainty (said vs came true), the
    same measures backtest.py reports."""
    w = windows(issue)["miss"]
    d = rows
    if len(d):
        d = d[(d["target_date"] >= dt.date.fromisoformat(w["from"]))
              & (d["target_date"] <= dt.date.fromisoformat(w["to"]))]

    def miss(fc, ob):
        e = (pd.to_numeric(fc, errors="coerce") - pd.to_numeric(ob, errors="coerce")).dropna()
        return {"mae": _num(e.abs().mean()) if len(e) >= LIVE_MIN_DAYS else None, "days": int(len(e))}

    out = {}
    for lead in leads:
        x = d[d["lead"] == lead] if len(d) else d
        if not len(x):
            out[str(lead)] = {"days": 0}
            continue
        e = {"days": int(x["target_date"].nunique()),
             "high": miss(x["high"], x["obs_high"]), "low": miss(x["low"], x["obs_low"]),
             "rain": miss(x["precip_mm"], x["obs_precip"])}
        c = x[["precip_chance", "obs_precip"]].apply(pd.to_numeric, errors="coerce").dropna()
        wet = (c["obs_precip"] >= cs.WET_MM).astype(float)
        e["chance"] = {"brier": _num(((c["precip_chance"] / 100 - wet) ** 2).mean())
                       if len(c) >= LIVE_MIN_DAYS else None, "days": int(len(c))}
        k = x[["certainty", "high", "obs_high"]].apply(pd.to_numeric, errors="coerce").dropna()
        hit = ((k["high"] - k["obs_high"]).abs() < CERTAINTY_TOLERANCE_C).astype(float)
        enough = len(k) >= LIVE_MIN_DAYS
        e["certainty"] = {"said": _num(k["certainty"].mean() / 100) if enough else None,
                          "came_true": _num(hit.mean()) if enough else None, "days": int(len(k))}
        out[str(lead)] = e
    return out


# --- the nightly job --------------------------------------------------------

REJECTED = "scores_rejected.json"  # why the last candidate was not promoted


class ScoresRejected(RuntimeError):
    """New scores were not good enough to replace the last good ones."""

    def __init__(self, why: list[str], kept: dict | None):
        self.why, self.kept = why, kept
        what = (f"kept the scores for issue date {kept['issue_date']} (computed {kept['computed_at']})"
                if kept else "no earlier scores to keep")
        super().__init__(f"new scores not used ({'; '.join(why)}); {what}")


def why_unusable(scores: dict) -> list[str]:
    """Why a candidate cannot replace the last good scores; empty if it can.
    Every lead 1 to 7 needs, for highs and for lows, at least one source with
    a habit fix and an error (so the blend has a number) and the consensus's
    own recent miss (so Certainty has one). Every lead 1 to 14 also needs
    precipitation (a source with an error) and every lead 8 to 14 highs and
    lows (a source with a habit fix and an error), each from a source other
    than the normal (to-do #57: a candidate without Single Runs or without
    precipitation stats is not promoted). A town blend (scores["scored"],
    to-do #71) needs only its scored leads and variables, each as days 1 to 7."""
    scored = scores.get("scored")  # a town blend: only its scored leads and variables
    missing: dict[str, list[int]] = {}
    for L in (scored["leads"] if scored else ALL_LEADS):
        lead = (scores.get("leads") or {}).get(str(L)) or {}
        for var in (scored["vars"] if scored else ("tmax", "tmin", "pcp")):
            v = lead.get(var) or {}
            srcs = v.get("sources") or {}
            if var == "pcp":
                ok = any(st.get("mae") is not None for m, st in srcs.items() if m != NORMAL)
            else:
                ok = any(st.get("habit_fix") is not None and st.get("mse") is not None
                         for m, st in srcs.items() if L in LEADS or m != NORMAL)
            if not lead:
                key = "no stats"
            elif not ok:
                key = (f"{var}: no source with an error" if var == "pcp"
                       else f"{var}: no source with a habit fix and an error")
            elif var != "pcp" and L in LEADS and v.get("consensus_mae") is None:
                key = f"{var}: no recent consensus miss"
            else:
                continue
            if L not in missing.setdefault(key, []):
                missing[key].append(L)
    return [f"{_days(ls)}: {key}" for key, ls in missing.items()]


def _days(leads: list[int]) -> str:
    if len(leads) > 1 and leads == list(range(leads[0], leads[-1] + 1)):
        return f"days {leads[0]} to {leads[-1]}"
    return ("day " if len(leads) == 1 else "days ") + ", ".join(map(str, leads))


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text()) if path.exists() else None
    except ValueError:
        return None


def rejection(store: Path, place_id: str, issue: dt.date) -> dict | None:
    """The record of a candidate rejected for this issue date, if any (and not
    since replaced by a promoted one: promotion deletes it)."""
    r = _read(store / place_id / REJECTED)
    return r if r and r.get("issue_date") == issue.isoformat() else None


def already_scored(store: Path, place_id: str, issue: dt.date, *, freshest_day: bool = False,
                   hour_ending_rain: bool = False) -> bool:
    """True when scores.json is for this issue date and already has the
    station's day before it. The nightly workflow runs twice; the second run
    only rescores if ECCC had not posted yesterday's values by the first.
    False while today's last attempt was rejected, so a later run tries again."""
    p = store / place_id / "scores.json"
    if not p.exists():
        return False
    s = json.loads(p.read_text())
    done = (issue - dt.timedelta(days=1)).isoformat()
    lagged = ((s.get("truth") or {}).get("network") or "").upper() == "NOAA"
    obs_ok = bool(s.get("obs_through")) if lagged else (s.get("obs_through") or "") >= done
    return (s.get("issue_date") == issue.isoformat() and obs_ok
            and not s.get("downloads_stale") and s.get("format") == SCORES_FORMAT
            and (s.get("method") or {}).get("freshest_day", False) == freshest_day
            and (s.get("method") or {}).get("hour_ending_rain", False) == hour_ending_rain
            and rejection(store, place_id, issue) is None)


def limit_losses(store: Path, place_id: str, issue: dt.date) -> list[dict]:
    """Downloads that today's scoring could not refresh because Open-Meteo
    refused them for a rate limit. Empty if the place has no scores for this
    issue date (not scored today) or nothing was refused. A candidate rejected
    today counts: its losses are the most recent attempt's."""
    r = rejection(store, place_id, issue)
    if r is not None:
        return [x for x in r.get("downloads_stale") or [] if x.get("why") == "limit"]
    s = _read(store / place_id / "scores.json")
    if not s or s.get("issue_date") != issue.isoformat():
        return []
    return [x for x in s.get("downloads_stale") or [] if x.get("why") == "limit"]


def score(place: dict, cfg: dict, store: Path, issue: dt.date | None = None,
          get=om.get_json, fetch_obs=None,
          fetch_normal=hz.fetch_normal_records, echo=print, now: int | None = None,
          fetch_hours=None) -> dict:
    now = int(time.time() if now is None else now)
    issue = issue or issue_date_now(now)
    pid = place["id"]
    log = refusal_logger(store, pid, echo)
    stale: list[dict] = []
    rebuild: dict = {}
    if fetch_hours is None and fetch_obs is None:  # a caller with its own station data brings its own hours
        fetch_hours = eccc._get
    if tb.is_town_blend(place):
        scores, live_obs = _town_blend_scores(place, cfg, store, issue, get, fetch_obs, log, stale, now)
        return _finish(place, cfg, store, issue, now, scores, live_obs, stale, log,
                       {"truth": place["truth"], "town_station": place["town_blend"]["town_station"],
                        "credit": [om.CREDIT, tb.ECCC_ARCHIVE_CREDIT, tb.CREDIT]},
                       hours=(get, fetch_hours) if fetch_hours else None)
    if tb.nearby_station(place):
        return _nearby_scores(place, cfg, store, issue, get, log, stale, now, fetch_hours)
    src = truth_source(place)
    obs_payload, prev = fetch_history(place, cfg, store, issue, get, fetch_obs, log, stale, rebuild)
    if obs_payload is None:
        if rebuild["due"]:  # the histories were rebuilt; keep the value drift without weights
            _append_drift(store, pid, drift_record(rebuild, issue, now, None))
        raise RuntimeError("no station observations, scores not updated")
    obs = src["parse"](obs_payload)
    if place.get("light"):  # job 31: days 8 to 14 stay a plain average; the 200-day Single Runs
        long, normal = {}, None  # backfill (about 1,800 calls a place) is not worth it for a test place
    else:
        long, normal = fetch_long(place, cfg, store, issue, get, fetch_normal, log, echo, stale)
    flags = {k: bool(cfg.get(k, False)) for k in CLIMATE_DAY_FLAGS}
    flags["rain_trim"] = bool(cfg.get("rain_trim") and not place.get("light"))
    rows: dict = {}  # rule T1: without its cloud, wind and humidity history a place keeps the method before it
    sky = fetch_sky(place, cfg, store, issue, get, echo) if cfg.get("weather_correction") else None
    scores = build_scores(obs, prev, cfg["deterministic_pool"], issue, long, normal,
                          rain_chance_mode=place.get("experimental_long_rain_chance"), sky=sky, rows=rows, **flags)
    if place.get("light"):  # job 31: only days 1 to 7 are scored (wxc.townblend.scored)
        scores["scored"] = {"leads": list(tb.SCORED_LEADS), "vars": ["tmax", "tmin", "pcp"]}
    if rebuild["due"]:
        # Weekly rebuild: the same scores built from the stitched histories show
        # how much the revisions the warm path cannot see moved the weights.
        change = None
        if rebuild["stitched"]:
            warm = build_scores(obs, {**prev, **rebuild["stitched"]}, cfg["deterministic_pool"], issue,
                                long, normal, rain_chance_mode=place.get("experimental_long_rain_chance"),
                                **flags)
            change = largest_weight_change(warm, scores)
        _append_drift(store, pid, drift_record(rebuild, issue, now, change))
    return _finish(place, cfg, store, issue, now, scores, obs, stale, log,
                   {"truth": place["truth"], "credit": [om.CREDIT, src["credit"]]},
                   hours=(get, fetch_hours) if fetch_hours else None, rows=rows)


def _nearby_scores(place, cfg, store, issue, get, log, stale, now, fetch_hours) -> dict:
    """A place whose truth is the BC air station beside it: the usual temperature method on days 1 to 7."""
    rebuild: dict = {}
    _, prev = fetch_history(place, cfg, store, issue, get, None, log, stale, rebuild, with_obs=False)
    obs = tb.town_series(tb.fetch_town_hours(place, store, now, log, stale))
    if rebuild["due"]:
        _append_drift(store, place["id"], drift_record(rebuild, issue, now, None))
    if obs.empty:
        raise RuntimeError("no hours from the nearby station, scores not updated")
    flags = {k: bool(cfg.get(k, False)) for k in CLIMATE_DAY_FLAGS}
    rows: dict = {}
    sky = fetch_sky(place, cfg, store, issue, get) if cfg.get("weather_correction") else None
    scores = build_scores(obs, prev, cfg["deterministic_pool"], issue, sky=sky, rows=rows, **flags)
    for lead in scores["leads"].values():
        lead.pop("pcp", None)  # no gauge
    scores["scored"] = {"leads": list(tb.SCORED_LEADS), "vars": list(tb.SCORED_VARS)}
    return _finish(place, cfg, store, issue, now, scores, obs, stale, log,
                   {"truth": place["truth"], "credit": [om.CREDIT, tb.CREDIT]},
                   hours=(get, fetch_hours) if fetch_hours else None, rows=rows)


def _town_blend_scores(place, cfg, store, issue, get, fetch_obs, log, stale, now) -> tuple:
    """A town blend's candidate scores and the series its live record is
    scored against (the town series). Both points' Previous Runs, the truth
    station's archive and the town station's hours, each with the usual
    retries and saved-copy fallback. Never airport weights without the town
    habit fix: without the town series the candidate has no scored stats and
    why_unusable rejects it, so the last good scores stay."""
    pid = place["id"]
    flags = {k: bool(cfg.get(k, False)) for k in CLIMATE_DAY_FLAGS}
    first = len(stale)
    rebuild_air: dict = {}
    obs_payload, prev_air = fetch_history(airport_point(place), cfg, store, issue, get, fetch_obs,
                                          log, stale, rebuild_air, history_subdir="airport")
    for x in stale[first:]:
        x["point"] = "airport"
    rebuild: dict = {}
    _, prev_town = fetch_history(place, cfg, store, issue, get, fetch_obs, log, stale, rebuild,
                                 with_obs=False)
    for point, r in (("airport", rebuild_air), ("town", rebuild)):
        if r["due"]:
            _append_drift(store, pid, {**drift_record(r, issue, now, None), "point": point})
    if obs_payload is None:
        raise RuntimeError("no truth station observations, scores not updated")
    obs_air = eccc.parse_daily(obs_payload)
    town = tb.town_series(tb.fetch_town_hours(place, store, now, log, stale))
    scores = build_town_scores(obs_air, town, prev_air, prev_town, cfg["deterministic_pool"], issue,
                               hour_ending_rain=flags["hour_ending_rain"])
    return scores, town


def _finish(place, cfg, store, issue, now, scores, obs, stale, log, about: dict, hours=None, rows=None) -> dict:
    """Live record, promotion rule and the score files, the same for every place.
    rows: the place's days for rule T1's pooled slopes, written beside its scores."""
    pid = place["id"]
    flags = {k: bool(cfg.get(k, False)) for k in CLIMATE_DAY_FLAGS}
    live = live_scores(store, pid, obs, hour_ending_rain=flags["hour_ending_rain"])
    ours = consensus_scores(store, pid, obs)
    issues = ledger_scores(store, pid, obs)
    summary = live_summary(store, pid, live, issue)
    summary["consensus"] = consensus_summary(ours, issue)
    summary["issues"] = {slot: consensus_summary(issues[issues["slot"] == slot], issue)
                         for slot in LEDGER_SLOTS}
    scores.update(place=pid, computed_at=iso(now), **about, downloads_stale=stale, live=summary)
    why = why_unusable(scores)
    if why:  # keep the last good scores; nothing else is written either
        old = _read(store / pid / "scores.json")
        kept = {"issue_date": old.get("issue_date"), "computed_at": old.get("computed_at")} if old else None
        _write_json(store / pid / REJECTED, {
            "rejected_at": iso(now), "issue_date": issue.isoformat(), "why": why,
            "kept": kept, "downloads_stale": stale,
            "sources_with_history": scores["sources_with_history"],
            "leads": sorted(int(L) for L in scores["leads"])})
        err = ScoresRejected(why, kept)
        log("scores", "scores_rejected", str(err))
        raise err
    # The five score files, all built before any is written (to-do #57).
    files = {store / pid / "scores.json": json.dumps(scores, separators=(",", ":")).encode()}
    hourly = hr.score(store, place, cfg, issue, now, write=False)
    try:
        air, truth = airscore.nightly(place, cfg, store, issue, *hours) if hours else (None, None)
        if hourly is None and truth is not None:  # no saved station hours of our own (Terrace)
            hourly = hr.score_from(store, place, cfg, issue, now, truth["temp"].dropna())
    except Exception as e:  # never blocks the temperature scores
        log("air", "error", e)
        air = (_read(store / pid / hr.SCORES) or {}).get("air")  # last night's record
    if air:
        hourly = {**(hourly or {"issue_date": issue.isoformat(), "computed_at": iso(now)}), "air": air}
    if hourly is not None:  # None: no saved station hours yet, the old file stays
        files[store / pid / hr.SCORES] = json.dumps(hourly, separators=(",", ":")).encode()
    files[store / pid / "live_scores.csv"] = live.to_csv(index=False).encode()
    files[store / pid / "live_consensus.csv"] = ours.to_csv(index=False).encode()
    files[store / pid / "live_issues.csv"] = issues.to_csv(index=False).encode()
    if rows:
        files[store / pid / WEATHER_ROWS] = json.dumps(
            {"issue_date": issue.isoformat(), "through": (issue - dt.timedelta(days=1)).isoformat(), "leads": rows},
            separators=(",", ":")).encode()
    replace_together(files)
    (store / pid / REJECTED).unlink(missing_ok=True)
    return {"scores": scores, "live": live, "hourly": hourly}


WEATHER_ROWS = "weather_rows.json"      # per place, beside scores.json: its days for rule T1's slopes
WEATHER_SLOPES = "weather_slopes.json"  # one file for all places, read by publish.py


def pool_weather(store: Path, place_ids: list[str], issue: dt.date, now: int | None = None) -> dict | None:
    """Rule T1's slopes, once a night after the places are scored. Per lead and variable: one pooled set
    over every place scored for this issue date with weather rows, and each place's own (the pooled set
    plus its offset, consensus.pooled_slopes). Each place also gets the recent miss of the rule as it
    would have run on the newest WEIGHT_DAYS known days, every day with the slopes known at its issue
    time: Certainty reads that. Writes data/store/weather_slopes.json; None when no place has rows."""
    now = int(time.time() if now is None else now)
    saved = {pid: r for pid in place_ids
             if (r := _read(store / pid / WEATHER_ROWS)) and r.get("issue_date") == issue.isoformat()}
    if not saved:
        return None
    out = {"issue_date": issue.isoformat(), "computed_at": iso(now), "pooled_from": sorted(saved),
           "method": {"half_life_days": cs.HALF_LIFE, "pool_penalty": cs.POOL_PENALTY,
                      "place_penalty": cs.STATION_PENALTY, "least_rows": cs.LEAST_ROWS, "largest_c": cs.LARGEST,
                      "values": list(cs.T1_SCALES)}, "leads": {}}
    for lead in cs.T1_LEADS:
        for var in ("tmax", "tmin"):
            cells = {pid: c for pid, r in saved.items() if (c := (r["leads"].get(str(lead)) or {}).get(var))}
            if not cells:
                continue
            G, h, n = (np.array([c[k] for c in cells.values()], float) for k in ("G", "h", "n"))
            width = max(len(c["rows"]) for c in cells.values())
            R = np.full((width, len(cells), 2 + len(cs.T1_SCALES)), np.nan)  # days ending the day before the issue date
            for j, c in enumerate(cells.values()):
                if c["rows"]:
                    R[width - len(c["rows"]):, j] = np.array(c["rows"], float)
            y, X = R[:, :, 0] - R[:, :, 1], R[:, :, 2:]
            ok = np.isfinite(y) & np.isfinite(X).all(axis=2)
            Xz = np.where(ok[:, :, None], X, 0.0)
            before = (G - np.einsum("tsp,tsq->spq", Xz, Xz), h - (Xz * np.where(ok, y, 0.0)[:, :, None]).sum(axis=0),
                      n - ok.sum(axis=0))                                    # the sums before the first row
            said = cs.weather_walk(y, X, lead, before)
            miss = np.abs(y - np.clip(np.where(np.isfinite(said), said, 0.0), -cs.LARGEST, cs.LARGEST))[-cs.WEIGHT_DAYS:]
            tonight = cs.pooled_slopes(G, h, n)
            entry = {"rows": int(n.sum()), "pooled": None if tonight is None else [_num(v, None) for v in tonight[0]],
                     "places": {}}
            for j, pid in enumerate(cells):
                days = int(np.isfinite(miss[:, j]).sum())
                entry["places"][pid] = {
                    "slopes": None if tonight is None else [_num(v, None) for v in tonight[1][j]],
                    "consensus_mae": _num(np.nanmean(miss[:, j])) if days >= LIVE_MIN_DAYS else None,
                    "consensus_days": days}
            out["leads"].setdefault(str(lead), {})[var] = entry
    _write_json(store / WEATHER_SLOPES, out)
    return out


def replace_together(files: dict[Path, bytes]) -> None:
    """Replace every file or none: write each to a temporary file, then rename
    them all; on any failure remove the temporary files and give the files
    already renamed their old bytes back, then raise."""
    old = {p: p.read_bytes() if p.exists() else None for p in files}
    tmps: dict[Path, Path] = {}
    done: list[Path] = []
    try:
        for p, data in files.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmps[p] = p.with_name(p.name + ".tmp")
            tmps[p].write_bytes(data)
        for p, tmp in tmps.items():
            os.replace(tmp, p)
            done.append(p)
    except BaseException:
        for tmp in tmps.values():
            tmp.unlink(missing_ok=True)
        for p in done:
            if old[p] is None:
                p.unlink(missing_ok=True)
            else:
                back = p.with_name(p.name + ".restore")
                back.write_bytes(old[p])
                os.replace(back, p)
        raise
