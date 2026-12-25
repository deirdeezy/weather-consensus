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
    for c in ("pG", "pS", *("q" + r for r in RATINGS), *("p" + r for r in RATINGS), *("c" + r for r in RATINGS)):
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
            clim = wc.climatology(own, r)
            d.loc[g.index, "c" + r] = np.array([wc.clim_predict(clim, x) for _, x in g.iterrows()], dtype=float)
    return d


def main() -> None:
    d = forecast(rows())
    test = d[d.date >= wc.TEST_START]
    summary, bins, lines = [], [], []
    for r in RATINGS:
        for lead in wc.LEADS:
            for place in (*STATIONS, "both"):
                g = test[(test.lead == lead) & ((test.place == place) | (place == "both"))].dropna(subset=["p" + r, "c" + r])
                summary.append({"rating": r, "lead": lead, "place": place, "days": len(g), "said": g["p" + r].mean(),
                                "came_true": g[r].mean(), "brier": wc.brier(g["p" + r], g[r]),
                                "brier_reference": wc.brier(g["c" + r], g[r]), "lowest": g["p" + r].min(),
                                "highest": g["p" + r].max()})
                if place == "both":
                    t = wc.reliability(g["p" + r], g[r]).drop(columns=["judged", "ok"])
                    bins.append(t.assign(rating=r, lead=lead))
        s = pd.DataFrame(summary)
        s = s[(s.rating == r) & (s.lead == 1)].set_index("place")
        t = bins[-len(wc.LEADS)]
        judged = t[t.days >= BIN_MIN]
        checks = {"bins": bool((judged.gap.abs() <= BIN_TOL).all()),
                  "mean": bool(abs(s.said["both"] - s.came_true["both"]) <= MEAN_TOL),
                  "brier": bool((s.brier < s.brier_reference).all())}
        lines.append((r, "PASS" if all(checks.values()) else "FAIL", checks))
    S, B = pd.DataFrame(summary).round(4), pd.concat(bins).round(4)
    parts = test[test.lead == 1].groupby("place")[["H", "L", "G", "S"]].mean()
    parts.loc["both"] = test[test.lead == 1][["H", "L", "G", "S"]].mean()
    OUT.mkdir(parents=True, exist_ok=True)
    S.to_csv(OUT / "summary.csv", index=False)
    B[["rating", "lead", "bin", "days", "said", "came_true", "gap"]].to_csv(OUT / "reliability.csv", index=False)

    def table(f: pd.DataFrame) -> list[str]:
        return ["| " + " | ".join(f.columns) + " |", "|" + "---|" * len(f.columns)] + \
            ["| " + " | ".join(str(v) for v in r) + " |" for r in f.itertuples(index=False)]
    md = ["# One percentage for tomorrow's weather: results (run by `backend/scripts/day_certainty.py`)", "",
          "Pre-registered in `docs/ALGORITHM.md`, 24 Dec 2026. Test days "
          f"{test.date.min()} to {test.date.max()}. Judged on lead 1.", "", "## Verdict", "",
          *[f"- {r}: **{v}** ({', '.join(k + (' ok' if x else ' FAILED') for k, x in c.items())})" for r, v, c in lines],
          "", "## How often each part came true, lead 1", "", *table(parts.round(3).reset_index()),
          "", "## Lead 1", "", *table(S[S.lead == 1]), "", "## Reliability, lead 1, both stations", "",
          *table(B[B.lead == 1][["rating", "bin", "days", "said", "came_true", "gap"]]), "",
          "Truth: GOES-18 clear sky mask (NOAA open data); station highs, lows and precipitation: Environment and "
          "Climate Change Canada. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).", ""]
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
