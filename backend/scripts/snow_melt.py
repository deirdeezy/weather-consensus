"""Track-record weights for rain or snow, with melting: P3 against the shipped P1
(docs/ALGORITHM.md, 22 Dec 2026). --fetch downloads missing humidity only.
Run: uv run python backend/scripts/snow_melt.py
"""
from __future__ import annotations

import argparse
import datetime as dt

import numpy as np
import pandas as pd

import snow_depth as sd
import snow_phase as sp
from snow_phase_weighted import day_weights
from wxc import consensus as cs, daily, eccc, openmeteo as om
from wxc.phase import BOUNDS, MIN_MM, wet_bulb

OUT = sd.OUT.parent / "snow_melt"
LEADS = (1, 2, 3)
MELT_FROM, MELT_FULL, MELT_MM = -0.5, 1.0, 0.5


def stations():
    kept = pd.read_csv(sd.OUT / "stations.csv", dtype={"climate_id": str}).query("kept")
    return {c: n for c, n in zip(kept.climate_id, kept["name"]) if c != sd.TERRACE_A}


def requests(cid):
    for w, (a, b) in sd.WINTERS.items():
        for m in sd.POOL:
            if span := sd.model_span(m, (a, b + sp.DAY)):
                yield sp.Request(cid, w, m, *span, (sp.RH,))


def hour_shares(tw):
    share = np.where(tw <= BOUNDS[0], 1.0, np.where(tw >= BOUNDS[1], 0.0, 0.5))
    return pd.Series(share, tw.index).where(tw.notna())


def melt(tw):
    return MELT_MM * ((tw - MELT_FROM) / (MELT_FULL - MELT_FROM)).clip(0, 1)


def replay(cid, winter, obs, frames, models, lead):
    a, b = sd.WINTERS[winter]
    days = pd.Index(pd.date_range(a, b).date, name="date")
    hist = pd.Index(pd.date_range(sd.fetch_spans()[winter][0], b).date)
    o = obs.reindex(hist)
    hi, lo, water = (pd.DataFrame({m: ls[lead][f] for m, ls in models.items() if lead in ls}).reindex(hist)
                     for f in ("tmax", "tmin", "pcp"))

    def hours(variable):
        key = f"{variable}_previous_day{lead}"
        return pd.DataFrame({m: f[key] for m, f in frames.items() if key in f}, dtype=float)

    temp = hours("temperature_2m")
    dates = (temp.index + pd.Timedelta(hours=daily.CLIMATE_DAY_OFFSET_H)).date

    def hourly(frame):
        frame = frame.reindex(index=dates, columns=temp.columns)
        frame.index = temp.index
        return frame

    corrected = temp - hourly(sp.habit_fix(hi, lo, o, lead))
    raw = hourly(day_weights(hi, lo, o, lead)).where(corrected.notna())
    w = cs.apply_guardrails(raw.div(raw.sum(axis=1), axis=0))
    equal = corrected.mean(axis=1)
    weighted = ((corrected * w).sum(axis=1) / w.sum(axis=1)).where(w.notna().any(axis=1)).fillna(equal)
    rh, mm = hours(sp.RH).median(axis=1), hours("precipitation").median(axis=1)
    amount = sd.weighted(water, sd.precip_weights(water, o.pcp, lead)).reindex(days)
    chance = ((water >= cs.WET_MM).sum(axis=1) / water.notna().sum(axis=1)).reindex(days)
    wet = mm.where(mm >= MIN_MM, 0.0)
    total = wet.groupby(dates).sum()
    out = pd.DataFrame(index=days)
    out["station"], out["winter"], out["lead"] = cid, winter, lead
    out["snow"], out["pcp"], out["amount"] = obs.snow, obs.pcp, amount
    for name, tc in (("P1", equal), ("P3", weighted)):
        tw = wet_bulb(tc, rh)
        out[f"{name}_word"] = sp.p1(tw, mm, dates)
        share = hour_shares(tw)
        if name == "P1":
            day_share = (share * wet).groupby(dates).sum() / total.where(total > 0)
            depth = amount * day_share.where(day_share > 0.2, 0.0).where(day_share < 0.8, 1.0)
        else:
            scale = (amount.reindex(total.index) / total.where(total > 0)).reindex(dates).to_numpy()
            depth = (share * wet * scale - melt(tw)).clip(lower=0).groupby(dates).sum(min_count=20)
        out[f"{name}_cm"] = depth.reindex(days).fillna(0.0).where(chance >= 0.5, 0.0).where(amount.notna())
    return out.reset_index()


def trials(rows):
    rows = rows[(rows.lead <= max(LEADS)) & rows.snow.notna()].dropna(subset=["P1_cm", "P3_cm"]).copy()
    ratio = rows.snow / rows.pcp.where(rows.pcp > 0)
    rows["truth"] = np.where((rows.snow >= 1) & (ratio >= 0.8), "snow",
                             np.where((rows.pcp >= 2) & (rows.snow == 0), "rain", "other"))
    return rows


def miss(rows, p):
    return float((rows[f"{p}_cm"] - rows.snow).abs().mean())


def named(rows, p, truth):
    part = rows[rows.truth == truth]
    return float((part[f"{p}_word"] == "snow").mean())


def interval(rows, draws=1000):
    """95% week-block bootstrap of the all-day miss, P3 minus P1."""
    diff = (rows.P3_cm - rows.snow).abs() - (rows.P1_cm - rows.snow).abs()
    weeks = pd.to_datetime(rows.date).dt.to_period("W").astype(str)
    g = diff.groupby(weeks).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(0).integers(0, len(g), (draws, len(g)))
    return np.percentile(g[pick, 0].sum(axis=1) / g[pick, 1].sum(axis=1), [2.5, 97.5])


def report(rows, names):
    big = rows[rows.snow >= 10]
    by = {c: miss(g, "P3") - miss(g, "P1") for c, g in rows.groupby("station")}
    checks = {"a": ("All-day snow miss is not higher.", miss(rows, "P3") <= miss(rows, "P1")),
              "b": ("On days of 10 cm or more it is at most 0.3 cm higher.", miss(big, "P3") - miss(big, "P1") <= 0.3),
              "c": ("No station is more than 0.2 cm worse.", max(by.values()) <= 0.2),
              "d": ("Snow days shown as snow do not fall.", named(rows, "P3", "snow") >= named(rows, "P1", "snow")),
              "e": ("Rain days shown as snow rise by at most 2 points.",
                    named(rows, "P3", "rain") - named(rows, "P1", "rain") <= 0.02)}
    lo, hi = interval(rows)
    cm = lambda x: f"{x:.2f} cm ({x / 2.54:.2f} in)"
    lines = ["# Track-record weights for rain or snow, with melting", "",
             f"**{'PASS' if all(ok for _, ok in checks.values()) else 'FAIL'}** for P3. "
             "Pre-registered 22 Dec 2026 in `docs/ALGORITHM.md`. Leads 1 to 3, two winters, "
             f"{rows.station.nunique()} stations not used in development.", "",
             *[f"- ({k}) {'PASS' if ok else 'FAIL'}  {t}" for k, (t, ok) in checks.items()], "",
             "| Snow amount | Trials | P1 miss | P3 miss | P1 average minus truth | P3 average minus truth |",
             "|---|---:|---:|---:|---:|---:|"]
    for n, g in (("All days", rows), ("1 cm or more fell", rows[rows.snow >= 1]), ("10 cm or more fell", big)):
        lines.append(f"| {n} | {len(g)} | {cm(miss(g, 'P1'))} | {cm(miss(g, 'P3'))} | "
                     f"{cm((g.P1_cm - g.snow).mean())} | {cm((g.P3_cm - g.snow).mean())} |")
    lines += ["", f"All days, P3 minus P1: {miss(rows, 'P3') - miss(rows, 'P1'):+.3f} cm, 95% week-block interval "
              f"{lo:+.3f} to {hi:+.3f}.", "", "| Word | Trials | P1 | P3 |", "|---|---:|---:|---:|"]
    for t, n in (("snow", "Snow days shown as snow"), ("rain", "Rain days shown as snow")):
        lines.append(f"| {n} | {(rows.truth == t).sum()} | {named(rows, 'P1', t):.1%} | {named(rows, 'P3', t):.1%} |")
    lines += ["", "| Station | Trials | P1 miss, cm | P3 miss, cm | Change |", "|---|---:|---:|---:|---:|"]
    for c, g in rows.groupby("station"):
        lines.append(f"| {names[c].title()} | {len(g)} | {miss(g, 'P1'):.2f} | {miss(g, 'P3'):.2f} | {by[c]:+.2f} |")
    lines += ["", om.CREDIT + ". " + eccc.CREDIT]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args(argv)
    names = stations()
    todo = [r for c in names for r in requests(c) if not r.path.exists()]
    if args.fetch:
        sp.PLACES.update(names)
        sp.fetch(todo)
        return
    if todo:
        raise SystemExit(f"{len(todo)} humidity files missing: run with --fetch")
    results = []
    for cid in names:
        obs = sd.station_daily(cid)
        models = sd.load_models(cid)
        for w in sd.WINTERS:
            frames, by_model = sp.load_winter(cid, w, [r for r in requests(cid) if r.winter == w], models)
            results += [replay(cid, w, obs, frames, by_model, lead) for lead in LEADS]
    rows = trials(pd.concat(results, ignore_index=True))
    text = report(rows, names)
    OUT.mkdir(parents=True, exist_ok=True)
    rows.round(3).to_csv(OUT / "per_day.csv", index=False)
    (OUT / "results.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
