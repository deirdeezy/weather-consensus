"""Temperature at places with no station of their own: MK Bay from the station beside it, Lakelse Lake
from its neighbours (docs/ALGORITHM.md, 23 Dec 2026).

    uv run python backend/scripts/nearby_record.py <TEMP_MEAN.csv.gz of the station archive>
Weather data by Open-Meteo.com (CC BY 4.0). Contains information licensed under the Open Government Licence - British Columbia.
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
from wxc import consensus as cs, score, townblend as tb  # noqa: E402

ARCHIVE, OUT = ROOT / "data/cache/catalogue-20261129", ROOT / "docs/research/nearby_record"
STATION = {"mk-bay-marina": "E282711", "terrace": "E300350"}
FIRST, LAST = pd.Timestamp("2025-03-01"), pd.Timestamp("2026-10-31")


def one_source(folder):
    parts = {}
    for p in sorted(folder.glob("*.json.gz")):
        for k, v in json.loads(gzip.open(p).read())["response"]["hourly"].items():
            parts.setdefault(k, []).extend(v)
    return folder.name, score.previous_runs_daily({"hourly": {k: v for k, v in parts.items() if len(v) == len(parts["time"])}})


def truth(csv, sid):
    d = pd.read_csv(csv, usecols=["DATE_PST", "EMS_ID", "RAW_VALUE"]).query("EMS_ID == @sid").dropna()
    return tb.town_series({tb.hour_start_utc(t): float(v) for t, v in zip(d.DATE_PST, d.RAW_VALUE)
                           if tb.VALID_C[0] <= v <= tb.VALID_C[1]} if not d.DATE_PST.str.contains("24:00").any() else
                          {(pd.Timestamp(t[:10]) + pd.Timedelta(hours=int(t[11:13]) + 7)).strftime("%Y-%m-%dT%H:%M"): float(v)
                           for t, v in zip(d.DATE_PST, d.RAW_VALUE) if tb.VALID_C[0] <= v <= tb.VALID_C[1]})


def record(F, o, lead):
    E = F.sub(o, axis=0)
    bias = cs._trailing(E, lead, cs.BIAS_DAYS, 10)
    return bias, cs._trailing((E - bias) ** 2, lead, cs.WEIGHT_DAYS, 20)


def weighted(F, bias, mse):
    G = F - bias
    raw = (1 / mse).where(G.notna())
    w = cs.apply_guardrails(raw.div(raw.sum(axis=1), axis=0))
    return (G * w).sum(axis=1).where(w.notna().any(axis=1))


def main(csv):
    with ProcessPoolExecutor(4) as pool:
        models = {p: dict(pool.map(one_source, sorted(x for x in (ARCHIVE / p).iterdir() if x.is_dir()))) for p in STATION}
    obs = {p: truth(csv, s) for p, s in STATION.items()}
    days, rows = pd.date_range("2025-01-01", LAST).date, []
    for lead in range(1, 8):
        for var in ("tmax", "tmin"):
            F = {p: pd.DataFrame({m: d[lead][var] for m, d in models[p].items() if lead in d}).reindex(days) for p in STATION}
            o = {p: obs[p][var].reindex(days) for p in STATION}
            own = {p: record(F[p], o[p], lead) for p in STATION}
            for p, other in (("mk-bay-marina", "terrace"), ("terrace", "mk-bay-marina")):
                rows.append(pd.DataFrame({"plain": F[p].mean(axis=1), "own": weighted(F[p], *own[p]), "near": weighted(F[p], *own[other]),
                                          "obs": o[p], "place": p, "lead": lead, "var": var, "date": pd.to_datetime(days)}))
    x = pd.concat(rows).query("date >= @FIRST").dropna().reset_index(drop=True)
    miss = x[["plain", "own", "near"]].sub(x.obs, axis=0).abs()

    def interval(d, dates):
        g = d.groupby((dates - FIRST).dt.days // 7).agg(["sum", "size"]).to_numpy()
        pick = np.random.default_rng(0).integers(0, len(g), (1000, len(g)))
        return np.percentile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])

    lines, ok = ["# A track record for places with no station of their own", "", "Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. Average miss in deg C.", "",
                 "## MK Bay Marina, own forecasts against Haisla Village", "", "| | Days | Plain average | Rule O | Change, 95% interval |", "|---|---:|---:|---:|---|"], True
    for var in ("tmax", "tmin"):
        k = (x.place == "mk-bay-marina") & (x["var"] == var)
        a, b = miss.plain[k].mean(), miss.own[k].mean()
        lo, hi = interval((miss.own - miss.plain)[k], x.date[k])
        by = (miss.own - miss.plain)[k].groupby(x.lead[k]).mean()
        ok &= b <= 0.95 * a and hi < 0 and by.max() <= 0
        lines.append(f"| {'High' if var == 'tmax' else 'Low'} | {k.sum()} | {a:.2f} | {b:.2f} | {b - a:+.2f} ({lo:+.2f} to {hi:+.2f}) |")
        lines += [f"| day {L} | {(k & (x.lead == L)).sum()} | {miss.plain[k & (x.lead == L)].mean():.2f} | {miss.own[k & (x.lead == L)].mean():.2f} | |" for L in range(1, 8)]
    lines += ["", f"**{'PASS' if ok else 'FAIL'}.**", "", "## Borrowed from the other station (rule N, for Lakelse Lake)", "",
              "| Left out | Plain average | Rule N | With its own record |", "|---|---:|---:|---:|"]
    both = [(p, miss.plain[x.place == p].mean(), miss.near[x.place == p].mean(), miss.own[x.place == p].mean()) for p in STATION]
    lines += [f"| {p} | {a:.2f} | {n:.2f} | {o:.2f} |" for p, a, n, o in both]
    ok = all(n <= a for _, a, n, _ in both) and miss.near.mean() <= 0.97 * miss.plain.mean()
    lines += ["", f"**{'PASS' if ok else 'FAIL'}.**", "", "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licensed under the Open Government Licence - British Columbia.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
