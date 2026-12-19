"""Offline test registered in PREREGISTRATION_V2.md."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import rain_amount as v1
import snow_depth as sd

CACHE = v1.bt.ROOT / "data/cache/rain_amount_v2"
REG = v1.OUT / "PREREGISTRATION_V2.md"
RESULT = v1.OUT / "results_v2.md"
STATE = v1.OUT / "verdict_v2.json"
CANDIDATES = {f"{lo}/{hi} {kind}": (lo, hi, kind == "ordinary")
              for lo, hi in [(5, 15), (10, 20), (15, 30)]
              for kind in ("all", "ordinary")}


def multiplier(a, t, f, lo, hi):
    r = ((hi - a) / (hi - lo)).clip(0, 1)
    c = ((t - 1) / 2).clip(0, 1).fillna(0)
    return (1 - (1 - f) * r * c).where(a > 0, 1.)


def trim(a, t, gauge, lead, hi, ordinary):
    history = a.where((a < hi) & (t > 1)) if ordinary else a
    return v1.factor(history, gauge, lead, 120).clip(upper=1)


def predict(x, t, gauge, lead):
    a = v1.precip_consensus(x, gauge, lead).consensus
    out = pd.DataFrame({"shipped": a, "T120": a * v1.factor(a, gauge, lead, 120)})
    for key, (lo, hi, ordinary) in CANDIDATES.items():
        f = trim(a, t, gauge, lead, hi, ordinary)
        g = multiplier(a, t, f, lo, hi)
        out[key] = a * g
        out["g " + key] = g
    return out


def collect(place, obs, models, dates, start):
    obs = obs.reindex(dates.date)
    rows = []
    for lead in sd.LEADS:
        x, high, low = [v1.bt.frame(models, lead, var, obs.index)
                        for var in ("pcp", "tmax", "tmin")]
        t = ((high + low) / 2).median(axis=1)
        p = predict(x, t, obs.pcp, lead)
        p = p.assign(place=place, date=dates, lead=lead, gauge=obs.pcp,
                     temp=obs.get("temp", np.nan), forecast_temp=t)
        valid = p[dates >= start].dropna(subset=["gauge", "shipped"])
        if valid.empty or valid[list(CANDIDATES)].isna().any().any():
            raise ValueError(f"Incomplete scores for {place} lead {lead}")
        rows.append(valid)
    return pd.concat(rows, ignore_index=True)


def development():
    rows = []
    for place in v1.MAIN + ["ottawa", "yuma"]:
        obs, models = v1.inputs(place, False)
        frames = [d for m in models.values() for d in m.values()]
        first = max(obs.index.min(), min(d.index.min() for d in frames))
        last = min(obs.index.max(), max(d.index.max() for d in frames))
        if place == "kitimat":
            first = max(first, pd.Timestamp("2025-11-01").date())
            last = min(last, pd.Timestamp("2026-10-31").date())
        dates = pd.date_range(first, last)
        start = dates[0] + pd.Timedelta(days=60)
        if place not in v1.DEV:
            start = max(start, v1.START)
        rows.append(collect(place, obs, models, dates, start))
    return pd.concat(rows, ignore_index=True)


def stations():
    table = pd.read_csv(sd.OUT / "stations.csv", dtype={"climate_id": str})
    kept = table[table.kept & (table.climate_id != sd.TERRACE_A)]
    names = dict(zip(kept.climate_id, kept.name))
    if len(names) != 11:
        raise ValueError("Expected 11 stations")
    return names


def winters(place, obs, models):
    rows = []
    for w, (start, end) in sd.WINTERS.items():
        dates = pd.date_range(sd.fetch_spans()[w][0], end)
        rows.append(collect(place, obs, models, dates, pd.Timestamp(start)).assign(winter=w))
    return pd.concat(rows, ignore_index=True)


def fresh():
    rows = []
    for cid, name in stations().items():
        if not sd.cached_complete(cid):
            raise ValueError(f"Incomplete model cache at {cid}")
        path = sd.CACHE / "eccc" / f"daily_{cid}.json"
        obs = sd.parse_station(json.loads(path.read_text()))
        obs["temp"] = (obs.tmax + obs.tmin) / 2
        rows.append(winters(name, obs, sd.load_models(cid)))
    return pd.concat(rows, ignore_index=True)


def blocks(a):
    starts = a.winter.map({w: pd.Timestamp(s) for w, (s, _) in sd.WINTERS.items()})
    return (starts.dt.year * 100 + (a.date - starts).dt.days // 7)


def interval(a, k):
    delta = (a[k] - a.gauge).abs() - (a.shipped - a.gauge).abs()
    stats = delta.groupby(blocks(a)).agg(["sum", "size"])
    draws = np.random.default_rng(0).integers(len(stats), size=(1000, len(stats)))
    means = stats["sum"].to_numpy()[draws].sum(1) / stats["size"].to_numpy()[draws].sum(1)
    return np.percentile(means, [2.5, 97.5])


def change(a, k):
    return 100 * (v1.mae(a, k) / v1.mae(a, "shipped") - 1)


def protections(a, k, develop):
    h, c = a[a.gauge >= 20], a[a.temp <= 1]
    under = (h[k] < h.gauge / 2).mean()
    old = (h.shipped < h.gauge / 2).mean()
    ratio = v1.ratio(c, k)
    heavy = v1.mae(h, k) <= 1.02 * v1.mae(h, "shipped") and under <= old + .02
    cold = v1.mae(c, k) <= 1.02 * v1.mae(c, "shipped") and (
        ratio >= .90 or (not develop and v1.ratio(c, "shipped") < .90))
    return dict(heavy=change(h, k), points=100 * (under - old), cold=change(c, k),
                ratio=ratio, heavy_ok=bool(heavy), cold_ok=bool(cold))


def choose(a):
    main = a[a.place.isin(v1.MAIN)]
    scores = {}
    for k in CANDIDATES:
        p = protections(main, k, True)
        places = {s: change(g, k) for s, g in a.groupby("place")}
        ok = (p["heavy_ok"] and p["cold_ok"] and places["kitimat"] <= 0
              and places["terrace"] <= 0 and all(
                  v1.mae(g, k) <= 1.02 * v1.mae(g, "shipped") for _, g in a.groupby("place")))
        scores[k] = dict(**p, places=places, mae=v1.mae(main, k), qualifies=bool(ok))
    return min((k for k in scores if scores[k]["qualifies"]),
               key=lambda k: scores[k]["mae"], default=None), scores


def marks(a, k):
    lo, hi = interval(a, k)
    winters_delta = {w: change(g, k) for w, g in a.groupby("winter")}
    groups = dict(tuple(a.groupby("place")))
    eligible = {s: change(g, k) for s, g in groups.items()
                if g[g.gauge >= 1].date.nunique() >= 10}
    worst = max(eligible, key=eligible.get)
    p = protections(a, k, False)

    def closer(g):
        return abs(v1.ratio(g, k) - 1) < abs(v1.ratio(g, "shipped") - 1)

    count = sum(bool(closer(g)) for g in groups.values())

    def mark(name, result, ok):
        return {"name": name, "result": result, "pass": bool(ok)}

    return [
        mark("Closer", f"{change(a,k):+.3f}%, 95% interval [{lo:.5f}, {hi:.5f}] mm "
             f"([{lo/25.4:.5f}, {hi/25.4:.5f}] in)",
             v1.mae(a,k) <= .98 * v1.mae(a,"shipped") and hi < 0),
        mark("Both winters", ", ".join(f"{w} {v:+.3f}%" for w,v in winters_delta.items()),
             all(v < 0 for v in winters_delta.values())),
        mark("Total", f"{v1.ratio(a,'shipped'):.4f} to {v1.ratio(a,k):.4f}, {count}/11 closer",
             closer(a) and count >= 7),
        mark("Heavy", f"{p['heavy']:+.3f}%, under half {p['points']:+.3f} points", p["heavy_ok"]),
        mark("Cold", f"{p['cold']:+.3f}%, ratio {v1.ratio(a[a.temp<=1],'shipped'):.4f} "
             f"to {p['ratio']:.4f}", p["cold_ok"]),
        mark("No station hurt", f"Worst of {len(eligible)} is {worst} {eligible[worst]:+.3f}%",
             all(v1.mae(groups[s],k) <= 1.03 * v1.mae(groups[s],"shipped") for s in eligible)),
        mark("Root mean square", f"{v1.amount(v1.rms(a,'shipped'))} to {v1.amount(v1.rms(a,k))}",
             v1.rms(a,k) <= v1.rms(a,"shipped")),
    ]


def report(state, kit, a=None):
    k = state["chosen"]
    lines = [f"# {state['verdict']} for {k or 'all six candidates'}", ""]
    if a is not None:
        lines += ["Mark | Result | Verdict", ":---|:---|:---"]
        for i, m in enumerate(state["marks"], 1):
            lines.append(f"{i}. {m['name']} | {m['result']} | {'PASS' if m['pass'] else 'FAIL'}")
        action = ("Owner approval is required before any app change." if state["verdict"] == "PASS"
                  else "The idea is closed until another winter of data exists.")
        lines += ["", f"Across {len(a):,} winter forecasts, the average miss went from "
                  f"{v1.amount(v1.mae(a,'shipped'))} to {v1.amount(v1.mae(a,k))}. "
                  "The correction reduces amounts less as forecasts get wetter or colder. "
                  + action]
    else:
        lines += ["No candidate qualified. All seven fresh marks are untested. "
                  "The fresh data stayed closed and the idea is closed until another winter of data exists."]
    lines += ["", "## Development", "",
              "Miss is the main six mean absolute error in mm. Changes are percentages except "
              "under half (percentage points). Worst includes all eight places.", "",
              "Candidate | Miss | Kitimat | Terrace | Heavy | Under half | Cold | Cold ratio | Worst | Qualifies",
              ":---|---:|---:|---:|---:|---:|---:|---:|---:|:---"]
    for key, s in state["development"].items():
        p = s["places"]
        lines.append(f"{key} | {s['mae']:.5f} | {p['kitimat']:+.3f} | {p['terrace']:+.3f} | "
                     f"{s['heavy']:+.3f} | {s['points']:+.3f} | {s['cold']:+.3f} | "
                     f"{s['ratio']:.4f} | {max(p.values()):+.3f} | {'Yes' if s['qualifies'] else 'No'}")
    lines += ["", f"Kitimat development ({len(kit):,} rows)", "",
              "Method | Mean absolute miss (mm) | Total ratio", ":---|---:|---:"]
    for key in ["shipped", *CANDIDATES]:
        lines.append(f"{key} | {v1.mae(kit,key):.4f} | {v1.ratio(kit,key):.4f}")
    if a is not None:
        lines += ["", "## Fresh results by station and lead", "",
                  "Each cell gives shipped / corrected mean absolute miss (mm), total ratios and row count.",
                  "", "Station | All | 1 | 2 | 3 | 4 | 5", ":---" + "|---:" * 6]

        def cell(g):
            return (f"{v1.mae(g,'shipped'):.3f}/{v1.mae(g,k):.3f}, "
                    f"{v1.ratio(g,'shipped'):.3f}/{v1.ratio(g,k):.3f}, {len(g)}")

        for name, g in [("All", a), *a.groupby("place")]:
            lines.append(" | ".join([name, cell(g), *(cell(x) for _, x in g.groupby("lead"))]))
        lines += ["", "## Report only", "",
                  "Method | Miss (mm) | RMS (mm) | Ratio | Heavy miss (mm) | Cold miss (mm) | g below 1 | Mean g",
                  ":---|---:|---:|---:|---:|---:|---:|---:"]
        for key in ["shipped", k, *(x for x in CANDIDATES if x != k), "T120"]:
            label = key + (" (not eligible)" if key not in ("shipped", k) else "")
            stats = "n/a | n/a"
            if key in CANDIDATES:
                g = a["g " + key]
                stats = f"{(g<1).mean():.2%} | {g.mean():.5f}"
            lines.append(f"{label} | {v1.mae(a,key):.4f} | {v1.rms(a,key):.4f} | "
                         f"{v1.ratio(a,key):.4f} | {v1.mae(a[a.gauge>=20],key):.4f} | "
                         f"{v1.mae(a[a.temp<=1],key):.4f} | {stats}")
        big = a[a.gauge >= 40]
        lines += ["", f"At 40 mm (1.6 in) or more ({len(big)} rows), mean absolute miss went "
                  f"from {v1.amount(v1.mae(big,'shipped'))} to {v1.amount(v1.mae(big,k))}.",
                  "", "Fresh station mean uses the midpoint of recorded high and low. "
                  "The interval samples seven-day blocks from both winters together, including short final blocks. "
                  "Mean g includes dry forecasts. Each winter starts with its own August warm-up."]
    lines += ["", "## Limits", "",
              "Development uses version one's dates and warm-up, with all eight places counted. "
              "Gauges can catch too little in wind and snow. The fresh set covers winter only. "
              "Two or three stations share weather with development places. The snow study already "
              "showed generally high model totals there. No correction had been tested there.",
              "", "Weather data by Open-Meteo.com (CC BY 4.0) and ECCC."]
    return "\n".join(lines) + "\n"


def fingerprints():
    return {key: hashlib.sha256(path.read_bytes()).hexdigest()
            for key, path in [("script_sha256", SCRIPT), ("registration_sha256", REG)]}


def save(state):
    STATE.write_text(json.dumps(state, indent=2, allow_nan=False) + "\n")


def run(develop):
    CACHE.mkdir(parents=True, exist_ok=True)
    lock = CACHE / "opened"
    dev = CACHE / "development.csv"
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if lock.exists() or state.get("opened") or (CACHE / "fresh.csv").exists():
        raise SystemExit("Fresh already opened")
    hashes = fingerprints()
    if develop:
        rows = development()
        k, scores = choose(rows)
        rows.to_csv(dev, index=False)
        state = dict(**hashes, chosen=k, development=scores, opened=False,
                     verdict="Pending" if k else "FAIL", marks=[])
        save(state)
        if not k:
            RESULT.write_text(report(state, rows[rows.place == "kitimat"]))
        print(state["verdict"], k)
        return
    k = state.get("chosen")
    if k not in CANDIDATES or any(state.get(x) != y for x, y in hashes.items()):
        raise SystemExit("No valid development choice or inputs changed")
    rows = pd.read_csv(dev, float_precision="round_trip")
    if choose(rows)[0] != k:
        raise SystemExit("Choice mismatch")
    lock.touch(exist_ok=False)
    state.update(opened=True, verdict="Opened")
    save(state)
    a = fresh()
    a.to_csv(CACHE / "fresh.csv", index=False)
    state["marks"] = marks(a, k)
    state["verdict"] = "PASS" if all(m["pass"] for m in state["marks"]) else "FAIL"
    save(state)
    RESULT.write_text(report(state, rows[rows.place == "kitimat"], a))
    print(state["verdict"], k)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--develop", action="store_true")
    mode.add_argument("--fresh", action="store_true")
    run(parser.parse_args().develop)
