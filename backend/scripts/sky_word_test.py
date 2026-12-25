"""Scores rule S1 (sky_word.py) against the shipped sky word on kept-back days, as written in
docs/ALGORITHM.md ("Sky word: rule S1"). Research only; reads the git-ignored cache and the history folder.

  WXC_HISTORY=<history folder> uv run python backend/scripts/sky_word_test.py
"""
from __future__ import annotations

import datetime as dt
import json
import statistics

import numpy as np
import pandas as pd

import day_certainty as dc
import sky_backtest as sb
import sky_experiments as se
import sky_word
import word_certainty as wc
from wxc import sky, sky_truth as st

START = dt.date(2026, 5, 1)
GAUGE = {"kitimat": "1064324", "mk-bay-marina": "1064324", "terrace": "1068134", "lakelse-lake": "1068134"}
OUT = dc.ROOT / "docs" / "research" / "sky_word"


def main() -> None:
    cfg = {p["id"]: p for p in json.loads((dc.ROOT / "config" / "places.json").read_text())["places"]}
    pool, (acm, _) = sb.sources_cfg()["deterministic_pool"], se.goes_samples()
    hourly, truth, old = [], [], []
    for pid in GAUGE:
        lat, lon = cfg[pid]["lat"], cfg[pid]["lon"]
        words = {day: r["word"] for day in se.days_range() if (r := st.goes_day(acm.get(pid, {}), lat, lon, day))}
        truth += [(pid, day, w) for day, w in words.items()]
        for lead in wc.LEADS:
            cloud = {m: {k: v for k, v in se.load_series(sb.CACHE / "om" / f"{pid}__{m}.json", ["cloud_cover"], [lead])
                         .get(("cloud_cover", lead), {}).items() if v is not None} for m in pool}
            hourly += [(pid, m, lead, k, v) for m, s in cloud.items() for k, v in s.items()]
            for day in (d for d in words if d >= START):
                keys = wc.climate_keys(day)
                means = [sum(v) / len(v) for s in cloud.values() if len(v := [s[k] for k in keys if k in s]) >= wc.CLOUD_MIN_HOURS]
                if len(means) < wc.MIN_MODELS:
                    continue
                cls = wc.sky_class(statistics.median(means))
                n, used = sky.breaks_count({m: {"cloud": s} for m, s in cloud.items()}, day, lat, lon, pool) if cls == "cloudy" else (0, 0)
                brk = sky.sunny_breaks(cls, n, used, (cfg[pid].get("sky_breaks_k") or {}).get(str(lead)))
                old.append((pid, day, lead, wc.forecast_word(means, [0.0] * wc.MIN_MODELS, brk)))
    T = pd.DataFrame(truth, columns=["place", "date", "truth"])
    H = pd.DataFrame(hourly, columns=["place", "model", "lead", "hour_utc", "cloud"])
    new = sky_word.predict(H, T.rename(columns={"truth": "word"}), {p: (cfg[p]["lat"], cfg[p]["lon"]) for p in GAUGE})
    new["date"] = new.date.dt.date
    d = pd.DataFrame(old, columns=["place", "date", "lead", "old"]).merge(new, on=["place", "date", "lead"]).merge(T, on=["place", "date"])
    rain = {p: dc.truth(c).pcp for p, c in GAUGE.items()}
    d = d[[rain[p].get(day, np.nan) < wc.WET_MM for p, day in zip(d.place, d.date)]].copy()
    order = {w: i for i, w in enumerate(wc.SKY_WORDS)}
    d["week"] = pd.to_datetime(d.date).dt.to_period("W").astype(str)
    for k, c in (("old", "old"), ("new", "word")):
        step = (d[c].map(order) - d.truth.map(order)).abs()
        d[k + "_ok"], d[k + "_far"] = (step == 0).astype(float), (step >= 2).astype(float)
    rng, rows, verdict = np.random.default_rng(42), [], []
    for lead, g in d.groupby("lead"):
        w = g.assign(gain=g.new_ok - g.old_ok).groupby("week").gain.agg(["sum", "size"]).to_numpy()
        pick = rng.integers(0, len(w), (10000, len(w)))
        lo, hi = np.percentile(w[pick, 0].sum(1) / w[pick, 1].sum(1), [2.5, 97.5]) * 100
        gains = {}
        for place, x in [*g.groupby("place"), ("all", g)]:
            b0, b1 = x[x.old == "breaks"], x[x.word == "breaks"]
            gains[place] = 100 * (x.new_ok.mean() - x.old_ok.mean())
            rows.append({"lead": lead, "place": place, "dry_days": len(x), "before": 100 * x.old_ok.mean(), "after": 100 * x.new_ok.mean(),
                         "change": gains[place], "far_before": 100 * x.old_far.mean(), "far_after": 100 * x.new_far.mean(),
                         "breaks_said_before": len(b0), "breaks_right_before": 100 * b0.old_ok.mean(),
                         "breaks_said_after": len(b1), "breaks_right_after": 100 * b1.new_ok.mean()})
        r = rows[-1]
        ok = lo > 0 and min(gains.values()) >= -2 and r["breaks_right_after"] >= r["breaks_right_before"]
        verdict.append(f"- Lead {lead}: **{'PASS' if ok else 'FAIL'}**, change {r['change']:+.1f} points ({lo:+.1f} to {hi:+.1f})")
    R = pd.DataFrame(rows).round(1)
    OUT.mkdir(parents=True, exist_ok=True)
    R.to_csv(OUT / "summary.csv", index=False)
    md = ["# Sky word rule S1 on kept-back days (run by `backend/scripts/sky_word_test.py`)", "",
          f"Dry days {d.date.min()} to {d.date.max()}. Percent of days unless marked.", "", *verdict, "", *dc.table(R), "",
          "Truth: GOES-18 clear sky mask (NOAA open data); dry days: Environment and Climate Change Canada gauges. "
          "Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).", ""]
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))
    d.to_pickle(dc.ROOT / "data" / "cache" / "sky_word_rows.pkl")


if __name__ == "__main__":
    main()
