"""Scores rule S2 (sky_word2.py) once against the live sky word on kept-back dry days, as written in
docs/ALGORITHM.md. Research only. Needs data/cache/sky_live_rows.pkl (sky_word_live.py).

  WXC_HISTORY=<history folder> uv run python backend/scripts/sky_word2_test.py
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import day_certainty as dc
import sky_backtest as sb
import sky_experiments as se
import sky_word2
import word_certainty as wc
from wxc import sky_truth as st

PLACES = ("kitimat", "mk-bay-marina", "terrace", "lakelse-lake")
OUT = dc.ROOT / "docs" / "research" / "sky_word2"


def main() -> None:
    cfg = {p["id"]: p for p in json.loads((dc.ROOT / "config" / "places.json").read_text())["places"]}
    pool, (acm, _) = sb.sources_cfg()["deterministic_pool"], se.goes_samples()
    hourly, truth = [], []
    for pid in PLACES:
        lat, lon = cfg[pid]["lat"], cfg[pid]["lon"]
        truth += [(pid, d, r["cloud"], r["word"]) for d in se.days_range() if (r := st.goes_day(acm.get(pid, {}), lat, lon, d))]
        for m in pool:
            for (_, lead), x in se.load_series(sb.CACHE / "om" / f"{pid}__{m}.json", ["cloud_cover"], [1, 2, 3]).items():
                hourly += [(pid, m, lead, k, v) for k, v in x.items() if v is not None]
    H = pd.DataFrame(hourly, columns=["place", "model", "lead", "hour_utc", "cloud"])
    T = pd.DataFrame(truth, columns=["place", "date", "cloud", "word"])
    xy = {p: (cfg[p]["lat"], cfg[p]["lon"]) for p in PLACES}
    new, base = (f(H, T, None, xy) for f in (sky_word2.predict, sky_word2.predict_live))
    for x in (new, base):
        x["date"] = pd.to_datetime(x.date).dt.date
    d = pd.read_pickle(dc.ROOT / "data" / "cache" / "sky_live_rows.pkl")[["place", "date", "lead", "week", "truth", "live"]]
    d = d.merge(new, on=["place", "date", "lead"]).merge(base.rename(columns={"word": "rebuilt"}), on=["place", "date", "lead"])
    same = 100 * (d.live == d.rebuilt).mean()
    order = {w: i for i, w in enumerate(wc.SKY_WORDS)}
    for c in ("live", "word"):
        step = (d[c].map(order) - d.truth.map(order)).abs()
        d[c + "_ok"], d[c + "_far"] = (step == 0) * 100.0, (step >= 2) * 100.0
    g = d[d.lead == 1]
    w = g.assign(gain=g.word_ok - g.live_ok).groupby("week").gain.agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(42).integers(0, len(w), (10000, len(w)))
    lo, hi = np.percentile(w[pick, 0].sum(1) / w[pick, 1].sum(1), [2.5, 97.5])
    worst = min(x.word_ok.mean() - x.live_ok.mean() for _, x in g.groupby("place"))
    b0, b1 = g[g.live == "breaks"].live_ok.mean(), g[g.word == "breaks"].word_ok.mean()
    ok = lo > 0 and worst >= -2 and b1 >= b0 and g.word_far.mean() <= g.live_far.mean()
    rows = [{"place": p, "dry_days": len(x), "live": x.live_ok.mean(), "S2": x.word_ok.mean(), "far off, live": x.live_far.mean(),
             "far off, S2": x.word_far.mean(), "words changed": 100 * (x.live != x.word).mean()} for p, x in [*g.groupby("place"), ("all", g)]]
    md = ["# Rule S2 against the live sky word, day 1 (run by `backend/scripts/sky_word2_test.py`)", "",
          f"**{'PASS' if ok else 'FAIL'}**: {g.word_ok.mean() - g.live_ok.mean():+.1f} points ({lo:+.1f} to {hi:+.1f}); worst place {worst:+.1f}; "
          f"sunny breaks right when said {b0:.1f}% live, {b1:.1f}% S2; two or more steps wrong {g.live_far.mean():.1f}% live, {g.word_far.mean():.1f}% S2.", "",
          f"Dry days {g.date.min()} to {g.date.max()}, percent right. The script's own rebuilt live word equals the live word on {same:.1f}% of rows.", "",
          *dc.table(pd.DataFrame(rows).round(1)), "",
          "Truth: GOES-18 clear sky mask (NOAA open data). Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
