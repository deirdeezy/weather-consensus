"""Rule S2 (sky_word2.py) against the live sky word at the BC history stations no sky rule was built on, as written in
docs/ALGORITHM.md ("New places for rule S2"). Run once. Research only.

  WXC_HISTORY=<history folder> uv run python backend/scripts/sky_places_test.py <points.json> <goes.jsonl>
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import day_certainty as dc
import sky_places
import sky_word2
import word_certainty as wc
from wxc import sky_truth as st

START, END = dt.date(2025, 11, 1), dt.date(2026, 12, 20)
OUT = dc.ROOT / "docs" / "research" / "sky_word2"
MIN_PIXELS = 5  # as sky_backtest.py


def clouds(cid: str) -> pd.DataFrame:
    out = []
    for m in sky_word2.POOL:
        for f in sorted((dc.HISTORY / "om" / cid).glob(f"sky_{m}_*.json.gz")):
            h = json.loads(gzip.decompress(f.read_bytes()))["hourly"]
            for lead in (1, 2, 3):
                if v := h.get(f"cloud_cover_previous_day{lead}"):
                    out.append(pd.DataFrame({"place": cid, "model": m, "lead": lead, "hour_utc": h["time"], "cloud": pd.to_numeric(pd.Series(v), errors="coerce")}).dropna())
    return pd.concat(out).drop_duplicates(["model", "lead", "hour_utc"], keep="last")


def main() -> None:
    pts = {p["id"]: (p["lat"], p["lon"]) for p in json.loads(Path(sys.argv[1]).read_text()) if p["id"] not in sky_places.SKIP}
    seen: dict[str, dict] = {p: {} for p in pts}
    for line in Path(sys.argv[2]).read_text().splitlines():
        rec = json.loads(line)
        for p, v in rec.get("ACM", {}).items():
            if v["pct"] is not None and v["n"] >= max(MIN_PIXELS, v["of"] // 2):
                seen[p][rec["time"]] = v["pct"]
    days = [d.date() for d in pd.date_range("2024-11-01", END)]
    T = pd.DataFrame([(p, d, r["cloud"], r["word"]) for p, xy in pts.items() for d in days if (r := st.goes_day(seen[p], *xy, d))],
                     columns=["place", "date", "cloud", "word"])
    H = pd.concat([clouds(p) for p in pts], ignore_index=True)
    new, live = (f(H, T, None, pts) for f in (sky_word2.predict, sky_word2.predict_live))
    for x in (new, live):
        x["date"] = pd.to_datetime(x.date).dt.date
    d = new.merge(live.rename(columns={"word": "live"}), on=["place", "date", "lead"]).merge(T.rename(columns={"word": "truth"}), on=["place", "date"])
    rain = {p: dc.parse_daily(json.loads(gzip.decompress((dc.HISTORY / "eccc" / f"daily_{p}.json.gz").read_bytes()))).pcp for p in pts}
    d = d[(d.lead == 1) & (d.date >= START) & (d.date <= END) & np.array([rain[p].get(day, np.nan) < wc.WET_MM for p, day in zip(d.place, d.date)])].copy()
    order = {w: i for i, w in enumerate(wc.SKY_WORDS)}
    for c in ("live", "word"):
        step = (d[c].map(order) - d.truth.map(order)).abs()
        d[c + "_ok"], d[c + "_far"] = (step == 0) * 100.0, (step >= 2) * 100.0
    d["week"] = pd.to_datetime(d.date).dt.to_period("W").astype(str)
    w = d.assign(gain=d.word_ok - d.live_ok).groupby("week").gain.agg(["sum", "size"]).to_numpy()
    s = w[np.random.default_rng(42).integers(0, len(w), (10000, len(w)))].sum(1)
    lo, hi = np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])
    worst = min(x.word_ok.mean() - x.live_ok.mean() for _, x in d.groupby("place"))
    b0, b1 = d[d.live == "breaks"].live_ok.mean(), d[d.word == "breaks"].word_ok.mean()
    ok = lo > 0 and worst >= -2 and b1 >= b0 and d.word_far.mean() <= d.live_far.mean()
    rows = [{"station": p, "dry_days": len(x), "live": x.live_ok.mean(), "S2": x.word_ok.mean(), "far off, live": x.live_far.mean(),
             "far off, S2": x.word_far.mean(), "words changed": 100 * (x.live != x.word).mean()} for p, x in [*d.groupby("place"), ("all", d)]]
    md = ["# Rule S2 at ten new BC places, day 1 (run by `backend/scripts/sky_places_test.py`)", "",
          f"**{'PASS' if ok else 'FAIL'}**: {d.word_ok.mean() - d.live_ok.mean():+.1f} points ({lo:+.1f} to {hi:+.1f}); worst place {worst:+.1f}; "
          f"sunny breaks right when said {b0:.1f}% live, {b1:.1f}% S2; two or more steps wrong {(d.live_far > 0).sum()} days live, {(d.word_far > 0).sum()} S2.", "",
          f"Dry days {d.date.min()} to {d.date.max()}, percent right.", "", *dc.table(pd.DataFrame(rows).round(1)), "",
          "Truth: GOES-18 clear sky mask (NOAA open data); dry days: Environment and Climate Change Canada gauges. "
          "Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).", ""]
    (OUT / "new_places.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
