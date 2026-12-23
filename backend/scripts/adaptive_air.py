"""Hourly wind speed and humidity by track record (docs/ALGORITHM.md, 23 Dec 2026).

    WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/adaptive_air.py [--dev]
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import history_fetch as hf  # noqa: E402
from adaptive_rain import interval  # noqa: E402
from wxc import consensus as cs  # noqa: E402

OUT = ROOT / "docs/research/adaptive_air"
DEV = ("1068134", "1064324", hf.TOWN)  # Terrace A (tuned on); Kitimat and Terrace town (reported apart)
TOWN_FIELDS = {"WIND_SPEED": ("WSPD_SCLR", 3.6), "RELATIVE_HUMIDITY": ("HUMIDITY", 1.0)}
LEADS, DAYS, LEAST = (1, 2, 3, 5), 60, 20
RULES = ("now", "match", "half", "shift")
VALUES = {"wind": ("wind_speed_10m", "WIND_SPEED", None, "km/h", (0, 10, 20, 30, 999)),
          "humidity": ("relative_humidity_2m", "RELATIVE_HUMIDITY", 100, "points", (0, 50, 80, 101))}


def read(path):
    return json.loads(gzip.open(path).read())


def truth(cid, field):
    if cid == hf.TOWN:
        name, scale = TOWN_FIELDS[field]
        d = pd.read_csv(hf.CACHE / "bcenv" / f"{cid}.csv", usecols=["DATE_PST", name])
        hours = d.DATE_PST.str[11:13].astype(int)  # hour ending, PST; 24:00 closes the day
        s = pd.Series((d[name] * scale).to_numpy(), pd.to_datetime(d.DATE_PST.str[:10]) + pd.to_timedelta(hours + 8, unit="h"))
        return s[~s.index.duplicated()].sort_index()
    rows = [f["properties"] for p in sorted((hf.CACHE / "eccc").glob(f"hourly_{cid}_*")) for f in read(p)["features"]]
    s = pd.Series([r[field] for r in rows], index=pd.to_datetime([r["UTC_DATE"][:16] for r in rows]), dtype=float)
    return s[~s.index.duplicated()].sort_index()


def forecasts(cid, var):
    parts = {}
    for p in sorted((hf.CACHE / "om" / cid).glob("air_*")):
        h = read(p)["hourly"]
        for L in LEADS:
            s = pd.Series(np.array(h[f"{var}_previous_day{L}"], dtype=float), pd.to_datetime(h["time"]))
            parts.setdefault(L, {}).setdefault(p.name[4:].rsplit("_", 1)[0], []).append(s)
    return {L: pd.DataFrame({m: pd.concat(v).groupby(level=0).last() for m, v in x.items()}).dropna(axis=1, how="all")
            for L, x in parts.items()}


def known(X, lead, least=LEAST * 20):
    """Mean over the 60 days known when a forecast this many days ahead is made."""
    day = X.index.floor("D")
    g = X.groupby(day)
    total, n = (t.asfreq("D").fillna(0).shift(lead + 1).rolling(DAYS, min_periods=1).sum() for t in (g.sum(), g.count()))
    return (total / n).where(n >= least).reindex(day).set_axis(X.index)


def candidates(F, o, lead, top):
    O = pd.DataFrame({m: o for m in F}).where(F.notna())
    f = F.where(O.notna())
    fb, ob = known(f, lead), known(O, lead)
    vf, vo = (known(f * f, lead) - fb ** 2).clip(lower=0.25), (known(O * O, lead) - ob ** 2).clip(lower=0)
    r = ((known(f * O, lead) - fb * ob) / (vf * vo.clip(lower=0.01)) ** 0.5).clip(0, 0.99)
    out = {"now": F.median(axis=1)}
    stretch = (vo / vf) ** 0.5
    for name, k in (("match", stretch.clip(0, 4)), ("half", (stretch * r ** 0.5).clip(0, 4)), ("shift", 1.0)):
        error = (vo + k * k * vf - 2 * k * r * (vf * vo) ** 0.5).clip(lower=0.1)
        G = (ob + k * (F - fb)).clip(0, top)
        raw = (1 / error).where(G.notna())
        raw = raw.where(error.le(cs.CUT * error.where(G.notna()).median(axis=1), axis=0))
        w = cs.apply_guardrails(raw.div(raw.sum(axis=1), axis=0))
        out[name] = (G * w).sum(axis=1).where(w.notna().any(axis=1))
    return pd.DataFrame(out)


def station(cid):
    out = []
    for value, (var, field, top, _, _) in VALUES.items():
        o = truth(cid, field)
        for lead, F in forecasts(cid, var).items():
            d = candidates(F, o.reindex(F.index), lead, top)
            d["obs"] = o.reindex(F.index)
            out.append(d.dropna().assign(value=value, station=cid, lead=lead))
    return pd.concat(out)


def section(x, value, names):
    *_, unit, edges = VALUES[value]
    e = x[list(RULES)].sub(x.obs, axis=0)
    a, dates = e.abs(), x.index
    lines = [f"## {value.title()} ({len(x):,} station-hours)", "", f"Average miss in {unit}.", "",
             "| Rule | Miss | Root mean square | Bias | " + " | ".join(f"{lo} to {hi}" if hi < 999 else f"{lo} or more" for lo, hi in zip(edges, edges[1:]))
             + " | Change, 95% interval | Worst station | Verdict |", "|---|" + "---:|" * (len(edges) + 2) + "---|---:|---|"]
    top = x.obs >= edges[-2]
    shift = {p: (a[p] - a.now).groupby(x.station).mean() for p in RULES}
    passed = {}
    for p in RULES:
        d = a[p] - a.now
        lo, hi = interval(d.reset_index(drop=True), pd.Series(dates)) if p != "now" else (0, 0)
        base = a.now.groupby(x.station).mean()
        worst = (shift[p] / base).max()
        rms = (e[p] ** 2).mean() ** 0.5
        ok = hi < 0 and worst <= 0.03 and d[top].mean() <= 0 and rms < (e.now ** 2).mean() ** 0.5
        if ok:
            passed[p] = a[p].mean()
        bands = " | ".join(f"{a[p][(x.obs >= l) & (x.obs < h)].mean():.2f}" for l, h in zip(edges, edges[1:]))
        lines.append(f"| {p} | {a[p].mean():.3f} | {rms:.3f} | {e[p].mean():+.2f} | {bands} | {d.mean():+.3f} ({lo:+.3f} to {hi:+.3f}) | "
                     f"{worst:+.1%} | {'live' if p == 'now' else 'PASS' if ok else 'FAIL'} |")
    lines += ["", f"**Ships: {min(passed, key=passed.get, default='nothing')}.**", "",
              "| Station | " + " | ".join(RULES) + " |", "|---|" + "---:|" * len(RULES)]
    for c, g in a.groupby(x.station):
        lines.append(f"| {names.get(c, c)} | " + " | ".join(f"{g[p].mean():.2f}" for p in RULES) + " |")
    return lines + [""]


if __name__ == "__main__":
    ready = [c for c in [*hf.BC, hf.TOWN] if len(list((hf.CACHE / "om" / c).glob("air_*"))) >= sum(1 for p in hf.plan() if p[0] == c and p[1] == "air")]
    pick = [c for c in ready if (c in DEV) == ("--dev" in sys.argv)]
    print(f"{len(pick)} stations ready", file=sys.stderr)
    if "--dev" not in sys.argv and len(pick) < len(hf.BC) - len(DEV):
        sys.exit("waiting for every test station")
    with ProcessPoolExecutor(4) as pool:
        rows = pd.concat(pool.map(station, pick))
    meta = {hf.TOWN: "Terrace town"} | {f["properties"]["CLIMATE_IDENTIFIER"]: f["properties"]["STATION_NAME"].title()
            for f in json.loads((hf.CACHE / "stations.json").read_text())["features"]}
    text = "\n".join(["# Hourly wind and humidity by track record", "", "Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. "
                      "Leads 1, 2, 3 and 5.", ""] + [s for v in VALUES for s in section(rows[rows.value == v], v, meta)]
                     + ["Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server "
                        "End-use Licence of Environment and Climate Change Canada.", ""])
    print(text)
    if "--dev" not in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "results.md").write_text(text)
