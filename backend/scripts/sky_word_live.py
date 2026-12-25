"""Rule S1 (sky_word.py) against the sky word that is really live (wxc.sky_habit, equal weights after the
pooled habit fix, since 12 Dec 2026), on the same kept-back days as sky_word_test.py. That test used the
older shipped word as its baseline. Research only.

  WXC_HISTORY=<history folder> uv run python backend/scripts/sky_word_live.py
"""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pandas as pd

import day_certainty as dc
import sky_backtest as sb
import sky_experiments as se
import word_certainty as wc
from wxc import sky_habit as sh, sky_truth as st

GAUGE_PLACES = ("kitimat", "terrace", "lakelse-lake", "mk-bay-marina")
OUT = dc.ROOT / "docs" / "research" / "sky_word"


def live_words() -> pd.DataFrame:
    cfg = {p["id"]: p for p in json.loads((dc.ROOT / "config" / "places.json").read_text())["places"]}
    pool, (acm, _) = sb.sources_cfg()["deterministic_pool"], se.goes_samples()
    days = list(se.days_range())
    C, err = {}, {}
    for pid in GAUGE_PLACES:
        lat, lon = cfg[pid]["lat"], cfg[pid]["lon"]
        truth = {d: r["cloud"] for d in days if (r := st.goes_day(acm.get(pid, {}), lat, lon, d)) and r.get("cloud") is not None}
        for m in pool:
            s = se.load_series(sb.CACHE / "om" / f"{pid}__{m}.json", ["cloud_cover"], [1, 2, 3])
            for lead in (1, 2, 3):
                x = s.get(("cloud_cover", lead), {})
                for d in days:
                    c = sh.daylit_cloud(x, lat, lon, d)
                    if c is not None:
                        C.setdefault((pid, lead, d), {})[m] = c
                        if d in truth:
                            err.setdefault((pid, lead), {}).setdefault(m, {})[d] = c - truth[d]
    out = []
    for (pid, lead, d), c in C.items():
        others = [err.get((p, lead), {}) for p in GAUGE_PLACES if p != pid]
        fix = sh.habit_fix(err.get((pid, lead), {}), others, d - dt.timedelta(days=lead))
        w = sh.day_word(c, {m: f["b"] for m, f in fix.items()}, (cfg[pid].get("sky_breaks_k") or {}).get(str(lead)))
        if w:
            out.append((pid, d, lead, sh.word4(w["class"], w["sky_breaks"])))
    return pd.DataFrame(out, columns=["place", "date", "lead", "live"])


def main() -> None:
    d = pd.read_pickle(dc.ROOT / "data" / "cache" / "sky_word_rows.pkl").merge(live_words(), on=["place", "date", "lead"])
    order = {w: i for i, w in enumerate(wc.SKY_WORDS)}
    for c in ("old", "live", "word"):
        step = (d[c].map(order) - d.truth.map(order)).abs()
        d[c + "_ok"], d[c + "_far"] = (step == 0) * 100.0, (step >= 2) * 100.0
    rng, rows, verdict = np.random.default_rng(42), [], []
    for lead, g in d.groupby("lead"):
        w = g.assign(gain=g.word_ok - g.live_ok).groupby("week").gain.agg(["sum", "size"]).to_numpy()
        pick = rng.integers(0, len(w), (10000, len(w)))
        lo, hi = np.percentile(w[pick, 0].sum(1) / w[pick, 1].sum(1), [2.5, 97.5])
        worst = min(x.word_ok.mean() - x.live_ok.mean() for _, x in g.groupby("place"))
        b0, b1 = g[g.live == "breaks"].live_ok.mean(), g[g.word == "breaks"].word_ok.mean()
        ok = lo > 0 and worst >= -2 and b1 >= b0
        verdict.append(f"- Lead {lead}: **{'PASS' if ok else 'FAIL'}**, S1 minus live {g.word_ok.mean() - g.live_ok.mean():+.1f} points "
                       f"({lo:+.1f} to {hi:+.1f}); worst place {worst:+.1f}; sunny breaks right when said {b0:.1f}% live, {b1:.1f}% S1")
        for place, x in [*g.groupby("place"), ("all", g)]:
            rows.append({"lead": lead, "place": place, "dry_days": len(x), "older shipped": x.old_ok.mean(), "live now": x.live_ok.mean(),
                         "S1": x.word_ok.mean(), "far off, live": x.live_far.mean(), "far off, S1": x.word_far.mean()})
    md = ["# Rule S1 against the live sky word (run by `backend/scripts/sky_word_live.py`)", "",
          f"Dry days {d.date.min()} to {d.date.max()}, percent right. Same pass rule as the first test, with the live word as the baseline.", "",
          *verdict, "", *dc.table(pd.DataFrame(rows).round(1)), "",
          "Truth: GOES-18 clear sky mask (NOAA open data). Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).", ""]
    (OUT / "against_live.md").write_text("\n".join(md))
    print("\n".join(md))
    d.to_pickle(dc.ROOT / "data" / "cache" / "sky_live_rows.pkl")


if __name__ == "__main__":
    main()
