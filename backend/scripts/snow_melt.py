"""Track-record weights for rain or snow, with melting: P3 and P4 against the shipped P1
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
CUT = 2.0  # P4: leave out a source whose squared error is over this many times the median source's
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


def replay(cid, winter, obs, frames, models, lead, water_rule=None):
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
    equal = corrected.mean(axis=1)

    def mean_with(raw):
        w = cs.apply_guardrails(raw.div(raw.sum(axis=1), axis=0))
        return ((corrected * w).sum(axis=1) / w.sum(axis=1)).where(w.notna().any(axis=1)).fillna(equal)

    error = 1 / raw
    kept = raw.where(error.le(CUT * error.median(axis=1), axis=0))
    rh, mm = hours(sp.RH).median(axis=1), hours("precipitation").median(axis=1)
    amount = (water_rule(water, ((hi + lo) / 2).median(axis=1), o.pcp, lead) if water_rule
              else sd.weighted(water, sd.precip_weights(water, o.pcp, lead))).reindex(days)
    chance = ((water >= cs.WET_MM).sum(axis=1) / water.notna().sum(axis=1)).reindex(days)
    wet = mm.where(mm >= MIN_MM, 0.0)
    total = wet.groupby(dates).sum()
    out = pd.DataFrame(index=days)
    out["station"], out["winter"], out["lead"] = cid, winter, lead
    out["cut"] = [",".join(c for c in raw if bad[c]) for _, bad in
                  (raw.notna() & kept.isna()).groupby(dates).first().reindex(days).iterrows()]
    out["snow"], out["pcp"], out["amount"] = obs.snow, obs.pcp, amount
    for name, tc in (("P1", equal), ("P3", mean_with(raw)), ("P4", mean_with(kept))):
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
    rows = rows[(rows.lead <= max(LEADS)) & rows.snow.notna()].dropna(subset=["P1_cm", "P3_cm", "P4_cm"]).copy()
    ratio = rows.snow / rows.pcp.where(rows.pcp > 0)
    rows["truth"] = np.where((rows.snow >= 1) & (ratio >= 0.8), "snow",
                             np.where((rows.pcp >= 2) & (rows.snow == 0), "rain", "other"))
    return rows


def miss(rows, p):
    return float((rows[f"{p}_cm"] - rows.snow).abs().mean())


def named(rows, p, truth):
    part = rows[rows.truth == truth]
    return float((part[f"{p}_word"] == "snow").mean())


def interval(rows, p, draws=1000):
    """95% week-block bootstrap of the all-day miss, candidate minus P1."""
    diff = (rows[f"{p}_cm"] - rows.snow).abs() - (rows.P1_cm - rows.snow).abs()
    weeks = pd.to_datetime(rows.date).dt.to_period("W").astype(str)
    g = diff.groupby(weeks).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(0).integers(0, len(g), (draws, len(g)))
    return np.percentile(g[pick, 0].sum(axis=1) / g[pick, 1].sum(axis=1), [2.5, 97.5])


CHECKS = {"a": "All-day snow miss is not higher than P1's.",
          "b": "On days of 10 cm or more it is at most 0.3 cm higher.",
          "c": "No station is more than 0.2 cm worse.",
          "d": "Snow days shown as snow do not fall.",
          "e": "Rain days shown as snow rise by at most 2 points."}


def verdict(rows, p):
    big = rows[rows.snow >= 10]
    return {"a": miss(rows, p) <= miss(rows, "P1"),
            "b": miss(big, p) - miss(big, "P1") <= 0.3,
            "c": max(miss(g, p) - miss(g, "P1") for _, g in rows.groupby("station")) <= 0.2,
            "d": named(rows, p, "snow") >= named(rows, "P1", "snow"),
            "e": named(rows, p, "rain") - named(rows, "P1", "rain") <= 0.02}


def report(rows, names):
    ps = ("P1", "P3", "P4")
    marks = {p: verdict(rows, p) for p in ps[1:]}
    passed = [p for p in ps[1:] if all(marks[p].values())]
    winner = min(passed, key=lambda p: miss(rows, p)) if passed else None
    cm = lambda x: f"{x:.2f} cm ({x / 2.54:.2f} in)"
    lines = ["# Track-record weights for rain or snow, with melting", "",
             f"**Ships: {winner or 'nothing'}.** Pre-registered 22 Dec 2026 in `docs/ALGORITHM.md`. Leads 1 to 3, "
             f"two winters, {rows.station.nunique()} stations not used in development. P1 is the shipped rule, "
             "P3 uses track-record weights and melting, P4 also leaves out sources that miss far more than the rest.", "",
             "| Check | P3 | P4 |", "|---|---|---|",
             *[f"| ({k}) {t} | " + " | ".join("PASS" if marks[p][k] else "FAIL" for p in ps[1:]) + " |"
               for k, t in CHECKS.items()], "",
             "| Snow amount, average miss | Trials | P1 | P3 | P4 |", "|---|---:|---:|---:|---:|"]
    groups = (("All days", rows), ("1 cm or more fell", rows[rows.snow >= 1]), ("10 cm or more fell", rows[rows.snow >= 10]))
    for n, g in groups:
        lines.append(f"| {n} | {len(g)} | " + " | ".join(cm(miss(g, p)) for p in ps) + " |")
    lines += ["", "| Average minus truth | P1 | P3 | P4 |", "|---|---:|---:|---:|"]
    for n, g in groups:
        lines.append(f"| {n} | " + " | ".join(cm((g[f"{p}_cm"] - g.snow).mean()) for p in ps) + " |")
    lines += [""] + ["All days, {} minus P1: {:+.3f} cm, 95% week-block interval {:+.3f} to {:+.3f}.".format(
        p, miss(rows, p) - miss(rows, "P1"), *interval(rows, p)) for p in ps[1:]]
    lines += ["", "| Word | Trials | P1 | P3 | P4 |", "|---|---:|---:|---:|---:|"]
    for t, n in (("snow", "Snow days shown as snow"), ("rain", "Rain days shown as snow")):
        lines.append(f"| {n} | {(rows.truth == t).sum()} | " + " | ".join(f"{named(rows, p, t):.1%}" for p in ps) + " |")
    lines += ["", "| Station | Trials | P1 miss, cm | P3 | P4 | Days P4 left a source out |", "|---|---:|---:|---:|---:|---|"]
    for c, g in rows.groupby("station"):
        left = g.cut[g.cut != ""].str.split(",").explode().value_counts()
        lines.append(f"| {names[c].title()} | {len(g)} | " + " | ".join(f"{miss(g, p):.2f}" for p in ps)
                     + " | " + ", ".join(f"{m} {n}" for m, n in left.items()) + " |")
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
