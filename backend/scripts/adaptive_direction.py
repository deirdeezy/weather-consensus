"""Hourly wind direction by track record (docs/ALGORITHM.md, 23 Dec 2026).

    WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/adaptive_direction.py [--dev]
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import adaptive_air as air  # noqa: E402
import adaptive_rain as ar  # noqa: E402
from wxc import consensus as cs  # noqa: E402

RULES = ("D0", "D1", "D2")


def truth(cid):
    if cid == air.hf.TOWN:
        d = pd.read_csv(air.hf.CACHE / "bcenv" / f"{cid}.csv", usecols=["DATE_PST", "WDIR_VECT"])
        when = pd.to_datetime(d.DATE_PST.str[:10]) + pd.to_timedelta(d.DATE_PST.str[11:13].astype(int) + 8, unit="h")
        s = pd.Series(d.WDIR_VECT.to_numpy(), when)
        return s[~s.index.duplicated()].sort_index()
    s = air.truth(cid, "WIND_DIRECTION") * 10  # tens of degrees; 0 is calm, 36 is north
    return s.where(s > 0)


def forecasts(cid, var, group):
    parts = {}
    for p in sorted((air.hf.CACHE / "om" / cid).glob(f"{group}_*")):
        h = air.read(p)["hourly"]
        for L in air.LEADS:
            s = pd.Series(np.array(h[f"{var}_previous_day{L}"], dtype=float), pd.to_datetime(h["time"]))
            parts.setdefault(L, {}).setdefault(p.name[len(group) + 1:].rsplit("_", 1)[0], []).append(s)
    return {L: pd.DataFrame({m: pd.concat(v).groupby(level=0).last() for m, v in x.items()}) for L, x in parts.items()}


def station(cid):
    o, speed = truth(cid), air.truth(cid, "WIND_SPEED")
    W, out = forecasts(cid, "wind_speed_10m", "air"), []
    for lead, F in forecasts(cid, "wind_direction_10m", "dir").items():
        F = F.dropna(axis=1, how="all")
        w = W[lead].reindex(index=F.index, columns=F.columns)
        ob, sp = o.reindex(F.index), speed.reindex(F.index)
        z = np.exp(1j * np.radians(F))
        turn = np.exp(1j * np.radians(F.sub(ob, axis=0).where(sp >= 5)))  # forecast against station
        re, im = air.known(pd.DataFrame(np.real(turn), F.index, F.columns), lead, 100), air.known(pd.DataFrame(np.imag(turn), F.index, F.columns), lead, 100)
        size = np.hypot(re, im)
        shares = lambda e: cs.apply_guardrails((1 / (e + 0.05)).where(F.notna()))
        arrows = {"D0": z * w, "D1": z * shares(1 - re),
                  "D2": z * np.exp(-1j * np.arctan2(im, re)) * shares(1 - size)}
        d = pd.DataFrame({k: np.degrees(np.angle(v.sum(axis=1).where((v.abs() > 0).any(axis=1)))) % 360 for k, v in arrows.items()})
        d = d.sub(ob, axis=0).apply(lambda s: ((s + 180) % 360 - 180).abs())
        out.append(d[sp >= 5].assign(speed=sp).dropna().assign(station=cid, lead=lead))
    return pd.concat(out)


if __name__ == "__main__":
    full = {c: sum(1 for p in air.hf.plan() if p[0] == c and p[1] == "dir") for c in [*air.hf.BC, air.hf.TOWN]}
    ready = [c for c, n in full.items() if len(list((air.hf.CACHE / "om" / c).glob("dir_*"))) >= n]
    pick = [c for c in ready if (c in air.DEV) == ("--dev" in sys.argv)]
    if "--dev" not in sys.argv and len(pick) < 11:
        sys.exit(f"{len(pick)} of 11 test stations ready")
    with ProcessPoolExecutor(4) as pool:
        x = pd.concat(pool.map(station, pick))
    meta = {air.hf.TOWN: "Terrace town"} | {f["properties"]["CLIMATE_IDENTIFIER"]: f["properties"]["STATION_NAME"].title()
                                            for f in json.loads((air.hf.CACHE / "stations.json").read_text())["features"]}
    windy = x.speed >= 20
    lines = ["# Hourly wind direction by track record", "", "Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. "
             f"Leads 1, 2, 3 and 5, {len(x):,} station-hours with 5 km/h or more.", "",
             "| Rule | Average miss | Within 45° | Miss at 20 km/h or more | Change, 95% interval | Worst station | Verdict |",
             "|---|---:|---:|---:|---|---:|---|"]
    for p in RULES:
        d = x[p] - x.D0
        lo, hi = ar.interval(d.reset_index(drop=True), pd.Series(x.index)) if p != "D0" else (0, 0)
        worst = d.groupby(x.station).mean().max()
        ok = hi < 0 and worst <= 1 and d[windy].mean() <= 0
        lines.append(f"| {p} | {x[p].mean():.1f}° | {(x[p] <= 45).mean():.1%} | {x[p][windy].mean():.1f}° | {d.mean():+.2f} ({lo:+.2f} to {hi:+.2f}) | "
                     f"{worst:+.2f} | {'live' if p == 'D0' else 'PASS' if ok else 'FAIL'} |")
    lines += ["", "| Station | D0 | D1 | D2 |", "|---|---:|---:|---:|"]
    lines += [f"| {meta.get(c, c)} | " + " | ".join(f"{g[p].mean():.1f}°" for p in RULES) + " |" for c, g in x.groupby("station")]
    text = "\n".join(lines + ["", "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server "
                              "End-use Licence of Environment and Climate Change Canada.", ""])
    print(text)
    if "--dev" not in sys.argv:
        (air.OUT / "direction.md").write_text(text)
