"""Test of adding NOAA AI-GFS and NOAA HGEFS to the pool (research only, no shipped change).

Pre-registered in docs/ALGORITHM.md, "Adding NOAA AI-GFS and NOAA HGEFS
(pre-registered 12 Dec 2026, before any result)". This script follows it:

- Methods: P, the shipped pool of 9 deterministic models (config/sources.json);
  P+A, P plus NOAA AI-GFS (ncep_aigfs025) as a tenth source; P+H, P plus the
  NOAA HGEFS ensemble mean (ncep_hgefs025_ensemble_mean) as one source. Same
  weights, guardrails, habit fix and climate day as shipped (wxc.consensus,
  wxc.daily, exactly as backend/scripts/backtest.py uses them).
- Data: Open-Meteo Previous Runs (leads 1 to 7) at Kitimat and Terrace A's
  points, ECCC climate-daily truth (Kitimat Forest Ave 1064324, Terrace A
  1068134). January and February 2026 warm up the windows; days scored from
  1 Mar 2026 to the last archived day, identical days for every method.
- Days 8 to 14: Open-Meteo Single Runs (00 UTC, archived from 2 Apr 2026),
  as backend/scripts/horizon.py, with the 1991 to 2020 normal joining as
  shipped (highs and lows from day 8, precipitation amount from day 10).
- Secondary: share of sky words right against GOES-18 at the four starting
  places, days 1 to 3, with the live sky rule (backend/wxc/sky_habit.py).
- Measures: mean absolute error, week-block bootstrap 95% intervals of the
  difference (1,000 draws, seed 0).

Run from the repo root:
    uv run python backend/scripts/pool_add.py --check   # archive start per model (2 cheap calls)
    uv run python backend/scripts/pool_add.py --fetch   # download the inputs (capped, see CAP_UNITS)
    uv run python backend/scripts/pool_add.py           # score; writes docs/research/pool_add/

Every Open-Meteo call goes through wxc.openmeteo (at most 2 in flight, 0.5 s
apart) and is logged with its X-RateLimit-Cost in data/cache/pool_add/usage.jsonl.
A call that would take the job past CAP_UNITS weighted calls is not made.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from wxc import consensus as cs  # noqa: E402
from wxc import horizon as hz  # noqa: E402
from wxc.daily import previous_runs_daily  # noqa: E402
from wxc.eccc import parse_daily  # noqa: E402

CFG = json.loads((ROOT / "config" / "sources.json").read_text())
POOL = CFG["deterministic_pool"]
DOCS_IDS = {k: v for k, v in CFG.get("docs_ids", {}).items() if not k.startswith("_")}
A = "ncep_aigfs025"
H = "ncep_hgefs025_ensemble_mean"
NEW = {A: "NOAA AI-GFS", H: "NOAA HGEFS"}
METHODS = {"P": [], "P+A": [A], "P+H": [H]}

CACHE = ROOT / "data" / "cache"
WORK = CACHE / "pool_add"
LEDGER = WORK / "usage.jsonl"
OUT = ROOT / "docs" / "research" / "pool_add"
CAP_UNITS = 800.0  # this job's hard cap of weighted Open-Meteo calls (lead's brief, 12 Dec 2026)

WARM_FROM = dt.date(2026, 1, 1)
SCORE_FROM = dt.date(2026, 3, 1)
LEADS = range(1, 8)
LONG_LEADS = range(8, 15)
LONG_FROM = dt.date(2026, 7, 1)     # backend/scripts/horizon.py EVAL_FROM (3 months of warm-up from 2 Apr)
VARS = ("tmax", "tmin", "pcp")
VAR_NAMES = {"tmax": "high (deg C)", "tmin": "low (deg C)", "pcp": "precipitation (mm)"}
VAR_WORD = {"tmax": "high", "tmin": "low", "pcp": "precipitation"}

PLACES = {
    # Kitimat: the point data/cache/prev was downloaded at (config/places.json).
    "kitimat": {"point": (54.0536, -128.6336, 98), "station": "1064324", "name": "Kitimat Forest Ave"},
    # Terrace A: backend/scripts/backtest.py PLACES["terrace"]["point"].
    "terrace": {"point": (54.4686, -128.5783, 217), "station": "1068134", "name": "Terrace A (airport)"},
}

# Pass rule thresholds (docs/ALGORITHM.md, pre-registered 12 Dec 2026).
WORSE_PCT_1_7 = 1.0
WORSE_PCT_8_14 = 2.0
SKY_POINTS = 1.0


# --- Open-Meteo budget -------------------------------------------------------

class BudgetExceeded(RuntimeError):
    pass


def est_units(n_vars: int, start: dt.date, end: dt.date) -> float:
    """Open-Meteo's weighting: variables / 10 x days / 14, at least 1 (CLAUDE.md;
    matches the cost header, e.g. 3 variables over 1,073 days = 22.99)."""
    days = (end - start).days + 1
    return max(1.0, n_vars / 10 * days / 14)


def spent(ledger: Path = LEDGER) -> float:
    if not ledger.exists():
        return 0.0
    return sum(float(json.loads(x).get("cost") or 0) for x in ledger.read_text().splitlines() if x.strip())


def capped_get(url: str, estimate: float, ledger: Path = LEDGER, cap: float = CAP_UNITS, get=None):
    """One counted call, only if the estimate fits under the cap; logs the cost header."""
    from wxc import openmeteo as om
    used = spent(ledger)
    if used + estimate > cap + 1e-9:
        raise BudgetExceeded(f"call needs about {estimate:.1f} units; {used:.1f} of {cap:.0f} used")
    n0 = len(om.usage)
    data = (get or om.get_json)(url, log=lambda k, d: print("   ", k, d))
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger, "a") as f:
        for u in om.usage[n0:]:
            f.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **u}) + "\n")
    return data


def api_id(m: str) -> str:
    return DOCS_IDS.get(m, m)


# --- archive check -----------------------------------------------------------

CHECK_WINDOWS = {A: (dt.date(2026, 1, 15), dt.date(2026, 1, 28)),
                 H: (dt.date(2025, 12, 25), dt.date(2026, 1, 7))}


def first_last(payload: dict, key: str) -> tuple[str | None, str | None]:
    h = payload.get("hourly", {})
    vals = h.get(key) or []
    idx = [i for i, v in enumerate(vals) if v is not None]
    if not idx:
        return None, None
    return h["time"][idx[0]], h["time"][idx[-1]]


def cmd_check() -> None:
    """One 14-day call per model (1 unit each): is there lead-1 data, and from when."""
    from wxc import openmeteo as om
    lat, lon, elev = PLACES["kitimat"]["point"]
    for m, (a, b) in CHECK_WINDOWS.items():
        path = WORK / "check" / f"{m}_{a}_{b}.json"
        if not path.exists():
            url = om.previous_runs_url(lat, lon, elev, m, a.isoformat(), b.isoformat(), leads=[1],
                                       variables=("temperature_2m",))
            data = capped_get(url, est_units(1, a, b))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
        f, last = first_last(json.loads(path.read_text()), "temperature_2m_previous_day1")
        print(f"{m}: window {a} to {b}, first lead-1 value {f}, last {last}")
    print(f"units used by this job: {spent():.1f} of {CAP_UNITS:.0f}")



# --- inputs -------------------------------------------------------------------

END = dt.date(2026, 12, 10)          # last day of the Previous Runs archive (check above: lead 1 to 10 Dec)
SKY_END = dt.date(2026, 12, 8)       # thin_history.TEST_END: the GOES-18 truth and pool cloud cache end here
KITIMAT_EXT_FROM = dt.date(2026, 11, 1)  # data/cache/prev ends 31 Oct 2026
SINGLE_FROM, SINGLE_TO = hz.SINGLE_RUNS_FROM, dt.date(2026, 11, 23)  # the pool's saved 00 UTC runs at Kitimat
SKY_CACHE = CACHE / "sky" / "om"
STORE = ROOT / "data" / "store"
WORK_STORE = WORK / "store"
ECCC_GAP_S = 2.0


def prev_files(place: str, m: str) -> list[Path]:
    """Previous Runs files for one model at one place, oldest first (later files win)."""
    if place == "kitimat":
        files = [CACHE / "prev" / f"{m}.json"] if m != H else []
        return files + [WORK / "kitimat" / ("prev_ext" if m != H else "prev") / f"{m}.json"]
    return [WORK / place / "prev" / f"{m}.json"]


def prev_jobs() -> list[tuple[Path, str, float]]:
    """(path, url, estimated units) for every Previous Runs file this test needs."""
    from wxc import openmeteo as om
    jobs = []
    for place, p in PLACES.items():
        lat, lon, elev = p["point"]
        for m in POOL + [A, H]:
            for path in prev_files(place, m):
                if not str(path).startswith(str(WORK)):
                    continue  # the existing backtest cache
                a = KITIMAT_EXT_FROM if path.parent.name == "prev_ext" else WARM_FROM
                url = om.previous_runs_url(lat, lon, elev, api_id(m), a.isoformat(), END.isoformat(),
                                           leads=LEADS)
                jobs.append((path, url, est_units(2 * len(LEADS), a, END)))
    return jobs


def four_places() -> dict[str, dict]:
    from wxc import sky_habit as sh
    cfg = {p["id"]: p for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]}
    return {pid: cfg[pid] for pid in sh.FOUR}


def sky_jobs() -> list[tuple[Path, str, float]]:
    """Cloud cover, leads 1 to 3, for the new models at the four starting places
    (the pool's are in data/cache/sky/om, fetched by sky_backtest.py at the same points)."""
    from wxc import openmeteo as om
    from wxc import sky_habit as sh
    jobs = []
    for pid, p in four_places().items():
        for m in (A, H):
            url = om.previous_runs_url(p["lat"], p["lon"], p["elevation_m"], m, WARM_FROM.isoformat(),
                                       SKY_END.isoformat(), leads=sh.LEADS, variables=("cloud_cover",))
            jobs.append((WORK / "sky" / f"{pid}__{m}.json", url, est_units(len(sh.LEADS), WARM_FROM, SKY_END)))
    return jobs


def single_jobs(models=(A,)) -> list[tuple[Path, str, float]]:
    """Kitimat 00 UTC Single Runs for the new model(s), the days the pool has (days 8 to 14)."""
    from wxc import openmeteo as om
    lat, lon, elev = PLACES["kitimat"]["point"]
    jobs = []
    d = SINGLE_FROM
    while d <= SINGLE_TO:
        for m in models:
            path = hz.single_run_path(WORK_STORE, "kitimat", m, d)
            url = om.single_run_url(lat, lon, elev, m, d.isoformat() + hz.RUN_HOUR, forecast_days=16)
            jobs.append((path, url, est_units(2, d, d + dt.timedelta(days=15))))
        d += dt.timedelta(days=1)
    return jobs


def truth_path(place: str) -> Path:
    return WORK / place / f"daily_{PLACES[place]['station']}.json"


def fetch_truth() -> None:
    from wxc import eccc
    for place, p in PLACES.items():
        path = truth_path(place)
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(eccc.fetch_daily(p["station"], "2025-12-01", END.isoformat())))
        print("saved", path.relative_to(ROOT))
        time.sleep(ECCC_GAP_S)


def run_jobs(jobs, label: str) -> bool:
    """Fetch the missing files in order; stop at the cap. True when all are there."""
    for path, url, est in jobs:
        if path.exists() or path.with_suffix(".missing").exists():
            continue
        try:
            data = capped_get(url, est)
        except BudgetExceeded as e:
            todo = sum(j[2] for j in jobs if not j[0].exists() and not j[0].with_suffix(".missing").exists())
            print(f"{label}: stopped at the cap ({e}); about {todo:.0f} more units needed")
            return False
        except Exception as e:
            from wxc import openmeteo as om
            if isinstance(e, om.LimitRefused) or not isinstance(e, RuntimeError):
                print(f"{label}: stopped, {type(e).__name__}: {e}")  # refused or network: ask again later
                return False
            # Open-Meteo answered with an error (e.g. no such run): do not ask again
            path.parent.mkdir(parents=True, exist_ok=True)
            path.with_suffix(".missing").write_text(str(e)[:300])
            print("   missing", path.name, str(e)[:120])
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    print(f"{label}: done; units used by this job {spent():.1f} of {CAP_UNITS:.0f}")
    return True


def cmd_fetch(what: str) -> None:
    if what in ("all", "prev"):
        fetch_truth()
        run_jobs(prev_jobs(), "previous runs")
    if what in ("all", "sky"):
        run_jobs(sky_jobs(), "sky cloud")
    if what == "single":
        run_jobs(single_jobs(), "single runs")



# --- loading (no network) ----------------------------------------------------

def merged_payload(files: list[Path]) -> dict | None:
    """One Previous Runs payload from several files of the same point and model;
    a later file wins where times overlap. None when no file exists."""
    rows: dict[str, dict] = {}
    keys: list[str] = []
    for f in files:
        if not f.exists():
            continue
        h = json.loads(f.read_text())["hourly"]
        for k in h:
            if k != "time" and k not in keys:
                keys.append(k)
        for i, t in enumerate(h["time"]):
            r = rows.setdefault(t, {})
            for k in h:
                if k != "time" and h[k][i] is not None:
                    r[k] = h[k][i]
    if not rows:
        return None
    times = sorted(rows)
    return {"hourly": {"time": times, **{k: [rows[t].get(k) for t in times] for k in keys}}}


def trim(daily: dict[int, pd.DataFrame], start: dt.date) -> dict[int, pd.DataFrame]:
    return {L: df[df.index >= start] for L, df in daily.items()}


def load_place(place: str) -> tuple[pd.DataFrame, dict[str, dict[int, pd.DataFrame]]]:
    """Station truth and each model's daily values per lead (from WARM_FROM on)."""
    obs = parse_daily(json.loads(truth_path(place).read_text()))
    models = {}
    for m in POOL + [A, H]:
        payload = merged_payload(prev_files(place, m))
        if payload is not None:
            models[m] = trim(previous_runs_daily(payload), WARM_FROM)
    return obs, models


def frame(models: dict, names: list[str], lead: int, var: str, dates) -> pd.DataFrame:
    return pd.DataFrame({m: models[m][lead][var] for m in names
                         if m in models and lead in models[m] and var in models[m][lead]}).reindex(dates)


def method_consensus(F: pd.DataFrame, o: pd.Series, lead: int, var: str) -> pd.DataFrame:
    """The shipped consensus for one variable: inverse-MSE weights with the habit fix
    and guardrails for highs and lows, inverse-MAE weights for precipitation."""
    if var == "pcp":
        return cs.precip_consensus(F, o, lead)
    return cs.temperature_consensus(F, o, lead, guardrails=True)


def score_frames(place: str, obs: pd.DataFrame, models: dict, leads, start: dt.date, end: dt.date,
                 methods: dict[str, list[str]], extra=None) -> pd.DataFrame:
    """One row per (variable, lead, day): absolute error of each method, on the days
    where the station has a value and every method has a consensus (identical days).
    extra(var, lead, dates) may return a column to add to every method (the normal)."""
    dates = pd.Index(pd.date_range(min(obs.index.min(), WARM_FROM), end, freq="D").date)
    out = []
    for var in VARS:
        o = obs[var].reindex(dates)
        for lead in leads:
            base = frame(models, POOL, lead, var, dates)
            add = extra(var, lead, dates) if extra else None
            cols, info = {}, {}
            for name, new in methods.items():
                F = base.join(frame(models, new, lead, var, dates)) if new else base.copy()
                if add is not None:
                    F = F.assign(normal=add)
                res = method_consensus(F, o, lead, var)
                cols[name] = res["consensus"]
                for m in new:
                    info[f"has_{m}"] = F[m].notna() if m in F else pd.Series(False, index=dates)
                    if f"w_{m}" in res:
                        info[f"w_{m}"] = res[f"w_{m}"]
            ev = pd.DataFrame({"o": o, **cols})
            keep = ev.notna().all(axis=1) & (ev.index >= start) & (ev.index <= end)
            ev = ev[keep]
            rows = pd.DataFrame({"place": place, "var": var, "lead": lead, "date": ev.index})
            for name in methods:
                rows[f"err_{name}"] = (ev[name] - ev.o).abs().to_numpy()
            for k, v in info.items():
                rows[k] = v[keep].to_numpy()
            out.append(rows)
    return pd.concat(out, ignore_index=True)


def score_short(places=tuple(PLACES)) -> pd.DataFrame:
    parts = []
    for place in places:
        obs, models = load_place(place)
        parts.append(score_frames(place, obs, models, LEADS, SCORE_FROM, END, METHODS))
    return pd.concat(parts, ignore_index=True)


def score_long(methods=None) -> pd.DataFrame | None:
    """Kitimat days 8 to 14 from 00 UTC Single Runs, the normal joining as shipped
    (highs and lows from day 8, precipitation amount from day 10; publish._with_normal)."""
    obs = parse_daily(json.loads(truth_path("kitimat").read_text()))
    models = {m: hz.single_runs_daily(STORE, "kitimat", m) for m in POOL}
    have = {}
    for m in (A, H):
        d = hz.single_runs_daily(WORK_STORE, "kitimat", m)
        if d:
            models[m] = d
            have[m] = True
    if methods is None:
        methods = {"P": [], **{f"P+{'A' if m == A else 'H'}": [m] for m in have}}
    if len(methods) < 2:
        return None
    normal = hz.daily_normal([json.loads((CACHE / f"clim_{y}.json").read_text()) for y in (1991, 2001, 2011)])

    def extra(var, lead, dates):
        first = hz.PCP_NORMAL_FROM_LEAD if var == "pcp" else hz.NORMAL_FROM_LEAD
        if lead < first:
            return None
        return hz.normal_for(normal, dates)[var]

    end = max(d.index.max() for m in models.values() for d in m.values())
    return score_frames("kitimat", obs, models, LONG_LEADS, LONG_FROM, min(end, END), methods, extra)


# --- measures ----------------------------------------------------------------

def week_ci(diff, dates) -> tuple[float, float]:
    from wxc import sky_habit as sh
    return sh.week_bootstrap(np.asarray(diff, float), list(dates))


def compare(rows: pd.DataFrame, new: str, base: str = "P") -> dict:
    """MAE of base and new, their difference, its 95% week-block interval, and percent."""
    b, n = rows[f"err_{base}"].to_numpy(), rows[f"err_{new}"].to_numpy()
    if len(rows) == 0:
        return {"n": 0}
    lo, hi = week_ci(n - b, rows["date"])
    mb, mn = b.mean(), n.mean()
    return {"n": len(rows), "mae_base": mb, "mae_new": mn, "diff": mn - mb, "lo": lo, "hi": hi,
            "pct": 100 * (mn - mb) / mb if mb else np.nan,
            "pct_lo": 100 * lo / mb if mb else np.nan, "pct_hi": 100 * hi / mb if mb else np.nan}


def summary_table(rows: pd.DataFrame, scope: str, new_methods=("P+A", "P+H")) -> pd.DataFrame:
    """Per place and pooled, per variable: each new method against P."""
    out = []
    groups = [(p, rows[rows.place == p]) for p in rows.place.unique()]
    if rows.place.nunique() > 1:
        groups.append(("pooled", rows))
    for where, g in groups:
        for var in VARS:
            gv = g[g["var"] == var]
            for m in new_methods:
                if f"err_{m}" not in gv:
                    continue
                out.append({"scope": scope, "place": where, "var": var, "method": m, **compare(gv, m)})
    return pd.DataFrame(out)


def by_lead_table(rows: pd.DataFrame) -> pd.DataFrame:
    errs = [c for c in rows if c.startswith("err_")]
    t = rows.groupby(["place", "var", "lead"])[errs].agg(["mean", "size"])
    out = pd.DataFrame({"n": t[(errs[0], "size")]})
    for c in errs:
        out[f"mae_{c[4:]}"] = t[(c, "mean")]
    return out.reset_index()


def coverage_table(rows: pd.DataFrame, scope: str) -> pd.DataFrame:
    """Share of scored days on which the new source had a value, and its mean weight then."""
    out = []
    for place, g in list(rows.groupby("place")) + ([("pooled", rows)] if rows.place.nunique() > 1 else []):
        for m in (A, H):
            if f"has_{m}" not in g:
                continue
            for var in VARS:
                gv = g[g["var"] == var]
                has = gv[f"has_{m}"].astype(bool)
                w = gv.loc[has, f"w_{m}"].mean() if f"w_{m}" in gv else np.nan
                out.append({"scope": scope, "place": place, "source": NEW[m], "var": var,
                            "days_with_source": float(has.mean()), "mean_weight_when_present": w})
    return pd.DataFrame(out)


# --- sky (secondary) ---------------------------------------------------------

def sky_model_file(pid: str, m: str) -> Path:
    return (WORK / "sky" if m in (A, H) else SKY_CACHE) / f"{pid}__{m}.json"


def method_word(C: dict, b: dict, models: list[str], k, shipped: str) -> tuple[str, bool]:
    """One method's sky word from the live rule over its own models only; the shipped
    word when the rule has under 5 of them (as live). Returns (word, fell back)."""
    from wxc import sky_habit as sh
    w = sh.day_word({j: c for j, c in C.items() if j in set(models)}, b, k)
    return (shipped, True) if w is None else (sh.word4(w["class"], w["sky_breaks"]), False)


def score_sky(methods: dict[str, list[str]] = METHODS) -> pd.DataFrame:
    """Live sky rule (wxc.sky_habit) per method, days 1 to 3, the four starting places,
    against the GOES-18 day word; the shipped word where the rule has under 5 models,
    as backend/scripts/sky_habit_history.py. Rows: place, lead, date, truth, word per method."""
    import sky_experiments as se
    import thin_history as th
    from wxc import sky_habit as sh
    from wxc import sky_truth as st

    acm, _ = se.goes_samples()
    days, data = th.sky_data(acm)
    allm = POOL + [m for new in methods.values() for m in new if m not in POOL]
    places = four_places()
    rows = {}
    for pid, cfgp in places.items():
        lat, lon = cfgp["lat"], cfgp["lon"]
        series = {m: se.load_series(sky_model_file(pid, m), ["cloud_cover"], list(sh.LEADS)) for m in allm}
        models, truth = [], []
        for day in days:
            g = st.goes_day(acm.get(pid, {}), lat, lon, day)
            if g is not None:
                truth.append({"date": day.isoformat(), "source": "goes", "cloud": round(g["cloud"], 1)})
            lead = {}
            for L in sh.LEADS:
                vals = {}
                for m in allm:
                    c = sh.daylit_cloud(series[m].get(("cloud_cover", L), {}), lat, lon, day)
                    if c is not None:
                        vals[m] = round(c, 1)
                if vals:
                    lead[str(L)] = vals
            if lead:
                models.append({"date": day.isoformat(), "lead": lead})
        rows[pid] = {"models": models, "truth": truth, "k": cfgp["sky_breaks_k"]}
    E = {(pid, L): sh.errors(rows[pid]["models"], rows[pid]["truth"], L) for pid in sh.FOUR for L in sh.LEADS}
    C = {(pid, int(L), r["date"]): vals for pid in sh.FOUR for r in rows[pid]["models"]
         for L, vals in r["lead"].items()}
    out = []
    for pid in sh.FOUR:
        v = data[pid]
        for L in sh.LEADS:
            lv = v["leads"][L]
            others = [E[(q, L)] for q in sh.FOUR if q != pid]
            for di, day in enumerate(days):
                if day < SCORE_FROM or day > SKY_END:
                    continue
                if v["truth_word"][di] is None or lv["S_word"][di] is None:
                    continue
                fix = sh.habit_fix(E[(pid, L)], others, day - dt.timedelta(days=L))
                b = {j: f["b"] for j, f in fix.items()}
                allc = C.get((pid, L, day.isoformat()), {})
                rec = {"place": pid, "lead": L, "date": day, "truth": v["truth_word"][di]}
                for name, new in methods.items():
                    rec[name], rec[f"fallback_{name}"] = method_word(allc, b, POOL + list(new),
                                                                     rows[pid]["k"][str(L)], lv["S_word"][di])
                    for m in new:
                        rec[f"has_{m}"] = allc.get(m) is not None and b.get(m) is not None
                out.append(rec)
    return pd.DataFrame(out)


def sky_table(S: pd.DataFrame, methods=METHODS) -> pd.DataFrame:
    out = []
    for where, g in list(S.groupby("place")) + [("pooled", S)]:
        r = {"place": where, "days": len(g)}
        right = {m: (g[m] == g.truth).astype(float).to_numpy() for m in methods}
        for m in methods:
            r[f"share_{m}"] = 100 * right[m].mean()
        for m in methods:
            if m == "P":
                continue
            lo, hi = week_ci(right[m] - right["P"], g["date"])
            r[f"diff_{m}"], r[f"lo_{m}"], r[f"hi_{m}"] = 100 * (right[m] - right["P"]).mean(), 100 * lo, 100 * hi
            src = methods[m][0]
            if f"has_{src}" in g:
                r[f"days_with_{m}"] = float(g[f"has_{src}"].mean())
        out.append(r)
    return pd.DataFrame(out)


# --- pass rule ---------------------------------------------------------------

def verdict(method: str, short: pd.DataFrame, long: pd.DataFrame | None, sky: pd.DataFrame | None,
            long_places: tuple[str, ...] = ("kitimat", "terrace")) -> dict:
    """The pre-registered rule, criterion by criterion. Each is True, False or None
    (not measured). Pass needs all four True; any False is a fail; otherwise not decided."""
    res, why = {}, []
    s = short[(short.method == method) & (short.place != "pooled")]
    bad = s[s.pct > WORSE_PCT_1_7]
    res["a"] = bool(len(s)) and bad.empty
    why.append("(a) " + ("no variable worse than P by more than 1% at either place, leads 1 to 7"
                         if res["a"] else "worse than P by more than 1%: " + ", ".join(
                             f"{VAR_WORD[r.var]} at {r.place} {r.pct:+.2f}%" for r in bad.itertuples())))
    pooled = short[(short.method == method) & (short.place == "pooled")]
    good = pooled[pooled.hi < 0]
    res["b"] = not good.empty
    why.append("(b) " + ("better pooled with the whole interval below 0: " + ", ".join(
                             f"{VAR_WORD[r.var]} {r.pct:+.2f}% ({r.pct_lo:+.2f}% to {r.pct_hi:+.2f}%)" for r in good.itertuples())
                         if res["b"] else "no variable better pooled with its whole interval below 0"))
    if long is None or long.empty or method not in set(long.method):
        res["c"] = None
        why.append("(c) days 8 to 14 not measured")
    else:
        lv = long[(long.method == method)]
        lv = lv[lv.place == ("pooled" if "pooled" in set(lv.place) else lv.place.iloc[0])]
        worse = lv[lv.pct > WORSE_PCT_8_14]
        measured = sorted(set(long.place) - {"pooled"})
        missing = [p for p in long_places if p not in measured]
        if not worse.empty:
            res["c"] = False
            why.append("(c) days 8 to 14 worse by more than 2%: " + ", ".join(
                f"{VAR_WORD[r.var]} {r.pct:+.2f}%" for r in worse.itertuples())
                + (f" (measured at {', '.join(measured)} only)" if missing else ""))
        elif missing:
            res["c"] = None
            why.append(f"(c) not worse by more than 2% at {', '.join(measured)}; not measured at "
                       f"{', '.join(missing)}")
        else:
            res["c"] = True
            why.append("(c) days 8 to 14 not worse by more than 2% on any variable")
    if sky is None or f"diff_{method}" not in sky:
        res["d"] = None
        why.append("(d) sky not measured")
    else:
        d = float(sky.loc[sky.place == "pooled", f"diff_{method}"].iloc[0])
        res["d"] = d >= -SKY_POINTS
        why.append(f"(d) sky share right {d:+.2f} points against P " + ("(within 1 point)" if res["d"]
                                                                          else "(lower by more than 1 point)"))
    vals = list(res.values())
    out = "fail" if False in vals else "pass" if all(v is True for v in vals) else "not decided"
    return {"method": method, "verdict": out, **res, "reasons": why}



# --- report ------------------------------------------------------------------

def _f(x, d=3) -> str:
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def _s(x, d=2) -> str:
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:+.{d}f}"


def mae_rows_md(T: pd.DataFrame) -> list[str]:
    L = ["| Place | Variable | Method | Rows (day x lead) | P | With the source | Difference | 95% interval | Percent | "
         "Percent interval |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in T.itertuples():
        L.append(f"| {r.place} | {VAR_NAMES[r.var]} | {r.method} | {r.n} | {_f(r.mae_base)} | {_f(r.mae_new)} | "
                 f"{_s(r.diff, 3)} | {_s(r.lo, 3)} to {_s(r.hi, 3)} | {_s(r.pct)}% | "
                 f"{_s(r.pct_lo)}% to {_s(r.pct_hi)}% |")
    return L


def lead_md(B: pd.DataFrame) -> list[str]:
    cols = [c for c in B if c.startswith("mae_")]
    L = ["| Place | Variable | Lead | Days | " + " | ".join(c[4:] for c in cols) + " |",
         "|---|---|---|---|" + "---|" * len(cols)]
    for _, d in B.iterrows():
        L.append(f"| {d['place']} | {d['var']} | {d['lead']} | {d['n']} | "
                 + " | ".join(_f(d[c]) for c in cols) + " |")
    return L


def usage_lines() -> tuple[int, float, dict]:
    rows = [json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()] if LEDGER.exists() else []
    by = {}
    for r in rows:
        k = r["call"].split(".")[0]
        n, c = by.get(k, (0, 0.0))
        by[k] = (n + 1, c + float(r.get("cost") or 0))
    return len(rows), sum(float(r.get("cost") or 0) for r in rows), by


def archive_starts() -> dict[str, str]:
    """First and last lead-1 hour in the Kitimat Previous Runs files this test downloaded."""
    out = {}
    for m, files in ((A, prev_files("kitimat", A)), (H, prev_files("kitimat", H))):
        pay = merged_payload(files)
        out[m] = first_last(pay, "temperature_2m_previous_day1") if pay else (None, None)
    return out


def monthly_hours(payload: dict, key: str = "temperature_2m_previous_day1") -> dict[str, float]:
    """Share of hours with a value, per month (archive gaps)."""
    h = payload["hourly"]
    tot, has = {}, {}
    for t, v in zip(h["time"], h.get(key) or []):
        m = t[:7]
        tot[m] = tot.get(m, 0) + 1
        has[m] = has.get(m, 0) + (v is not None)
    return {m: has[m] / tot[m] for m in sorted(tot)}


def cmd_score(out: Path = OUT) -> list[dict]:
    short_rows = score_short()
    long_rows = score_long()
    sky_rows = score_sky()
    S = summary_table(short_rows, "leads 1 to 7")
    Lt = summary_table(long_rows, "days 8 to 14", ("P+A", "P+H")) if long_rows is not None else pd.DataFrame()
    K = sky_table(sky_rows)
    cov = pd.concat([coverage_table(short_rows, "leads 1 to 7")]
                    + ([coverage_table(long_rows, "days 8 to 14")] if long_rows is not None else []))
    V = [verdict(m, S, Lt if len(Lt) else None, K) for m in ("P+A", "P+H")]
    out.mkdir(parents=True, exist_ok=True)
    pd.concat([S, Lt]).to_csv(out / "summary.csv", index=False, float_format="%.4f")
    pd.concat([by_lead_table(short_rows).assign(scope="leads 1 to 7")]
              + ([by_lead_table(long_rows).assign(scope="days 8 to 14")] if long_rows is not None else [])
              ).to_csv(out / "by_lead.csv", index=False, float_format="%.4f")
    K.to_csv(out / "sky.csv", index=False, float_format="%.4f")
    cov.to_csv(out / "coverage.csv", index=False, float_format="%.4f")
    pd.DataFrame([{k: (" ".join(v) if k == "reasons" else v) for k, v in x.items()} for x in V]).to_csv(
        out / "verdict.csv", index=False)
    (out / "results.md").write_text(render(S, Lt, K, cov, V, short_rows, long_rows, sky_rows))
    print((out / "results.md").read_text())
    return V


def render(S, Lt, K, cov, V, short_rows, long_rows, sky_rows) -> str:
    n_calls, units, by = usage_lines()
    starts = archive_starts()
    d0, d1 = short_rows.date.min(), short_rows.date.max()
    L = ["# Adding NOAA AI-GFS and NOAA HGEFS to the pool: results", "",
         "Pre-registered in `docs/ALGORITHM.md`, \"Adding NOAA AI-GFS and NOAA HGEFS (pre-registered 12 Dec 2026, "
         "before any result)\". Made by `backend/scripts/pool_add.py` (tests: `tests/test_pool_add.py`). "
         "Research only: nothing here changes the app.", "",
         "## Verdict", ""]
    for v in V:
        src = NEW[A] if v["method"] == "P+A" else NEW[H]
        L.append(f"- **{src} ({v['method']}): {v['verdict'].upper()}.** " + " ".join(r + "." for r in v["reasons"]))
    L += ["", "## Data and days", "",
          f"- Methods: P, the shipped pool of {len(POOL)} models (`config/sources.json`); P+A adds `{A}`; "
          f"P+H adds `{H}`. Shipped weights, guardrails, habit fix and climate day (`wxc.consensus`, `wxc.daily`).",
          f"- Archive (Open-Meteo Previous Runs, lead 1 at Kitimat): AI-GFS from {starts[A][0]} to {starts[A][1]}, "
          f"HGEFS from {starts[H][0]} to {starts[H][1]} UTC. Docs: https://open-meteo.com/en/docs/previous-runs-api "
          "(both models listed, no start date given; \"up to day 7\"), https://open-meteo.com/en/docs/gfs-api "
          "(AI-GFS 16 days, HGEFS 10 days, both 6-hourly).",
          f"- Leads 1 to 7: Previous Runs at Kitimat ({PLACES['kitimat']['point'][0]}, {PLACES['kitimat']['point'][1]}) "
          f"and Terrace A ({PLACES['terrace']['point'][0]}, {PLACES['terrace']['point'][1]}); truth ECCC climate-daily "
          f"{PLACES['kitimat']['station']} and {PLACES['terrace']['station']}. Every model's input starts "
          f"{WARM_FROM} (January and February warm up the windows). Days scored {d0} to {d1}, the same "
          "(place, variable, lead, day) rows for P, P+A and P+H: days with a station value and a consensus from "
          "all three. On days a new source has no value the method uses the other sources, as live.",
          "- Days 8 to 14: Previous Runs stops at day 7, so these come from 00 UTC Single Runs (archived from "
          f"2 Apr 2026), as `backend/scripts/horizon.py`, scored from {LONG_FROM} (its 3-month warm-up), "
          "with the 1991 to 2020 normal joining as shipped (highs and lows from day 8, precipitation amount "
          "from day 10). Kitimat only, P and P+A only: see Not done.",
          f"- Sky: the live sky rule (`backend/wxc/sky_habit.py`) with each method's models, days 1 to 3, the four "
          f"starting places, against the GOES-18 day word, {SCORE_FROM} to {SKY_END} (the GOES-18 cache's end). "
          "Where the rule has under 5 models it keeps the shipped word, as in `sky_habit_history.py`; "
          "the sunny-breaks count k stays as configured (`config/places.json` `sky_breaks_k`). "
          "With P alone and the 2026 test window this code gives the live rule's numbers in "
          "`docs/research/thin_history/live_rule_check.md` exactly (checked: 62.5% pooled).",
          "- Intervals: week-block bootstrap of the mean difference (new minus P), 1,000 draws, seed 0, ISO weeks; "
          "pooled rows from both places in a week move together. Negative is better.", "",
          "## Leads 1 to 7, mean absolute error", ""]
    L += mae_rows_md(S)
    L += ["", "## Days 8 to 14, mean absolute error (Kitimat)", ""]
    L += mae_rows_md(Lt) if len(Lt) else ["Not measured."]
    L += ["", "## Sky words right, days 1 to 3 (percent of days)", "",
          "| Place | Days | P | P+A | P+H | P+A minus P (points) | 95% interval | P+H minus P | 95% interval |",
          "|---|---|---|---|---|---|---|---|---|"]
    for _, d in K.iterrows():
        L.append(f"| {d['place']} | {d['days']} | {d['share_P']:.1f}% | {d['share_P+A']:.1f}% | {d['share_P+H']:.1f}% | "
                 f"{d['diff_P+A']:+.2f} | {d['lo_P+A']:+.2f} to {d['hi_P+A']:+.2f} | {d['diff_P+H']:+.2f} | "
                 f"{d['lo_P+H']:+.2f} to {d['hi_P+H']:+.2f} |")
    L += ["", "## How often the new source was there", "",
          "| Scope | Place | Source | Variable | Share of scored days with a value | Mean weight when there |",
          "|---|---|---|---|---|---|"]
    for r in cov.itertuples():
        L.append(f"| {r.scope} | {r.place} | {r.source} | {r.var} | {100 * r.days_with_source:.1f}% | "
                 f"{_f(r.mean_weight_when_present)} |")
    sky_cov = {m: 100 * K.loc[K.place == "pooled", f"days_with_{m}"].iloc[0] for m in ("P+A", "P+H")}
    gaps = {m: monthly_hours(merged_payload(prev_files("kitimat", m))) for m in (A, H)}
    L += ["", "Hours with a lead-1 value in the Kitimat Previous Runs files, by month: "
          + "; ".join(f"{NEW[m]} " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in g.items() if k >= "2026-01")
                      for m, g in gaps.items()) + "."]
    L += ["", f"Sky: the new model had a daylit cloud value and a habit fix on {sky_cov['P+A']:.1f}% (AI-GFS) and "
          f"{sky_cov['P+H']:.1f}% (HGEFS) of the scored sky rows.", "",
          "## By lead", ""]
    L += lead_md(by_lead_table(short_rows))
    if long_rows is not None:
        L += [""] + lead_md(by_lead_table(long_rows))
    L += ["", "## Not done", "",
          f"- Days 8 to 14 at Terrace A: no Single Runs at Terrace A's point are saved; the {len(POOL)} pool models "
          f"plus AI-GFS over the same {(SINGLE_TO - SINGLE_FROM).days + 1} run days would cost about "
          f"{(len(POOL) + 1) * ((SINGLE_TO - SINGLE_FROM).days + 1)} weighted calls, over this job's cap of "
          f"{CAP_UNITS:.0f}.",
          f"- Days 8 to 14 for HGEFS: Single Runs serves it (checked: the 2 Apr 2026 run has 10 days), but its "
          f"{(SINGLE_TO - SINGLE_FROM).days + 1} Kitimat runs would cost about {(SINGLE_TO - SINGLE_FROM).days + 1} "
          "more weighted calls, over the cap. Both sources already fail on leads 1 to 7, so neither gap can turn "
          "a fail into a pass.", "",
          "## Open-Meteo calls", "",
          f"- {n_calls} counted calls, {units:.1f} weighted (X-RateLimit-Cost headers, `data/cache/pool_add/usage.jsonl`): "
          + ", ".join(f"{k} {n} calls, {c:.1f}" for k, (n, c) in sorted(by.items()))
          + f". Cap {CAP_UNITS:.0f}. At most 2 in flight, 0.5 s apart (`wxc.openmeteo`). Single Runs answered "
          "\"model run is not available\" for 4 AI-GFS runs (2 and 5 May, 1 and 11 Jun 2026); those answers carried "
          "no cost header.",
          "- ECCC: 2 climate-daily requests (one per station), 2 s apart.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="archive start per model (2 cheap calls)")
    ap.add_argument("--fetch", choices=("all", "prev", "sky", "single"), help="download inputs (capped)")
    ap.add_argument("--estimate", action="store_true", help="units the missing downloads would cost")
    args = ap.parse_args()
    if args.check:
        cmd_check()
    elif args.fetch:
        cmd_fetch(args.fetch)
    elif args.estimate:
        for label, jobs in (("previous runs", prev_jobs()), ("sky cloud", sky_jobs()), ("single runs", single_jobs())):
            todo = [j for j in jobs if not j[0].exists() and not j[0].with_suffix(".missing").exists()]
            print(f"{label}: {len(todo)} calls, about {sum(j[2] for j in todo):.1f} units")
        print(f"used so far {spent():.1f} of {CAP_UNITS:.0f}")
    else:
        cmd_score()
