"""Independent audit checks for the no-station study (docs/handoff/37-40-audit.md).

Run from the repository root: uv run python docs/research/no_station/audit/audit_checks.py leak subsets intervals sim indep
Offline. Writes CSVs next to this file (scores.pkl is a local cache and is not committed)."""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "docs/research/no_station"))
import score  # noqa: E402
from score import PANEL, LEADS, RAW, LOCAL, TEST, END, START, matrices, truth, params, predict, pooled  # noqa: E402
from study import PILOT  # noqa: E402

OUT = ROOT / "docs/research/no_station/audit"
model, obs, grid = score.read("forecasts"), score.read("observations"), score.read("analyses")
dates = pd.date_range(START, END)
fcasts = {s.id: matrices(model, s.id, dates) for s in PANEL}
choices = score.neighbours(fcasts)
LAG = {"ERA5": 5, "URMA": 1, "RDPA": 1}


def all_predictions(obs, grid):
    out = {}
    targets = {s.id: truth(obs, s.id, "station", dates) for s in PANEL}
    for lead in LEADS:
        for var in score.VARS:
            trained = {s.id: params(fcasts[s.id][lead, var], targets[s.id][var], lead, var) for s in PANEL}
            for s in PANEL:
                f = fcasts[s.id][lead, var]
                raw = f.mean(axis=1).where(f.count(axis=1) >= 3)
                out[s.id, lead, var, LOCAL] = predict(f, trained[s.id], var)[0]
                for kind, sites in choices[s.id].items():
                    st = pooled(trained, sites, s)
                    pred = predict(f, st, var)[0]
                    out[s.id, lead, var, kind] = pred
                    if kind == "terrain":
                        out[s.id, lead, var, "half_terrain"] = (raw + pred) / 2
                        if var != "pcp":
                            out[s.id, lead, var, "terrain_weights"] = predict(f, (f * 0, st[1]), var)[0]
                names = ["ERA5"] + (["URMA"] if s.id.startswith("US") else ["RDPA"] if var == "pcp" else [])
                for name in names:
                    proxy = truth(grid, s.id, name, dates)[var]
                    out[s.id, lead, var, name] = predict(f, params(f, proxy, lead, var, LAG[name]), var)[0]
    return out


def leakage():
    base = all_predictions(obs, grid)
    rows = []
    for issue in ["2026-07-08", "2026-07-29", "2026-08-15"]:
        I = pd.Timestamp(issue)
        o = obs.copy()
        m = (o.source == "station") & (o.date >= I)
        o.loc[m, ["tmax", "tmin", "pcp"]] += 17.0
        g = grid.copy()
        for name, lag in [("ERA5", 5), ("URMA", 1), ("RDPA", 1), ("URMA background", 1)]:
            mg = (g.source == name) & (g.date >= I - pd.Timedelta(days=lag))
            g.loc[mg, ["tmax", "tmin", "pcp"]] += 17.0
        pert = all_predictions(o, g)
        for key, a in base.items():
            sid, lead, var, method = key
            b = pert[key]
            issued = a.index - pd.Timedelta(days=lead)
            before = (issued <= I) & (a.index >= pd.Timestamp(TEST))
            after = issued == I + pd.Timedelta(days=1)
            d_before = (a[before] - b[before]).abs().max()
            d_after = (a[after] - b[after]).abs().max()
            rows.append(dict(issue=issue, station=sid, lead=lead, var=var, method=method,
                             cases_before=int(a[before].notna().sum()), max_change_before=d_before,
                             changed_next_day=bool(d_after > 1e-9) if np.isfinite(d_after) else None))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "leakage.csv", index=False)
    s = df.groupby("method").agg(cases=("cases_before", "sum"), worst=("max_change_before", "max"),
                                 power=("changed_next_day", "mean"))
    print("LEAKAGE (issue-date perturbation +17)\n", s.to_string())


def scores_frame():
    p = OUT / "scores.pkl"
    if p.exists():
        return pickle.loads(p.read_bytes())
    sc, _, _ = score.score_panel(model, obs, grid)
    p.write_bytes(pickle.dumps(sc))
    return sc


def subsets(sc):
    pilot = {s.id for s in PILOT}
    groups = {"all 20": None, "12 not in step 29 pilot": lambda x: ~x.station.isin(pilot),
              "8 step 29 pilot": lambda x: x.station.isin(pilot),
              "Canada": lambda x: ~x.station.str.startswith("US"), "US": lambda x: x.station.str.startswith("US")}
    rows = []
    for gname, sel in groups.items():
        for var in score.VARS:
            f = sc[sc["var"] == var].dropna(subset=[LOCAL])
            if sel is not None:
                f = f[sel(f)]
            for method in [LOCAL, "terrain", "half_terrain", "analogue", "ERA5", "URMA", "RDPA"]:
                if method not in f or f[method].notna().sum() == 0:
                    continue
                r = score.metric_row(f, method, RAW, var=var)
                if r:
                    rows.append(dict(group=gname, **{k: r[k] for k in ["var", "method", "sites", "cases", "gain", "lo", "hi"]}))
            if var != "pcp":
                for method in ["URMA"]:
                    if method in f and f[method].notna().any():
                        r = score.metric_row(f, method, "half_terrain", var=var)
                        if r:
                            rows.append(dict(group=gname + " (vs half terrain)", **{k: r[k] for k in ["var", "method", "sites", "cases", "gain", "lo", "hi"]}))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "subsets.csv", index=False, float_format="%.3f")
    print("SUBSETS\n", df.to_string(float_format=lambda x: f"{x:.3f}"))


def intervals(sc):
    rows = []
    orig = score.BLOCK
    for var in score.VARS:
        f = sc[sc["var"] == var].dropna(subset=[LOCAL])
        for method in [LOCAL, "half_terrain"]:
            sub = f.dropna(subset=[method, RAW]).copy()
            sub["gain"] = sub[RAW] - sub[method]
            for block in [1, 3, 7, 14, 21]:
                score.BLOCK = block
                for spatial in [False, True]:
                    v, lo, hi = score.interval(sub, "gain", spatial=spatial)
                    rows.append(dict(var=var, method=method, block=block, sites_resampled=spatial, gain=v, lo=lo, hi=hi, width=hi - lo))
            score.BLOCK = orig
            # Site-only cluster view: per-site mean gain, t interval with 19 df.
            per = sub.groupby(["station", "date"]).gain.mean().groupby("station").mean()
            se = per.std(ddof=1) / np.sqrt(len(per))
            rows.append(dict(var=var, method=method, block="site t", sites_resampled=True, gain=per.mean(),
                             lo=per.mean() - 2.093 * se, hi=per.mean() + 2.093 * se, width=2 * 2.093 * se))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "interval_sensitivity.csv", index=False, float_format="%.3f")
    print("INTERVALS\n", df.to_string(float_format=lambda x: f"{x:.3f}"))


def coverage_sim(sc, nsim=400):
    """Simulate a null panel with the observed day-to-day and cross-site correlation of the high gain."""
    rng = np.random.default_rng(1)
    out = []
    for var, method in [("tmax", LOCAL), ("tmin", LOCAL), ("tmax", "half_terrain"), ("tmin", "half_terrain")]:
        f = sc[sc["var"] == var].dropna(subset=[LOCAL, method, RAW]).copy()
        f["gain"] = f[RAW] - f[method]
        a = f.groupby(["date", "station"]).gain.mean().unstack().reindex(pd.date_range(TEST, END))
        x = a - a.mean()
        common = x.mean(axis=1)
        phi = common.autocorr(1)
        rho = np.nanmean(np.corrcoef(x.fillna(0).T.to_numpy())[np.triu_indices(x.shape[1], 1)])
        sd = np.nanstd(x.to_numpy())
        site_sd = a.mean().std()
        n, k = a.shape
        hits = {7: 0, 14: 0, "t": 0}
        for _ in range(nsim):
            z = np.empty((n, k))
            c = np.empty(n)
            e = rng.standard_normal((n, k))
            c[0] = rng.standard_normal()
            e2 = np.empty((n, k))
            e2[0] = e[0]
            for t in range(1, n):
                c[t] = phi * c[t - 1] + np.sqrt(1 - phi ** 2) * rng.standard_normal()
                e2[t] = phi * e2[t - 1] + np.sqrt(1 - phi ** 2) * e[t]
            z = sd * (np.sqrt(max(rho, 0)) * c[:, None] + np.sqrt(1 - max(rho, 0)) * e2)
            z += rng.normal(0, site_sd, k)  # site effects; true population mean is 0
            z[np.isnan(a.to_numpy())] = np.nan
            frame = pd.DataFrame(z, index=a.index, columns=a.columns).stack().rename("g").reset_index()
            frame.columns = ["date", "station", "g"]
            for block in (7, 14):
                score.BLOCK = block
                _, lo, hi = score.interval(frame, "g", spatial=True)
                hits[block] += lo <= 0 <= hi
            per = frame.groupby("station").g.mean()
            se = per.std(ddof=1) / np.sqrt(len(per))
            hits["t"] += abs(per.mean()) <= 2.093 * se
        score.BLOCK = 7
        out.append(dict(var=var, method=method, lag1_autocorr=phi, mean_cross_site_corr=rho, sims=nsim,
                        coverage_block7=hits[7] / nsim, coverage_block14=hits[14] / nsim, coverage_site_t=hits["t"] / nsim))
    df = pd.DataFrame(out)
    df.to_csv(OUT / "coverage_sim.csv", index=False, float_format="%.3f")
    print("COVERAGE SIM\n", df.to_string(float_format=lambda x: f"{x:.3f}"))


def independence():
    st = obs[obs.source == "station"]
    rows = []
    for s in PANEL:
        y = truth(obs, s.id, "station", dates)
        for name in ["ERA5", "URMA", "URMA background", "RDPA"]:
            g = truth(grid, s.id, name, dates)
            if g.dropna(how="all").empty:
                continue
            for var in score.VARS:
                pair = pd.concat([g[var], y[var]], axis=1, keys=["g", "y"]).dropna()
                if len(pair) < 20:
                    continue
                d = (pair.g - pair.y).abs()
                rows.append(dict(station=s.id, name=s.name, source=name, var=var, days=len(pair), mae=d.mean(),
                                 within_0_2=(d <= 0.2).mean(), corr=pair.g.corr(pair.y)))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "independence.csv", index=False, float_format="%.3f")
    piv = df.pivot_table(index=["station", "name", "var"], columns="source", values=["mae", "within_0_2"])
    print("INDEPENDENCE\n", piv.to_string(float_format=lambda x: f"{x:.2f}"))


if __name__ == "__main__":
    what = sys.argv[1:]
    if "leak" in what:
        leakage()
    sc = scores_frame() if set(what) & {"subsets", "intervals", "sim"} else None
    if "subsets" in what:
        subsets(sc)
    if "intervals" in what:
        intervals(sc)
    if "sim" in what:
        coverage_sim(sc)
    if "indep" in what:
        independence()
