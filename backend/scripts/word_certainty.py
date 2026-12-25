"""Weather-word Certainty test, as pre-registered in docs/ALGORITHM.md
("Weather-word Certainty (pre-registered 11 Dec 2026)").

Research only; nothing here changes the app. Reads the git-ignored cache only
(no network): data/cache/sky (GOES-18 hours, Previous Runs cloud and fields,
Terrace A observer terms), data/cache/daily_<station>.json, and the Kitimat
pilot's Previous Runs temperature (data/cache/prev_old, data/cache/prev).

  uv run python backend/scripts/word_certainty.py

Writes docs/research/word_certainty/summary.csv, reliability.csv, words.csv
and results.md (scores only; no observation rows are written).
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from wxc.nowcast import hour_key, sky_class  # noqa: E402

OUT = ROOT / "docs" / "research" / "word_certainty"
LEADS = (1, 2, 3)
FIT_END = dt.date(2025, 12, 31)
TEST_START = dt.date(2026, 1, 1)
WET_MM = 1.0
TOL_C = 2.0
MIN_MODELS = 5
PRECIP_MIN_HOURS = 22
CLOUD_MIN_HOURS = 20
CLIMATE_START_UTC_H = 6           # climate day 06 to 06 UTC (daily.CLIMATE_DAY_OFFSET_H = -6)
SHRINK = 20.0                     # pseudo-days toward the parent cell (fixed in the pre-registration)
CLIP = (0.01, 0.99)
LEVELS = (("lead",), ("place", "lead"), ("place", "lead", "word"),
          ("place", "lead", "word", "agree"), ("place", "lead", "word", "agree", "season"))
CLIM_MIN_DAYS = 20
REL_MIN_DAYS = 100
REL_TOL = 0.05
THIN_DAYS = 60
JUDGE_MIN = 300
TIERS = ((0.75, "High"), (0.50, "Medium"), (0.0, "Low"))

# place, station climate id (None: no station), precipitation fields point
PLACES = (("terrace", "1068134", "terrace-airport"),
          ("kitimat", "1064324", "kitimat"),
          ("mk-bay-marina", None, "kitimat"),
          ("lakelse-lake", None, "terrace-airport"))
SKY_WORDS = ("sunny", "partly", "breaks", "cloudy")


# --- pure functions (tests/test_word_certainty.py) -------------------------------------

def word_came_true(word: str, truth_word: str | None, wet: bool | None) -> bool | None:
    """Did the shown word come true? None means not scored.

    word: sunny, partly, breaks, cloudy or wet (rain, snow and mixed).
    truth_word: the satellite's four-word sky truth (sky_truth.summarize_samples).
    wet: station 1.0 mm or more; None where there is no station.
    """
    if word == "wet":
        return None if wet is None else bool(wet)
    if truth_word is None:
        return None
    if word not in SKY_WORDS:
        raise ValueError(word)
    return word == truth_word and wet is not True


def season(day: dt.date) -> str:
    return {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM",
            6: "JJA", 7: "JJA", 8: "JJA"}.get(day.month, "SON")


def agree_bin(share: float) -> str:
    return "lt50" if share < 0.5 else "50to79" if share < 0.8 else "80plus"


def forecast_word(cloud_means: list[float], precip_totals: list[float], breaks: bool) -> str | None:
    """The app's day word from the models' climate-day values (hourly.day_condition).

    breaks: sky.sunny_breaks for this day (only used when the class is cloudy).
    """
    if len(precip_totals) < MIN_MODELS or len(cloud_means) < MIN_MODELS:
        return None
    chance = sum(1 for p in precip_totals if p >= WET_MM) / len(precip_totals)
    if chance >= 0.5:
        return "wet"
    cls = sky_class(statistics.median(cloud_means))
    return {"clear": "sunny", "partly": "partly"}.get(cls, "breaks" if breaks else "cloudy")


def word_class(word: str) -> str:
    return {"sunny": "clear", "partly": "partly", "breaks": "cloudy", "cloudy": "cloudy"}.get(word, "wet")


def agreement(word: str, own: list[tuple[float, float]]) -> float | None:
    """Share of models whose own call (cloud mean, precip total) has the word's class."""
    if not own:
        return None
    target = word_class(word)
    same = sum(1 for c, p in own if ("wet" if p >= WET_MM else sky_class(c)) == target)
    return same / len(own)


def fit_cells(train: pd.DataFrame, event: str) -> dict:
    """Hit rate per cell, each shrunk toward the cell above it (SHRINK pseudo-days)."""
    d = train.dropna(subset=[event])
    cells: dict = {"_all": float(d[event].mean())}
    for i, keys in enumerate(LEVELS):
        g = d.groupby(list(keys))[event].agg(["sum", "count"])
        for k, row in g.iterrows():
            k = k if isinstance(k, tuple) else (k,)
            if i == 0:
                cells[(keys, k)] = row["sum"] / row["count"]
            else:
                vals = dict(zip(keys, k))
                parent = cells[(LEVELS[i - 1], tuple(vals[c] for c in LEVELS[i - 1]))]
                cells[(keys, k)] = (row["sum"] + SHRINK * parent) / (row["count"] + SHRINK)
    return cells


def predict(cells: dict, row) -> float:
    p = cells["_all"]
    for keys in LEVELS:
        k = tuple(row[c] for c in keys)
        if (keys, k) not in cells:
            break
        p = cells[(keys, k)]
    return float(min(CLIP[1], max(CLIP[0], p)))


def climatology(train: pd.DataFrame, event: str) -> dict:
    d = train.dropna(subset=[event])
    out = {}
    for (pl, ld), g in d.groupby(["place", "lead"]):
        out[(pl, ld, None)] = float(g[event].mean())
        for m, gm in g.groupby("month"):
            if len(gm) >= CLIM_MIN_DAYS:
                out[(pl, ld, m)] = float(gm[event].mean())
    return out


def clim_predict(clim: dict, row) -> float | None:
    return clim.get((row["place"], row["lead"], row["month"]), clim.get((row["place"], row["lead"], None)))


def brier(p, y) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def reliability(p, y) -> pd.DataFrame:
    df = pd.DataFrame({"p": np.asarray(p, float), "y": np.asarray(y, float)})
    df["bin"] = np.minimum((df.p * 10).astype(int), 9)
    g = df.groupby("bin").agg(days=("y", "size"), said=("p", "mean"), came_true=("y", "mean")).reset_index()
    g["gap"] = g.came_true - g.said
    g["judged"] = g.days >= REL_MIN_DAYS
    g["ok"] = (~g.judged) | (g.gap.abs() <= REL_TOL)
    return g


def tier(p: float) -> str:
    for t, name in TIERS:
        if p >= t:
            return name
    return "Low"


# --- data -------------------------------------------------------------------------------

def climate_keys(day: dt.date) -> list[str]:
    start = dt.datetime.combine(day, dt.time(CLIMATE_START_UTC_H))
    return [hour_key(start + dt.timedelta(hours=k)) for k in range(24)]


def station_daily(cid: str) -> pd.DataFrame:
    from wxc.eccc import parse_daily
    return parse_daily(json.loads((ROOT / "data" / "cache" / f"daily_{cid}.json").read_text()))


def kitimat_high_hits() -> dict[tuple[int, dt.date], bool]:
    """(lead, day) -> consensus high within 2 deg C of Kitimat Forest Ave (backtest method)."""
    from wxc import consensus as cs
    from wxc.daily import previous_runs_daily
    pool = json.loads((ROOT / "config" / "sources.json").read_text())["deterministic_pool"]
    obs = station_daily("1064324")
    daily = {}
    for m in pool:
        parts = []
        for d in ("prev_old", "prev"):
            f = ROOT / "data" / "cache" / d / f"{m}.json"
            if f.exists():
                parts.append(previous_runs_daily(json.loads(f.read_text()), -6, leads=LEADS))
        daily[m] = parts
    out = {}
    dates = pd.Index(sorted(obs.index))
    for lead in LEADS:
        cols = {}
        for m, parts in daily.items():
            s = None
            for part in parts:  # the newer file wins where both have a day
                if lead in part:
                    t = part[lead]["tmax"].dropna()
                    s = t if s is None else t.combine_first(s)
            if s is not None:
                cols[m] = s
        F = pd.DataFrame(cols).reindex(dates)
        o = obs["tmax"].reindex(dates)
        tc = cs.temperature_consensus(F, o, lead, guardrails=True)
        ev = pd.DataFrame({"c": tc.consensus, "o": o}).dropna()
        for day, r in ev.iterrows():
            out[(lead, day)] = abs(r.c - r.o) < TOL_C
    return out


def build_rows() -> tuple[pd.DataFrame, pd.DataFrame]:
    import sky_backtest as sb
    import sky_experiments as se
    from wxc import sky
    from wxc import sky_truth as st

    pool = sb.sources_cfg()["deterministic_pool"]
    cfg = {p["id"]: p for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]}
    acm, _dsr = se.goes_samples()
    terms = sb.eccc_terms()
    highs = kitimat_high_hits()
    rows, obs_rows = [], []
    for pid, cid, fpoint in PLACES:
        lat, lon = cfg[pid]["lat"], cfg[pid]["lon"]
        kmap = cfg[pid].get("sky_breaks_k") or {}
        obs = station_daily(cid) if cid else None
        sky_truth = {}
        for day in se.days_range():
            r = st.goes_day(acm.get(pid, {}), lat, lon, day)
            if r is not None:
                sky_truth[day] = r["word"]
        observer = {}
        if pid == "terrace":
            for day in se.days_range():
                r = st.observer_day(terms, lat, lon, day)
                if r is not None:
                    observer[day] = r["word"]
        for lead in LEADS:
            k = kmap.get(str(lead))
            cloud = {m: se.load_series(sb.CACHE / "om" / f"{pid}__{m}.json", ["cloud_cover"], [lead])
                     .get(("cloud_cover", lead), {}) for m in pool}
            precip = {m: se.load_series(sb.CACHE / "fields" / f"{fpoint}__{m}.json", ["precipitation"], [lead])
                      .get(("precipitation", lead), {}) for m in pool}
            for day in se.days_range():
                keys = climate_keys(day)
                own, cms, pts = [], [], []
                for m in pool:
                    cv = [cloud[m].get(x) for x in keys]
                    cv = [v for v in cv if v is not None]
                    pv = [precip[m].get(x) for x in keys]
                    pv = [v for v in pv if v is not None]
                    c = sum(cv) / len(cv) if len(cv) >= CLOUD_MIN_HOURS else None
                    p = sum(pv) if len(pv) >= PRECIP_MIN_HOURS else None
                    if c is not None:
                        cms.append(c)
                    if p is not None:
                        pts.append(p)
                    if c is not None and p is not None:
                        own.append((c, p))
                sources = {m: {"cloud": {x: v for x, v in cloud[m].items() if v is not None}} for m in pool}
                cls = sky_class(statistics.median(cms)) if cms else None
                n, used = sky.breaks_count(sources, day, lat, lon, pool) if cls == "cloudy" else (0, 0)
                brk = sky.sunny_breaks(cls, n, used, k)
                word = forecast_word(cms, pts, brk)
                if word is None:
                    continue
                share = agreement(word, own)
                if share is None:
                    continue
                wet = None
                if obs is not None:
                    v = obs["pcp"].get(day)
                    wet = None if v is None or pd.isna(v) else bool(v >= WET_MM)
                    if wet is None:
                        continue  # station place without its precipitation that day
                hit = word_came_true(word, sky_truth.get(day), wet)
                if hit is None:
                    continue
                hh = highs.get((lead, day)) if pid == "kitimat" else None
                base = {"place": pid, "lead": lead, "date": day, "month": day.month, "season": season(day),
                        "word": word, "agree": agree_bin(share), "split": "fit" if day <= FIT_END else "test",
                        "sky": sky_truth.get(day), "wet": wet}  # the truths, for day_certainty.py
                # w1_sky: the sky-only check (no gauge), for pooling across places in
                # backend/scripts/thin_history.py; NaN for wet words
                sky_hit = None if word == "wet" else word_came_true(word, sky_truth.get(day), None)
                rows.append({**base, "w1": float(hit),
                             "w1_sky": float(sky_hit) if sky_hit is not None else np.nan,
                             "w2": float(hit and hh) if hh is not None else np.nan})
                if pid == "terrace":
                    oh = word_came_true(word, observer.get(day), wet)
                    if oh is not None:
                        obs_rows.append({**base, "place": "terrace (observer)", "w1": float(oh), "w2": np.nan})
    return pd.DataFrame(rows), pd.DataFrame(obs_rows)


# --- evaluation ---------------------------------------------------------------------------

def evaluate(df: pd.DataFrame, event: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    d = df.dropna(subset=[event])
    fit, test = d[d.split == "fit"].copy(), d[d.split == "test"].copy()
    cells, clim = fit_cells(fit, event), climatology(fit, event)
    test["p"] = [predict(cells, r) for _, r in test.iterrows()]
    test["c"] = [clim_predict(clim, r) for _, r in test.iterrows()]
    summ = []

    def add(scope, lead, g):
        n = len(g)
        f = fit if scope == "pooled" else fit[fit.place == scope]
        f = f if lead == "all" else f[f.lead == lead]
        summ.append({"scope": scope, "lead": lead, "test_days": n, "fit_days": len(f),
                     "fit_came_true": round(f[event].mean(), 4) if len(f) else None,
                     "said": round(g.p.mean(), 4) if n else None, "came_true": round(g[event].mean(), 4) if n else None,
                     "brier": round(brier(g.p, g[event]), 4) if n else None,
                     "brier_clim": round(brier(g.c, g[event]), 4) if n else None,
                     "thin": n < THIN_DAYS})
    places = list(dict.fromkeys(test.place))
    for pl in places + ["pooled"]:
        g0 = test if pl == "pooled" else test[test.place == pl]
        add(pl, "all", g0)
        for ld in LEADS:
            add(pl, ld, g0[g0.lead == ld])
    S = pd.DataFrame(summ)
    R = reliability(test.p, test[event])
    test["tier"] = test.p.map(tier)
    T = test.groupby(["tier"]).agg(days=(event, "size"), said=("p", "mean"), came_true=(event, "mean")).reset_index()
    W = test.groupby(["place", "word"]).agg(days=(event, "size"), said=("p", "mean"),
                                            came_true=(event, "mean")).reset_index()
    pooled = S[(S.scope == "pooled") & (S.lead == "all")].iloc[0]
    per_place = S[(S.scope != "pooled") & (S.lead == "all")]
    judged_places = per_place[per_place.test_days >= THIN_DAYS]
    enough = len(fit) >= JUDGE_MIN and len(test) >= JUDGE_MIN
    verdict = {
        "fit_days": int(len(fit)), "test_days": int(len(test)), "enough": enough,
        "reliability_ok": bool(R.ok.all()), "reliability_bins_judged": int(R.judged.sum()),
        "brier_ok": bool(pooled.brier < pooled.brier_clim),
        "places_ok": bool((judged_places.brier <= judged_places.brier_clim).all()),
        "places_worse": list(judged_places[judged_places.brier > judged_places.brier_clim].scope),
    }
    verdict["pass"] = enough and verdict["reliability_ok"] and verdict["brier_ok"] and verdict["places_ok"]
    return S, R, T, W, verdict


def _pct(x) -> str:
    return "" if x is None or pd.isna(x) else f"{100 * x:.1f}%"


def _md_table(head: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
        ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def write_md(S: pd.DataFrame, R: pd.DataFrame, verdicts: dict, dates: pd.DataFrame) -> None:
    L = ["# Weather-word Certainty: results (run by `backend/scripts/word_certainty.py`)", "",
         "Pre-registered in `docs/ALGORITHM.md`, \"Weather-word Certainty (pre-registered 11 Dec 2026)\". "
         "Fit on days up to 31 Dec 2025, tested once on 2026. Leads 1 to 3 together unless stated. "
         "Every number below is written by the script; files: `summary.csv` (also per lead), "
         "`reliability.csv`, `words.csv`, `verdicts.json`. \"thin\" = fewer than 60 test days.", "",
         "Test days per place: " + "; ".join(f"{pl} {r['min']} to {r['max']}" for pl, r in dates.iterrows())
         + ". W3 uses the same estimate as W1 (only what the ring shows differs), so its numbers are W1's.", "",
         "## Verdict", ""]
    rows = []
    for name, v in verdicts.items():
        rows.append([name, v["fit_days"], v["test_days"], "ok" if v["reliability_ok"] else "fail",
                     "ok" if v["brier_ok"] else "fail",
                     "ok" if v["places_ok"] else "fail: " + ", ".join(v["places_worse"]),
                     "PASS" if v["pass"] else "FAIL"])
    L += _md_table(["Rating", "Fit days", "Test days", "Reliability (5 points)", "Brier vs climatology",
                    "No place worse", "Result"], rows)
    L += ["", "## Per place and pooled (leads 1 to 3)", ""]
    rows = []
    for _, r in S[S.lead == "all"].iterrows():
        rows.append([r.rating, r.scope, r.test_days, _pct(r.said), _pct(r.came_true), f"{r.brier:.4f}",
                     f"{r.brier_clim:.4f}", "thin" if r.thin else ""])
    L += _md_table(["Rating", "Place", "Test days", "Said (mean)", "Came true", "Brier", "Brier climatology",
                    ""], rows)
    L += ["", "## Reliability, pooled (10-point bins; judged with 100+ test days)", ""]
    rows = []
    for _, r in R.iterrows():
        rows.append([r.rating, f"{10 * r.bin} to {10 * r.bin + 10}%", r.days, _pct(r.said), _pct(r.came_true),
                     f"{100 * r.gap:+.1f}", ("ok" if r.ok else "fail") if r.judged else "not judged",
                     "thin" if r.days < THIN_DAYS else ""])
    L += _md_table(["Rating", "Bin", "Test days", "Said", "Came true", "Gap (points)", "Judged", ""], rows)
    L += ["", "Truth: GOES-18 clear sky mask (NOAA open data); station precipitation and highs: Environment and "
          "Climate Change Canada. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). "
          "MK Bay Marina and Lakelse Lake: sky words only (no precipitation truth yet).", ""]
    (OUT / "results.md").write_text("\n".join(L))


def main() -> None:
    df, obs_df = build_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    summaries, rels, words, verdicts = [], [], [], {}
    runs = (("W1", df, "w1"), ("W2", df[df.place == "kitimat"], "w2"),
            ("W3", df, "w1"), ("W1 Terrace observer (check)", obs_df, "w1"))
    for name, data, ev in runs:
        S, R, T, W, v = evaluate(data, ev)
        verdicts[name] = v
        summaries.append(S.assign(rating=name))
        rels.append(R.assign(rating=name))
        words.append(pd.concat([W.assign(table="word"), T.assign(table="tier")]).assign(rating=name))
    S = pd.concat(summaries)
    R = pd.concat(rels)
    Wd = pd.concat(words)
    Wd["thin"] = Wd.days < THIN_DAYS
    R["thin"] = R.days < THIN_DAYS
    S[["rating"] + [c for c in S.columns if c != "rating"]].to_csv(OUT / "summary.csv", index=False)
    R[["rating"] + [c for c in R.columns if c != "rating"]].round(4).to_csv(OUT / "reliability.csv", index=False)
    Wd[["rating", "table", "place", "word", "tier", "days", "said", "came_true", "thin"]].round(4).to_csv(
        OUT / "words.csv", index=False)
    (OUT / "verdicts.json").write_text(json.dumps(verdicts, indent=2) + "\n")
    dates = df[df.split == "test"].groupby("place").date.agg(["min", "max"])
    write_md(S, R, verdicts, dates)
    print((OUT / "results.md").read_text())


if __name__ == "__main__":
    main()
