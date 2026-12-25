"""One percentage for tomorrow's temperatures and general weather, as pre-registered in
docs/ALGORITHM.md ("One percentage for tomorrow's weather (pre-registered 24 Dec 2026)").

Research only; nothing here changes the app. Reads the git-ignored cache and the history folder, no network:

  WXC_HISTORY=<history folder> uv run python backend/scripts/day_certainty.py

Writes docs/research/day_certainty/results.md, summary.csv and reliability.csv (scores only).
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import word_certainty as wc  # noqa: E402
from wxc import certainty as cert, consensus as cs  # noqa: E402
from wxc.daily import previous_runs_daily  # noqa: E402
from wxc.eccc import parse_daily  # noqa: E402

HISTORY = Path(os.environ.get("WXC_HISTORY", ROOT / "data" / "cache" / "history"))
OUT = ROOT / "docs" / "research" / "day_certainty"
STATIONS = {"kitimat": "1064324", "terrace": "1068134"}
RATINGS = {"T1": ("H", "L", "G"), "T2": ("H", "G"), "T3": ("H", "L", "S"), "T4": ("H", "S")}
WINDOW_DAYS, MIN_FIT = 365, 100
BIN_MIN, BIN_TOL, MEAN_TOL = 50, 0.07, 0.03


def general_right(word: str, sky: str | None, wet: bool | None) -> bool | None:
    """The general weather: wet or dry right, and a dry day's sky at most one step off. None: no truth."""
    if wet is None:
        return None
    if word == "wet":
        return bool(wet)
    if wet:
        return False
    if sky is None:
        return None
    return abs(wc.SKY_WORDS.index(word) - wc.SKY_WORDS.index(sky)) <= 1


def logit(p):
    p = np.clip(np.asarray(p, float), 0.001, 0.999)
    return np.log(p / (1 - p))


def shift(q, y) -> float:
    """The b that makes logit(p) = logit(q) + b match how often y came true (maximum likelihood)."""
    z, total, lo, hi = logit(q), float(np.sum(y)), -8.0, 8.0
    for _ in range(60):
        b = (lo + hi) / 2
        lo, hi = (b, hi) if np.sum(1 / (1 + np.exp(-(z + b)))) < total else (lo, b)
    return (lo + hi) / 2


def stretch(q, y) -> tuple[float, float]:
    """The a and b of logit(p) = a * logit(q) + b, by maximum likelihood (Newton steps)."""
    X, y, w = np.column_stack([logit(q), np.ones(len(q))]), np.asarray(y, float), np.array([1.0, 0.0])
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(2), X.T @ (y - p))
        w = w + step
        if np.abs(step).max() < 1e-9:
            break
    return float(w[0]), float(w[1])


def truth(cid: str) -> pd.DataFrame:
    old = parse_daily(json.loads((ROOT / "data" / "cache" / f"daily_{cid}.json").read_text()))
    new = parse_daily(json.loads(gzip.decompress((HISTORY / "eccc" / f"daily_{cid}.json.gz").read_bytes())))
    return new.combine_first(old)


def temperatures(cid: str) -> pd.DataFrame:
    """Per lead and day: chance and outcome of the high and of the low within 2 deg C."""
    pool = json.loads((ROOT / "config" / "sources.json").read_text())["deterministic_pool"]
    files = {m: sorted((HISTORY / "om" / cid).glob(f"water_{m}_*.json.gz")) for m in pool}
    obs, frames = truth(cid), {}
    for m, paths in files.items():
        parts = [json.loads(gzip.decompress(p.read_bytes())) for p in paths]
        if cid == "1064324":
            parts += [json.loads(p.read_text()) for d in ("prev", "prev_old")
                      if (p := ROOT / "data" / "cache" / d / f"{m}.json").exists()]
        frames[m] = [previous_runs_daily(x, -6, leads=wc.LEADS) for x in parts]
    out = []
    for lead in wc.LEADS:
        row = {}
        for var, k in (("tmax", "H"), ("tmin", "L")):
            cols = {}
            for m, parts in frames.items():
                s = None
                for part in parts:
                    if lead in part:
                        t = part[lead][var].dropna()
                        s = t if s is None else s.combine_first(t)
                if s is not None:
                    cols[m] = s
            days = pd.date_range(min(obs.index), max(obs.index)).date
            F, o = pd.DataFrame(cols).reindex(days), obs[var].reindex(days)
            tc = cs.temperature_consensus(F, o, lead)
            miss = cs.consensus_trailing_mae(tc.consensus, o, lead)
            row["p" + k] = cert.certainty(miss, tc.spread, cs.spread_reference(tc.spread, lead))
            row[k] = ((tc.consensus - o).abs() < cert.TOLERANCE_C).astype(float).where(tc.consensus.notna() & o.notna())
        out.append(pd.DataFrame(row).assign(lead=lead).rename_axis("date").reset_index())
    return pd.concat(out)


def rows() -> pd.DataFrame:
    wc.station_daily = truth                       # the longer station record, for the word's rows too
    words, _ = wc.build_rows()
    words = words[words.place.isin(STATIONS)].copy()
    words["G"] = [general_right(w, s, r) for w, s, r in zip(words.word, words.sky, words.wet)]
    words["S"] = words.w1
    temps = pd.concat([temperatures(c).assign(place=p) for p, c in STATIONS.items()])
    d = words.merge(temps, on=["place", "lead", "date"]).dropna(subset=["H", "L", "G", "S", "pH", "pL"])
    d[["G", "S"]] = d[["G", "S"]].astype(float)
    for r, parts in RATINGS.items():
        d[r] = d[list(parts)].prod(axis=1)
    return d.sort_values(["date", "place", "lead"]).reset_index(drop=True)


def forecast(d: pd.DataFrame) -> pd.DataFrame:
    """Every estimate from days already over when that forecast was made; refitted monthly."""
    d["ym"] = [x.replace(day=1) for x in d.date]
    for c in ("pG", "pS", *("q" + r for r in RATINGS), *("p" + r for r in RATINGS), *("s" + r for r in RATINGS), *("c" + r for r in RATINGS)):
        d[c] = np.nan
    for (month, lead), g in d.groupby(["ym", "lead"]):
        past = d[d.date < month - dt.timedelta(days=int(lead) + 1)]
        own = past[past.lead == lead]
        if len(own) < MIN_FIT:
            continue
        for e in ("G", "S"):
            cells = wc.fit_cells(past, e)
            d.loc[g.index, "p" + e] = [wc.predict(cells, r) for _, r in g.iterrows()]
        for r, parts in RATINGS.items():
            q = d.loc[g.index, ["p" + x for x in parts]].prod(axis=1)
            d.loc[g.index, "q" + r] = q
            fit = own[own.date >= month - dt.timedelta(days=WINDOW_DAYS)].dropna(subset=["pG"])
            fit = fit[d.loc[fit.index, "q" + r].notna()]
            if len(fit) >= MIN_FIT:
                b = shift(d.loc[fit.index, "q" + r], fit[r])
                d.loc[g.index, "p" + r] = np.clip(1 / (1 + np.exp(-(logit(q) + b))), 0.01, 0.99)
                a, b = stretch(d.loc[fit.index, "q" + r], fit[r])
                d.loc[g.index, "s" + r] = np.clip(1 / (1 + np.exp(-(a * logit(q) + b))), 0.01, 0.99)
            clim = wc.climatology(own, r)
            d.loc[g.index, "c" + r] = np.array([wc.clim_predict(clim, x) for _, x in g.iterrows()], dtype=float)
    return d


def judge(g: pd.DataFrame, r: str, col: str) -> tuple[dict, pd.DataFrame]:
    g = g.dropna(subset=[col + r, "c" + r])
    t = wc.reliability(g[col + r], g[r]).drop(columns=["judged", "ok"])
    said, true = g[col + r].mean(), g[r].mean()
    better = all(wc.brier(x[col + r], x[r]) < wc.brier(x["c" + r], x[r]) for x in (g, *(v for _, v in g.groupby("place"))))
    seen = t[t.days >= BIN_MIN]
    out = {"days": len(g), "first": g.date.min(), "last": g.date.max(), "said": said, "came_true": true,
           "brier": wc.brier(g[col + r], g[r]), "brier_reference": wc.brier(g["c" + r], g[r]),
           "lowest": g[col + r].min(), "highest": g[col + r].max(),
           "bins": bool((seen.gap.abs() <= BIN_TOL).all()), "mean": bool(abs(said - true) <= MEAN_TOL), "beats_reference": better}
    out["result"] = "PASS" if out["bins"] and out["mean"] and better else "FAIL"
    return out, t


def table(f: pd.DataFrame) -> list[str]:
    return ["| " + " | ".join(f.columns) + " |", "|" + "---|" * len(f.columns)] + \
        ["| " + " | ".join(str(v) for v in r) + " |" for r in f.itertuples(index=False)]


def main() -> None:
    keep = ROOT / "data" / "cache" / "day_certainty_rows.pkl"   # git-ignored; --cached skips the slow rebuild
    if "--cached" in sys.argv and keep.exists():
        d = pd.read_pickle(keep)
    else:
        d = rows()
        d.to_pickle(keep)
    d = forecast(d)
    y26 = d.date >= wc.TEST_START
    sets = {"lead 1, 2026": d[y26 & (d.lead == 1)], "A: lead 1, 2025": d[~y26 & (d.lead == 1)],
            "B: lead 2, 2026": d[y26 & (d.lead == 2)], "C: lead 3, 2026": d[y26 & (d.lead == 3)]}
    summary, bins = [], []
    for rule, col in (("first", "p"), ("second", "s")):
        for r in RATINGS:
            for name, g in sets.items():
                if rule == "first" and name != "lead 1, 2026":
                    continue
                out, t = judge(g, r, col)
                summary.append({"rule": rule, "rating": r, "days_judged": name, **out})
                bins.append(t.assign(rule=rule, rating=r, days_judged=name))
    S = pd.DataFrame(summary).round(4)
    B = pd.concat(bins).round(4)[["rule", "rating", "days_judged", "bin", "days", "said", "came_true", "gap"]]
    one = sets["lead 1, 2026"]
    parts = one.groupby("place")[["H", "L", "G", "S", *RATINGS]].mean()
    parts.loc["both"] = one[["H", "L", "G", "S", *RATINGS]].mean()
    OUT.mkdir(parents=True, exist_ok=True)
    S.to_csv(OUT / "summary.csv", index=False)
    B.to_csv(OUT / "reliability.csv", index=False)
    md = ["# One percentage for tomorrow's weather: results (run by `backend/scripts/day_certainty.py`)", "",
          "Pre-registered in `docs/ALGORITHM.md`, 24 Dec 2026. T1 high, low and general weather; T2 high and general "
          "weather; T3 high, low and exact word; T4 high and exact word. H high, L low, G general weather, S exact word.",
          "", "## Results", "", *table(S), "", "## How often each came true, lead 1, 2026", "",
          *table(parts.round(3).reset_index()), "", "## Reliability", "", *table(B), "",
          "Truth: GOES-18 clear sky mask (NOAA open data); station highs, lows and precipitation: Environment and "
          "Climate Change Canada. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).", ""]
    (OUT / "results.md").write_text("\n".join(md))
    print(S.drop(columns=["first", "last"]).to_string())
    print(B[(B.rule == "second") & B.rating.isin(["T1", "T2"])].to_string())


if __name__ == "__main__":
    main()
