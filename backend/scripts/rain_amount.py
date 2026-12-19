"""Offline, two-stage rain amount experiment. See PREREGISTRATION.md."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import backtest as bt
from wxc import score
from wxc.consensus import _trailing, precip_consensus

OUT = bt.ROOT / "docs/research/rain_amount"
STORE = bt.ROOT / "data/store"
START = pd.Timestamp("2025-10-01")
DEV = ["squamish", "powell-river", "victoria", "vancouver"]
MAIN = ["kitimat", "terrace", *DEV]
ALL = MAIN + ["ottawa", "yuma", "burnaby"]
METHODS = ["T60", "T120", "S60", "S120"]


def cut(payload):
    if "features" in payload:
        return {"features": [f for f in payload["features"]
                             if f["properties"]["LOCAL_DATE"][:10] < "2025-10-01"]}
    h = payload["hourly"]
    keep = [i for i, t in enumerate(h["time"]) if t < "2025-10-01T06:00"]
    return {"hourly": {k: [v[i] for i in keep] for k, v in h.items()}}


def inputs(place, develop):
    if develop and place not in DEV:
        raise ValueError("Outside development")
    bt.use_place(place)
    if develop:
        raw = cut(json.loads(bt.DAILY.read_text()))
        prev = {m: cut(json.loads((bt.PREV / f"{m}.json").read_text())) for m in bt.POOL}
        return bt.parse_daily(raw), {m: bt.previous_runs_daily(p) for m, p in prev.items()}
    if place == "terrace":
        hist = STORE / "terrace/history/airport"
        raw = score._read(hist / "eccc_daily_1068134.json")
        obs = score.eccc.parse_daily(raw)
        models = {m: score.previous_runs_daily(score._read(hist / f"prev_{m}.json"))
                  for m in bt.POOL}
    else:
        obs, models = bt.load()
        raw = json.loads(bt.DAILY.read_text()) if place in MAIN else None
    if place in MAIN:
        props = pd.DataFrame(f["properties"] for f in raw["features"])
        props.index = pd.to_datetime(props.LOCAL_DATE).dt.date
        obs["temp"] = pd.to_numeric(props.MEAN_TEMPERATURE, errors="coerce")
    return obs, models


def factor(x, gauge, lead, days):
    paired = x.where(gauge.notna())
    truth = gauge.where(paired.notna())
    n = paired.notna().shift(lead + 1).rolling(days, min_periods=1).sum()
    top = _trailing(truth, lead, days, 20) * n + 30
    bottom = _trailing(paired, lead, days, 20) * n + 30
    return (top / bottom).clip(.5, 1.5).fillna(1.)


def predict(x, gauge, lead):
    base = precip_consensus(x, gauge, lead).consensus
    out = pd.DataFrame({"shipped": base})
    for days in (60, 120):
        out[f"T{days}"] = base * factor(base, gauge, lead, days)
        scaled = x.apply(lambda s: s * factor(s, gauge, lead, days))
        out[f"S{days}"] = precip_consensus(scaled, gauge, lead).consensus
    return out


def collect(develop):
    rows, missing = [], {}
    for place in DEV if develop else ALL:
        obs, models = inputs(place, develop)
        first = max(obs.index.min(), min(d.index.min() for m in models.values() for d in m.values()))
        last = min(obs.index.max(), max(d.index.max() for m in models.values() for d in m.values()))
        if place == "kitimat":
            first = max(first, pd.Timestamp("2025-11-01").date())
            last = min(last, pd.Timestamp("2026-10-31").date())
        dates = pd.date_range(first, last)
        obs = obs.reindex(dates.date)
        eligible = (dates >= dates[0] + pd.Timedelta(days=60))
        eligible &= dates < START if develop else dates >= START
        missing[place] = int(obs.pcp[eligible].isna().sum())
        for lead in range(1, 8):
            x = bt.frame(models, lead, "pcp", obs.index)
            pred = predict(x, obs.pcp, lead)
            pred = pred.assign(date=dates, place=place, lead=lead, gauge=obs.pcp,
                               temp=obs.get("temp", np.nan))
            valid = pred[eligible].dropna(subset=["gauge", "shipped"])
            if valid.empty or valid[METHODS].isna().any().any():
                raise ValueError(f"Unmatched scores at {place} lead {lead}")
            rows.append(valid)
    return pd.concat(rows, ignore_index=True), missing


def mae(a, key):
    return (a[key] - a.gauge).abs().mean()


def rms(a, key):
    return np.sqrt(((a[key] - a.gauge) ** 2).mean())


def ratio(a, key):
    return a[key].sum() / a.gauge.sum()


def choose(a):
    groups = list(a[a.lead <= 5].groupby(["place", "lead"]))
    scores = {k: {fn.__name__: float(np.mean([fn(g, k) / fn(g, "shipped") for _, g in groups]))
                  for fn in (mae, rms)} for k in METHODS}
    ok = [k for k in METHODS if scores[k]["rms"] <= 1 and scores[k]["mae"] < 1]
    return min(ok, key=lambda k: scores[k]["mae"], default=None), scores


def interval(a, key):
    block = (a.date - START).dt.days // 7
    delta = (a[key] - a.gauge).abs() - (a.shipped - a.gauge).abs()
    stats = delta.groupby(block).agg(["sum", "size"]).reindex(range(block.max()+1), fill_value=0)
    draws = np.random.default_rng(0).integers(len(stats), size=(1000, len(stats)))
    means = stats["sum"].to_numpy()[draws].sum(1) / stats["size"].to_numpy()[draws].sum(1)
    return np.percentile(means, [2.5, 97.5])


def marks(rows, key):
    a = rows[rows.lead <= 5]
    main = a[a.place.isin(MAIN)]
    heavy = main[main.gauge >= 20]
    cold = main[main.temp <= 1]
    wet = a[(a.place == "yuma") & (a.gauge >= 1)].date.nunique()
    places = MAIN + ["ottawa"] + (["yuma"] if wet >= 10 else [])
    groups = dict(tuple(a.groupby("place")))

    def change(g):
        return 100 * (mae(g, key) / mae(g, "shipped") - 1)

    def under(k):
        return (heavy[k] < heavy.gauge / 2).mean()

    def closer(g):
        return abs(ratio(g, key) - 1) < abs(ratio(g, "shipped") - 1)

    def mark(name, result, limit, passed):
        return dict(name=name, result=result, limit=limit, **{"pass": bool(passed)})

    lo, hi = interval(main, key)
    north = [groups[p] for p in MAIN[:2]]
    better = [p for p in MAIN if closer(groups[p])]
    kit = groups["kitimat"]
    share = 100 * (under(key) - under("shipped"))
    worst = max(places, key=lambda p: change(groups[p]))
    old, new = ratio(cold, "shipped"), ratio(cold, key)
    return [
        mark("Closer", f"{change(main):+.3f}%, 95% interval [{lo:.5f}, {hi:.5f}] mm",
             "at least 2% lower and upper end below zero",
             mae(main, key) <= .98 * mae(main, "shipped") and hi < 0),
        mark("Kitimat and Terrace", ", ".join(f"{change(g):+.3f}%" for g in north),
             "both at or below 0%", all(change(g) <= 0 for g in north)),
        mark("Total", f"Kitimat {ratio(kit, 'shipped'):.4f} to {ratio(kit, key):.4f}, "
             f"{len(better)}/6 closer", "nearer 1 at Kitimat and at least 4/6",
             "kitimat" in better and len(better) >= 4),
        mark("Heavy", f"{change(heavy):+.3f}%, under half {share:+.3f} points",
             "at most +2% and +2 percentage points",
             mae(heavy, key) <= 1.02 * mae(heavy, "shipped") and under(key) <= under("shipped") + .02),
        mark("Cold", f"{change(cold):+.3f}%, ratio {old:.4f} to {new:.4f}",
             "at most +2%, ratio at least 0.90 unless shipped below 0.90",
             mae(cold, key) <= 1.02 * mae(cold, "shipped") and (new >= .90 or old < .90)),
        mark("No place hurt", f"worst {worst} {change(groups[worst]):+.3f}%, Yuma {wet} wet days",
             "at most +2% each, Yuma counts from 10 wet days", all(
                 mae(groups[p], key) <= 1.02 * mae(groups[p], "shipped") for p in places)),
        mark("Root mean square", f"{rms(main, 'shipped'):.5f} to {rms(main, key):.5f} mm",
             "no increase", rms(main, key) <= rms(main, "shipped")),
    ]


def amount(v):
    return f"{v:.3f} mm ({v/25.4:.3f} in)"


def live(key):
    a = pd.read_csv(STORE / "kitimat/live_issues.csv", parse_dates=["target_date"])
    a = a[(a.slot == "morning") & (a.lead == 1)].set_index("target_date")
    dates = pd.date_range("2026-12-04", "2026-12-17")
    a = a.reindex(pd.date_range(dates[0] - pd.Timedelta(days=121), dates[-1]))
    x, y = a.precip_mm, a.obs_precip
    paired = (x.notna() & y.notna()).shift(2).rolling(int(key[1:]), min_periods=1).sum()
    window = a.loc[dates].dropna(subset=["precip_mm", "obs_precip"])
    prefix = f"Kitimat morning lead 1, 4 to 17 Dec 2026, {len(window)}/14 pairs"
    if window.empty:
        return prefix + ". No live comparison possible."
    prefix += f". Shipped {amount(window.precip_mm.sum())}, gauge {amount(window.obs_precip.sum())}."
    if key.startswith("S"):
        return prefix + " The issue table lacks separate source amounts."
    corrected = x * factor(x, y, 1, int(key[1:]))
    return (prefix + f" {key} {amount(corrected.loc[window.index].sum())}. "
            f"Prior morning pairs ranged from {paired.loc[dates].min():.0f} to "
            f"{paired.loc[dates].max():.0f}. Below 20 pairs the factor stays 1.")


def report(a, state):
    key = state["chosen"]
    main = a[a.place.isin(MAIN) & (a.lead <= 5)]
    lines = [f"# {state['verdict']} for {key}", "", "Mark | Result | Limit | Verdict", ":---|:---|:---|:---"]
    for i, m in enumerate(state["marks"], 1):
        lines.append(f"{i}. {m['name']} | {m['result']} | {m['limit']} | {'PASS' if m['pass'] else 'FAIL'}")
    decision = "Nothing ships." if state["verdict"] == "FAIL" else "Any change needs owner approval."
    lines += ["", f"Across {len(main):,} forecasts at the six main places, the average absolute miss "
              f"went from {amount(mae(main, 'shipped'))} to {amount(mae(main, key))}. "
              f"{key} adjusts the shipped amount using the previous {key[1:]} days of available history. "
              f"On heavy days the share forecast below half the measured amount went from "
              f"{100*(main.shipped[main.gauge >= 20] < main.gauge[main.gauge >= 20]/2).mean():.2f}% "
              f"to {100*(main[key][main.gauge >= 20] < main.gauge[main.gauge >= 20]/2).mean():.2f}%. "
              f"{decision}", "", "## Holdout by place and lead", "",
              f"Each cell gives shipped / {key} absolute miss (mm), shipped / {key} forecast-to-gauge "
              "total ratio, then row count. Leads 6 and 7 and Burnaby are report only.", "",
              "Place | " + " | ".join(f"Lead {i}" for i in range(1, 8)), "|".join([":---"] * 8)]

    def cell(g):
        ratios = (f"{ratio(g, 'shipped'):.3f}/{ratio(g, key):.3f}" if g.gauge.sum() else "undefined")
        return f"{mae(g, 'shipped'):.3f}/{mae(g, key):.3f}, {ratios}, {len(g)}"

    for p in ALL:
        lines.append(p + " | " + " | ".join(cell(g) for _, g in a[a.place == p].groupby("lead")))
    lines += ["", "## Report only", "", "Main six, leads 1 to 5. The same measures appear below.", "",
              "Month | Miss (mm), ratio, n", ":---|:---"]
    for month, g in main.groupby(main.date.dt.strftime("%Y-%m")):
        lines.append(f"{month} | {cell(g)}")
    lines += ["", "Unchosen methods are ineligible. Main six, leads 1 to 5.", "",
              "Method | Absolute miss (mm) | Root mean square (mm) | Ratio", ":---|---:|---:|---:"]
    for k in METHODS:
        if k != key:
            lines.append(f"{k} | {mae(main, k):.4f} | {rms(main, k):.4f} | {ratio(main, k):.4f}")
    lines += ["", live(key), "", "Missing gauge days after warm-up in the overlapping records, counted once per place.",
              "", "Place | Development | Holdout | Scored holdout dates", ":---|---:|---:|:---"]
    for p in ALL:
        dates = a.loc[a.place == p, "date"]
        lines.append(f"{p} | {state['development_missing'].get(p, 'n/a')} | {state['holdout_missing'][p]} "
                     f"| {dates.min().date()} to {dates.max().date()}")
    lines += ["", "## Limits", "",
              "Gauges can catch too little in wind and snow. Some apparent overforecasting may come from the gauge. "
              "Burnaby shares Vancouver’s gauge. The live dates prompted the study and never affect the verdict.", "",
              "Warm-up uses the first 60 calendar days of overlapping records. Cold uses the reported station mean "
              "at or below 1 °C (33.8 °F). Heavy begins at 20 mm (0.8 in), Yuma wet days at 1 mm (0.04 in). "
              "Miss changes compare absolute errors unless marked root mean square. Bootstrap draws use NumPy "
              "default_rng(0) and linear percentiles. Decisions use unrounded values."]
    return "\n".join(lines) + "\n"


def hashes():
    return {k: hashlib.sha256(path.read_bytes()).hexdigest() for k, path in
            [("script_sha256", SCRIPT), ("registration_sha256", OUT / "PREREGISTRATION.md")]}


def run(develop):
    path = OUT / "verdict.json"

    def save():
        path.write_text(json.dumps(state, indent=2, allow_nan=False) + "\n")

    state = json.loads(path.read_text()) if path.exists() else {}
    if state.get("opened") or any((OUT / f).exists() for f in ("holdout.csv", "results.md")):
        raise SystemExit("Holdout already opened")
    if develop:
        a, missing = collect(True)
        key, scores = choose(a)
        a.to_csv(OUT / "development.csv", index=False)
        state = dict(hashes(), chosen=key, development=scores, development_missing=missing,
                     verdict="READY" if key else "FAIL", opened=False)
    else:
        key = state.get("chosen")
        if (key not in METHODS or state.get("verdict") != "READY"
                or any(state.get(k) != v for k, v in hashes().items())
                or choose(pd.read_csv(OUT / "development.csv"))[0] != key):
            raise SystemExit("Missing or changed development decision")
        (OUT / "holdout.csv").touch(exist_ok=False)
        state.update(opened=True, verdict="OPEN")
        save()
        a, missing = collect(False)
        a.to_csv(OUT / "holdout.csv", index=False)
        checks = marks(a, key)
        state.update(holdout_missing=missing, marks=checks,
                     verdict="PASS" if all(m["pass"] for m in checks) else "FAIL")
        save()
        (OUT / "results.md").write_text(report(a, state))
    save()
    print(key, state["verdict"], len(a))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--develop", action="store_true")
    mode.add_argument("--holdout", action="store_true")
    run(parser.parse_args().develop)
