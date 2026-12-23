"""Rain or snow from the weighted temperature, P2 against the shipped P1
(docs/ALGORITHM.md, 22 Dec 2026). Reuses snow_phase.py's saved data and truth;
no network. Run: uv run python backend/scripts/snow_phase_weighted.py
"""
from __future__ import annotations

from fractions import Fraction

import numpy as np
import pandas as pd

import snow_depth as sd
import snow_phase as sp
from wxc import consensus as cs, daily, eccc, openmeteo as om
from wxc.phase import MIN_MM, hour_share, wet_bulb

OUT = sd.OUT.parent / "snow_phase_weighted"


def day_weights(hi, lo, obs, lead):
    """hourly.temp_weights before guardrails: 1 / mean of the high and low squared errors."""
    def mse(f, o):
        e = f.sub(o, axis=0)
        return cs._trailing((e - cs._trailing(e, lead, cs.BIAS_DAYS, 10)).pow(2), lead, cs.WEIGHT_DAYS, 20)
    a, b = mse(hi, obs.tmax), mse(lo, obs.tmin)
    return 1 / ((a.fillna(b) + b.fillna(a)) / 2)


def replay(cid, winter, obs, frames, models, lead):
    a, b = sd.WINTERS[winter]
    days = pd.Index(pd.date_range(a, b).date, name="date")
    hist = pd.Index(pd.date_range(sd.fetch_spans()[winter][0], b).date)
    o = obs.reindex(hist)
    hi, lo = (pd.DataFrame({m: ls[lead][f] for m, ls in models.items() if lead in ls}).reindex(hist)
              for f in ("tmax", "tmin"))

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
    p1 = corrected.mean(axis=1)
    p2 = ((corrected * w).sum(axis=1) / w.sum(axis=1)).where(w.notna().any(axis=1)).fillna(p1)
    rh, mm = hours(sp.RH).median(axis=1), hours("precipitation").median(axis=1)
    out = pd.DataFrame(index=days)
    out["station"], out["winter"], out["lead"], out["truth"] = cid, winter, lead, sp.truth(cid, obs)
    if cid == sd.TERRACE_A:
        out["snow_cm"] = obs.snow
    for name, tc in (("P1", p1), ("P2", p2)):
        tw = wet_bulb(tc, rh)
        out[name] = sp.p1(tw, mm, dates)
        share = tw.map(lambda x: hour_share(x)).astype(float)
        out[f"{name}_cm"] = (share * mm.where(mm >= MIN_MM, 0)).groupby(dates).sum(min_count=20)
    return out.reset_index()


def verdict(rows):
    main = rows[rows.lead <= 3]
    k, t = main[main.station == sd.KITIMAT], main[main.station == sd.TERRACE_A]
    d = lambda r, i: sp.rates(r, "P2")[i] - sp.rates(r, "P1")[i]
    amounts = t.dropna(subset=["snow_cm", "P1_cm", "P2_cm"])
    mae = {p: float((amounts[f"{p}_cm"] - amounts.snow_cm).abs().mean()) for p in ("P1", "P2")}
    return {"a": d(k, 0) >= Fraction(5, 100), "b": d(k, 1) <= Fraction(5, 100),
            "c": all(d(k[k.winter == w], 0) >= 0 for w in sd.WINTERS),
            "d": d(t, 1) <= Fraction(5, 100) and d(t, 0) >= 0,
            "e": mae["P2"] - mae["P1"] <= 0.10}, amounts


def amount_lines(a):
    lines = ["| Days | Trials | P1 mean miss | P2 mean miss | P1 average minus truth | P2 average minus truth |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, g in (("All", a), ("1 cm or more fell", a[a.snow_cm >= 1]), ("10 cm or more fell", a[a.snow_cm >= 10])):
        e = {p: g[f"{p}_cm"] - g.snow_cm for p in ("P1", "P2")}
        lines.append(f"| {name} | {len(g)} | " + " | ".join(
            f"{x:.2f} cm ({x / 2.54:.2f} in)" for x in
            (e["P1"].abs().mean(), e["P2"].abs().mean(), e["P1"].mean(), e["P2"].mean())) + " |")
    return lines


def main():
    requests, results = list(sp.plan()), []
    if missing := [r for r in requests if not r.path.exists()]:
        raise SystemExit(f"{len(missing)} inputs missing: run snow_phase.py --fetch first")
    for cid in sp.PLACES:
        obs = sp.observations(cid)
        models = sd.load_kitimat_models(sd.CACHE.parent) if cid == sd.KITIMAT else sd.load_models(cid)
        for w in sd.WINTERS:
            frames, by_model = sp.load_winter(cid, w, [r for r in requests if r.station == cid and r.winter == w], models)
            results += [replay(cid, w, obs, frames, by_model, lead) for lead in sd.LEADS]
    rows = pd.concat(results, ignore_index=True)
    checks, amounts = verdict(rows)
    text = {"a": "Kitimat hit gains at least 5 points.", "b": "Kitimat false snow rises by at most 5 points.",
            "c": "Kitimat hit does not fall in either winter.",
            "d": "Terrace A false snow rises by at most 5 points and hit does not fall.",
            "e": "Terrace A snow amount miss rises by at most 0.10 cm (0.04 in)."}
    lines = ["# Rain or snow from the weighted temperature", "",
             f"**{'PASS' if all(checks.values()) else 'FAIL'}** for P2. Pre-registered 22 Dec 2026 in `docs/ALGORITHM.md`.", "",
             *[f"- ({k}) {'PASS' if ok else 'FAIL'}  {text[k]}" for k, ok in checks.items()], "",
             "## P1 (shipped) and P2 (weighted)", "", "Hit: share of snow days shown as snow. "
             "False snow: share of rain days shown as snow. Leads 4 to 5 are report only.", "",
             *sp.tables(rows, {"P1": "P1", "P2": "P2"}), "", "## Terrace A snow amount, leads 1 to 3", "",
             *amount_lines(amounts), "", om.CREDIT + ". " + eccc.CREDIT]
    OUT.mkdir(parents=True, exist_ok=True)
    rows.to_csv(OUT / "per_day.csv", index=False)
    (OUT / "results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
