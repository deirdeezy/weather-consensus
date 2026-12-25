"""Backtest the consensus on cached history (Kitimat pilot data).

Run from the repo root:
    uv run python backend/scripts/backtest.py            # scores + Certainty check
    uv run python backend/scripts/backtest.py --align    # climate-day offset check
    uv run python backend/scripts/backtest.py --t1       # rule T1 before and after, days 1 to 5; prints only
    uv run python backend/scripts/backtest.py --place terrace --fetch   # download Terrace's inputs once
    uv run python backend/scripts/backtest.py --place terrace           # Terrace A (airport), to-do #71

Reads data/cache/prev/*.json (Open-Meteo Previous Runs) and
data/cache/daily_1064324.json (ECCC Kitimat Forest Ave). Scores 2026-01-01 on;
Nov and Dec 2025 warm up the rolling windows. Expected day 1 high: about 1.00.
Any change to the algorithm must be run through this script before shipping.

Also writes data/backtest/kitimat.json (committed): the numbers the app's
"Tested on real Kitimat weather" card shows, published as `backtest` in the
place file by publish.py. Only numbers this script computes go in it.

--place terrace reads data/cache/terrace/ (Previous Runs at Terrace A's point,
54.4686 N, 128.5783 W, 217 m, and ECCC climate-daily 1068134 from the climate
archive), writes data/backtest/terrace.json and checks the pass rule from
docs/research/terrace_station/REPORT.md (pass_rule()). Kitimat's defaults are
unchanged: the same files in, the same numbers out.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import certainty as cert  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc.daily import SKY, previous_runs_daily, previous_runs_means  # noqa: E402
from wxc.eccc import parse_daily  # noqa: E402

CACHE = ROOT / "data" / "cache"
POOL = json.loads((ROOT / "config" / "sources.json").read_text())["deterministic_pool"]
EVAL_FROM = pd.Timestamp("2026-01-01").date()
RESULTS = ROOT / "data" / "backtest" / "kitimat.json"
STATION = {"network": "ECCC", "id": "1064324", "name": "Kitimat Forest Ave"}
BASELINE = "ecmwf_ifs"
PLACE = "kitimat"
DAILY = CACHE / "daily_1064324.json"
PREV = CACHE / "prev"
SCORES_CSV = "backtest_scores.csv"  # under ROOT / "data", read at run time

# Every place this script can test. Kitimat is the pilot (the defaults above).
PLACES = {
    "kitimat": {"daily": DAILY, "prev": PREV, "results": RESULTS, "station": STATION,
                "scores_csv": SCORES_CSV},
    "terrace": {"daily": CACHE / "terrace" / "daily_1068134.json", "prev": CACHE / "terrace" / "prev",
                "results": ROOT / "data" / "backtest" / "terrace.json",
                "station": {"network": "ECCC", "id": "1068134", "name": "Terrace A (airport)"},
                "scores_csv": "backtest_scores_terrace.csv",
                # Download window for --fetch: Nov and Dec 2025 warm up, as for Kitimat.
                "point": (54.4686, -128.5783, 217), "fetch": ("2025-11-01", "2026-12-02")},
}


# Job 31 test places (owner, 12 Dec 2026): every scored catalogue place with a
# truth station gets a backtest over the whole Previous Runs period, 2024 on.
def _config_places() -> dict:
    out = {}
    for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]:
        t = p.get("truth") or {}
        if p["id"] in PLACES or p.get("status") != "catalogue" or not t:
            continue
        sid = t.get("station_id") or t.get("climate_id")
        out[p["id"]] = {"daily": CACHE / p["id"] / f"daily_{sid}.json", "prev": CACHE / p["id"] / "prev",
                        "results": ROOT / "data" / "backtest" / f"{p['id']}.json",
                        "station": {"network": t.get("network", "ECCC"), "id": sid, "name": t.get("station")},
                        "scores_csv": f"backtest_scores_{p['id']}.csv",
                        "point": (p["lat"], p["lon"], p["elevation_m"]),
                        "fetch": ("2024-01-01", (pd.Timestamp.now(tz="UTC").normalize()
                                                  - pd.Timedelta(days=2)).date().isoformat())}
    return out


PLACES.update(_config_places())
NETWORK = "ECCC"


def _parse_obs(payload):
    if NETWORK == "NOAA":
        from wxc import noaa
        return noaa.parse_daily(payload)
    return parse_daily(payload)


def use_place(place_id: str) -> dict:
    """Point the module's inputs and outputs at one place."""
    global PLACE, DAILY, PREV, RESULTS, STATION, SCORES_CSV, NETWORK
    p = PLACES[place_id]
    NETWORK = p["station"].get("network", "ECCC").upper()
    PLACE, DAILY, PREV, RESULTS, STATION, SCORES_CSV = (
        place_id, p["daily"], p["prev"], p["results"], p["station"], p["scores_csv"])
    return p


def fetch(place_id: str) -> None:
    """Download a place's backtest inputs into the git-ignored cache, once.
    Open-Meteo: one Previous Runs call a model (temperature and precipitation,
    leads 1 to 7), through the shared pacing in wxc.openmeteo. Files already
    there are not downloaded again."""
    from wxc import eccc
    from wxc import openmeteo as om
    p = PLACES[place_id]
    lat, lon, elev = p["point"]
    start, end = p["fetch"]
    ids = json.loads((ROOT / "config" / "sources.json").read_text()).get("docs_ids", {})
    p["prev"].mkdir(parents=True, exist_ok=True)
    for m in POOL:
        path = p["prev"] / f"{m}.json"
        if path.exists():
            continue
        url = om.previous_runs_url(lat, lon, elev, ids.get(m, m), start, end, leads=range(1, 8))
        path.write_text(json.dumps(om.get_json(url)))
        print("saved", path.relative_to(ROOT))
    if not p["daily"].exists():
        cid = p["station"]["id"]
        if p["station"].get("network", "ECCC").upper() == "NOAA":
            from wxc import noaa
            p["daily"].write_text(json.dumps(noaa.fetch_daily(cid, "2024-01-01", end)))
        else:
            p["daily"].write_text(json.dumps(eccc.fetch_daily(cid, "2024-01-01", end)))
        print("saved", p["daily"].relative_to(ROOT))
    print(om.usage_summary())


def fetch_sky(place_id: str) -> None:
    """Download what --t1 needs into the git-ignored cache, once: each source's cloud, wind and humidity,
    one Open-Meteo Previous Runs call a model (three variables, leads 1 to 5) at the place's backtest
    point, over the days its saved temperature history covers. Files already there are kept."""
    from wxc import openmeteo as om
    place = next(x for x in json.loads((ROOT / "config" / "places.json").read_text())["places"] if x["id"] == place_id)
    lat, lon, elev = PLACES[place_id].get("point") or (place["lat"], place["lon"], place["elevation_m"])
    times = json.loads((PREV / f"{POOL[0]}.json").read_text())["hourly"]["time"]
    ids = json.loads((ROOT / "config" / "sources.json").read_text()).get("docs_ids", {})
    PREV.with_name("prev_sky").mkdir(parents=True, exist_ok=True)
    for m in POOL:
        path = PREV.with_name("prev_sky") / f"{m}.json"
        if path.exists():
            continue
        url = om.previous_runs_url(lat, lon, elev, ids.get(m, m), times[0][:10], times[-1][:10],
                                   leads=cs.T1_LEADS, variables=tuple(SKY.values()))
        path.write_text(json.dumps(om.get_json(url)))
        print("saved", path.relative_to(ROOT))
    print(om.usage_summary())


def t1_scores(valley=False):
    """Rule T1 (wxc.consensus, as the live code) against the live method on the same days, leads 1 to 5.
    Prints only: no results file, no card. One place, so the slopes are pooled from its own days alone.
    Without the cloud, wind and humidity history (--fetch --t1) only the faded habit can show.
    valley: lows eased as publish does, on the habit fix, before the weather-day correction."""
    from wxc.score import sky_frame
    obs, models = load()
    sky = {m: previous_runs_means(json.loads(path.read_text()), cs.T1_LEADS)
           for m in POOL if (path := PREV.with_name("prev_sky") / f"{m}.json").exists()}
    dates = pd.Index(sorted(obs.index))
    rows = []
    for var in ("tmax", "tmin"):
        for lead in cs.T1_LEADS:
            F, o = frame(models, lead, var, dates), obs[var].reindex(dates)
            tc = cs.temperature_consensus(F, o, lead, joint=True)
            t = cs.weather_frame(F, o, lead, tc, sky_frame(sky, models, lead))
            said = cs.weather_walk((t["a"] - o.to_numpy(float))[:, None], t["X"][:, None, :], lead)[:, 0]
            off = np.clip(np.where(np.isfinite(said), said, 0.0), -cs.LARGEST, cs.LARGEST)
            ev = pd.DataFrame({"o": o, "before": tc.consensus, "faded": t["a"], "off": off, "said": np.isfinite(said)})
            if valley and var == "tmin":
                raw = (F * tc.filter(regex="^w_").rename(columns=lambda c: c[2:])).sum(axis=1, min_count=1)
                ev["before"], ev["faded"] = raw.combine(ev.before, cs.ease_low), raw.combine(ev.faded, cs.ease_low)
            ev = ev[ev.index >= EVAL_FROM].dropna()
            miss = {k: (x - ev.o).abs().mean() for k, x in (("before", ev.before), ("faded_habit", ev.faded),
                                                           ("after", ev.faded - ev.off))}
            rows.append({"var": var, "lead": lead, "n": len(ev), **miss, "change": miss["after"] - miss["before"],
                         "days_corrected": int(ev.said.sum()), "largest_correction": ev.off.abs().max()})
    R = pd.DataFrame(rows)
    pd.set_option("display.width", 220)
    print(f"{PLACE}: rule T1 against the live method, average miss (deg C), scored {EVAL_FROM} on"
          + (", lows eased" if valley else "") + f"; cloud, wind and humidity history for {len(sky)} of {len(POOL)} sources\n")
    for var in ("tmax", "tmin"):
        print("==", var)
        print(R[R["var"] == var].drop(columns="var").round(3).to_string(index=False), "\n")
    print("printed only, no results file written")
    return R


def load(offset_h: int = -6):
    obs = _parse_obs(json.loads(DAILY.read_text()))
    models = {m: previous_runs_daily(json.loads((PREV / f"{m}.json").read_text()), offset_h)
              for m in POOL}
    return obs, models


def frame(models, lead, var, dates):
    return pd.DataFrame({m: d[lead][var] for m, d in models.items() if lead in d}).reindex(dates)


def scores(half_cooling=False, valley=False):
    lows = []
    obs, models = load()
    dates = pd.Index(sorted(obs.index))
    rows, calib, scored, versus = [], [], [], []
    for var in ("tmax", "tmin", "pcp"):
        for lead in range(1, 8):
            F = frame(models, lead, var, dates)
            o = obs[var].reindex(dates)
            r = {"var": var, "lead": lead}
            if var == "pcp":
                pc = cs.precip_consensus(F, o, lead)
                ev = pd.DataFrame({"o": o, "c": pc.consensus, "e": F["ecmwf_ifs"], "pop": pc["pop"]})
                ev = ev[ev.index >= EVAL_FROM].dropna()
                wet = (ev.o >= cs.WET_MM).astype(float)
                r.update(n=len(ev), consensus=(ev.c - ev.o).abs().mean(), ecmwf=(ev.e - ev.o).abs().mean(),
                         brier_pop=((ev["pop"] - wet) ** 2).mean(),
                         brier_climatology=((wet.mean() - wet) ** 2).mean())
            else:
                tc = cs.temperature_consensus(F, o, lead, guardrails=True, joint=lead in cs.JOINT_LEADS)
                tn = cs.temperature_consensus(F, o, lead, guardrails=False, joint=lead in cs.JOINT_LEADS)
                mae = cs.consensus_trailing_mae(tc.consensus, o, lead)
                p = cert.certainty(mae, tc.spread, cs.spread_reference(tc.spread, lead))
                ev = pd.DataFrame({"o": o, "c": tc.consensus, "c_nog": tn.consensus, "e": F["ecmwf_ifs"],
                                   "eqw": F.mean(axis=1), "p": p})
                ev = ev[ev.index >= EVAL_FROM].dropna()
                if var == "tmin" and lead in cs.LOW_LEADS:
                    weights = tc.filter(regex="^w_").rename(columns=lambda c: c[2:])
                    raw = (F * weights).sum(axis=1, min_count=1).reindex(ev.index)
                    if half_cooling:
                        ev["c"] = raw.combine(ev.c, cs.half_cooling)
                    if valley:
                        ev["c"] = raw.combine(ev.c, cs.ease_low)
                    lows.append(ev.assign(raw=raw))
                r.update(n=len(ev), consensus=(ev.c - ev.o).abs().mean(),
                         no_guardrails=(ev.c_nog - ev.o).abs().mean(),
                         ecmwf=(ev.e - ev.o).abs().mean(), equal_weights=(ev.eqw - ev.o).abs().mean())
                hit = ((ev.c - ev.o).abs() < cert.TOLERANCE_C).astype(float)
                r.update(certainty_said=ev.p.mean(), came_true=hit.mean())
                calib.append(pd.DataFrame({"var": var, "p": ev.p, "hit": hit}))
            scored.extend(ev.index)
            versus.extend(per_source(F, o, ev, var, lead))
            rows.append(r)
    R = pd.DataFrame(rows)
    pd.set_option("display.width", 220)
    print("Average miss (deg C; precip mm), scored", EVAL_FROM, "on\n")
    for var in ("tmax", "tmin", "pcp"):
        print("==", var)
        print(R[R["var"] == var].drop(columns="var").dropna(axis=1, how="all").round(3).to_string(index=False), "\n")
    low = pd.concat(lows)
    miss = (low.c - low.o).abs()
    freezing = miss[low.raw < 0]
    print(f"{PLACE} lows 1 to 5 MAE (C) {miss.mean():.6f} n={len(miss)}, "
          f"raw below zero {freezing.mean():.6f} n={len(freezing)}")
    A = pd.concat(calib)
    for var in ("tmax", "tmin"):
        a = A[A["var"] == var]
        t = a.groupby(pd.cut(a.p, [0, .5, .6, .7, .8, .9, 1.0]), observed=True).agg(
            days=("hit", "size"), said=("p", "mean"), came_true=("hit", "mean"))
        print(f"Certainty reliability, {var}, leads 1 to 7\n", t.round(3).to_string(), "\n")
    V = pd.DataFrame(versus)
    print_versus(V)
    if half_cooling or valley:
        return  # Keep comparison runs out of the published backtest card.
    if EVAL_FROM != pd.Timestamp("2026-01-01").date():
        print("--from given: printed only, no results file written")
        return
    if PLACE != "kitimat":
        ok, lines = pass_rule(R, A)
        print("Pass rule (docs/research/terrace_station/REPORT.md):")
        print("\n".join("  " + x for x in lines))
        print("  PASS" if ok else "  FAIL: results file not written")
        if not ok:
            return
    out = ROOT / "data" / SCORES_CSV
    R.to_csv(out, index=False)
    print("saved", out.relative_to(ROOT))
    write_results(R, V, min(scored), max(scored), models[BASELINE][1].dropna(how="all").index.min())
    print("saved", RESULTS.relative_to(ROOT))


# Largest |came true - said| in any Certainty bin with 100+ days, highs and
# lows, leads 1 to 7, in Kitimat's own backtest (this script, 3 Dec 2026:
# tmin 0.7 to 0.8 bin, said 0.746, came true 0.802).
KITIMAT_RELIABILITY_GAP = 0.063
RELIABILITY_MIN_DAYS = 100


def pass_rule(R: pd.DataFrame, A: pd.DataFrame) -> tuple[bool, list[str]]:
    """Ship a new truth station only if (1) the Consensus misses no more than
    the plain average of the sources (equal weights) at every lead 1 to 7, for
    highs and for lows, and (2) every Certainty bin with RELIABILITY_MIN_DAYS
    or more days came true within KITIMAT_RELIABILITY_GAP of what it said."""
    ok, lines = True, []
    for r in R[R["var"].isin(["tmax", "tmin"])].itertuples():
        good = r.consensus <= r.equal_weights
        ok &= bool(good)
        lines.append(f"{r.var} day {r.lead}: consensus {r.consensus:.3f} vs plain average "
                     f"{r.equal_weights:.3f} {'ok' if good else 'WORSE'}")
    for var in ("tmax", "tmin"):
        a = A[A["var"] == var]
        t = a.groupby(pd.cut(a.p, [0, .5, .6, .7, .8, .9, 1.0]), observed=True).agg(
            days=("hit", "size"), said=("p", "mean"), came_true=("hit", "mean"))
        for b, x in t[t.days >= RELIABILITY_MIN_DAYS].iterrows():
            gap = x.came_true - x.said
            good = abs(gap) <= KITIMAT_RELIABILITY_GAP
            ok &= bool(good)
            lines.append(f"{var} Certainty {b}: {int(x.days)} days, said {x.said:.3f}, came true "
                         f"{x.came_true:.3f} ({gap:+.3f}) {'ok' if good else 'OUTSIDE'}")
    return ok, lines


def per_source(F: pd.DataFrame, o: pd.Series, ev: pd.DataFrame, var: str, lead: int) -> list[dict]:
    """Each single source alone (its raw forecast, like ECMWF above) against the
    Consensus, on the Consensus's own scored days where that source has a
    forecast. Past data only: the Consensus is the same rolling one as above.
    Adds rows to a separate table; the score table above is not touched."""
    out = []
    for m in F.columns:
        days = ev.index[F[m].reindex(ev.index).notna()]
        if not len(days):
            continue
        src = (F[m].reindex(days) - o.reindex(days)).abs().mean()
        cons = (ev.c.reindex(days) - ev.o.reindex(days)).abs().mean()
        out.append({"var": var, "lead": lead, "source": m, "days": len(days),
                    "source_miss": src, "consensus_miss": cons})
    return out


def print_versus(V: pd.DataFrame):
    """Every source against the Consensus on the same days: a lower miss wins.
    'closer' is True only when the Consensus's miss is strictly lower."""
    if V.empty:
        return
    V = V.assign(closer=V.consensus_miss < V.source_miss)
    print("Consensus vs each single source alone, same scored days (deg C; precip mm)\n")
    for var in ("tmax", "tmin", "pcp"):
        t = V[V["var"] == var].pivot(index="source", columns="lead", values="source_miss").round(3)
        c = V[V["var"] == var].groupby("lead").consensus_miss.agg(["min", "max"]).round(3).T
        print("==", var, "single source miss by lead")
        print(t.to_string())
        print("   Consensus miss on those days (range across sources):")
        print(c.to_string())
        lost = V[(V["var"] == var) & ~V.closer]
        print("   Consensus not closer:", "none" if lost.empty else
              ", ".join(f"{r.source} day {r.lead} ({r.consensus_miss:.3f} vs {r.source_miss:.3f})"
                        for r in lost.itertuples()), "\n")


def results(R: pd.DataFrame, V: pd.DataFrame, first, last, warmup_from) -> dict:
    """The card's numbers, straight from the score table (deg C and mm, 3 decimals)."""
    def num(x):
        return None if pd.isna(x) else round(float(x), 3)

    def row(var, lead):
        return R[(R["var"] == var) & (R["lead"] == lead)].iloc[0]

    leads = []
    for lead in sorted(R["lead"].unique()):
        e = {"lead": int(lead)}
        for name, var in (("high", "tmax"), ("low", "tmin")):
            r = row(var, lead)
            e[name] = {"consensus": num(r.consensus), "baseline": num(r.ecmwf),
                       "equal_weights": num(r.equal_weights), "days": int(r.n)}
        r = row("pcp", lead)
        e["rain"] = {"consensus": num(r.consensus), "baseline": num(r.ecmwf), "days": int(r.n),
                     "brier_chance": num(r.brier_pop), "brier_climatology": num(r.brier_climatology)}
        for name, var in (("high", "tmax"), ("low", "tmin"), ("rain", "pcp")):
            v = V[(V["var"] == var) & (V["lead"] == lead)]
            e[name]["sources"] = [{"id": x.source, "miss": num(x.source_miss),
                                   "consensus": num(x.consensus_miss), "days": int(x.days)}
                                  for x in v.itertuples()]
        leads.append(e)
    return {
        "basis": "backtest",
        "place": PLACE,
        "station": STATION,
        "scored_from": first.isoformat(),
        "scored_to": last.isoformat(),
        "warmup_from": warmup_from.isoformat(),
        "method": {"past_data_only": True, "history": "Open-Meteo Previous Runs (archived forecasts)",
                   "habit_days": cs.BIAS_DAYS, "weight_days": cs.WEIGHT_DAYS,
                   "script": "backend/scripts/backtest.py"},
        "baseline": BASELINE,
        "leads": leads,
    }


def write_results(R, V, first, last, warmup_from):
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(results(R, V, first, last, warmup_from), indent=1) + "\n")


def align():
    for off in (-5, -6, -7, -8):
        obs, models = load(off)
        d = models["ecmwf_ifs"][1].join(obs, rsuffix="_o", how="inner").dropna()
        print(f"offset {off:+d} h  days {len(d)}  ECMWF day-1 miss: high {(d.tmax - d.tmax_o).abs().mean():.3f}"
              f"  low {(d.tmin - d.tmin_o).abs().mean():.3f}  precip {(d.pcp - d.pcp_o).abs().mean():.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--half-cooling", action="store_true", help="halve cooling on lows 1 to 5, print only")
    ap.add_argument("--valley", action="store_true", help="ease freezing lows after any halving, print only")
    ap.add_argument("--align", action="store_true")
    ap.add_argument("--t1", action="store_true",
                    help="rule T1 against the live method, days 1 to 5, print only (with --valley: lows eased; "
                         "with --fetch: download its cloud, wind and humidity history)")
    ap.add_argument("--place", choices=sorted(PLACES), default="kitimat")
    ap.add_argument("--fetch", action="store_true", help="download the place's inputs into data/cache")
    ap.add_argument("--from", dest="eval_from", help="score from this date (default 2026-01-01); prints only")
    args = ap.parse_args()
    if args.eval_from:
        EVAL_FROM = pd.Timestamp(args.eval_from).date()
    use_place(args.place)
    if args.fetch:
        fetch_sky(args.place) if args.t1 else fetch(args.place)
    elif args.t1:
        t1_scores(args.valley)
    else:
        align() if args.align else scores(args.half_cooling, args.valley)
