"""Hide-a-station cross-validation of "now" methods at Kitimat (research, one-off).

Inputs: obs.pkl (build_obs.py), Open-Meteo historical forecast JSON per station point.
Methods compared for each hidden station, each hour:
  current  : Kitimat Forest Ave's value (what the app shows today)
  nearest  : nearest other station that passes level-1 checks
  average  : plain mean of the other stations that pass level-1 checks
  fg       : first guess only (mean of 5 models at the point, Open-Meteo elevation-adjusted)
  blend    : first guess + optimal-interpolation of the other stations' QC-passed,
             offset-removed departures from their own first guess (weights from
             distance, elevation difference, freshness and track record)
  blend_off: blend plus the hidden station's own learned offset ("station offline" case)
Latency: 'real' = what an hourly job at minute 17 would have (Forest Ave current hour,
partner stations the previous hour, since they post 30 to 50 minutes after the hour);
'fresh' = every station's current hour (a run at about minute 52).
"""
import json, glob, math, sys, itertools
import numpy as np, pandas as pd

D = sys.argv[1]; W = sys.argv[2]
STN = {  # lat, lon, elev m, network
    "forest": (54.056434, -128.604077, 106, "ECCC"),
    "whitesail": (54.066909, -128.639131, 94, "BC-ENV AQ"),
    "riverlodge": (54.05389, -128.671436, 18, "BC-ENV AQ"),
    "industrial": (54.061, -128.688, 21, "BC-ENV AQ"),
    "haulrd": (54.029194, -128.70269, 11, "BC-ENV AQ"),
    "yachtclub": (54.0, -128.692, 2, "BC-ENV AQ"),
    "haisla": (53.973228, -128.650768, 5, "BC-ENV AQ"),
    "kitpark": (54.1696, -128.5759, 55, "BCWS"),
}
NAMES = list(STN)
LAG_REAL = {s: (0 if s == "forest" else 1) for s in NAMES}
LAG_FRESH = {s: 0 for s in NAMES}
MODELS = ["ecmwf_ifs", "gfs_seamless", "gem_seamless", "icon_seamless", "ukmo_seamless"]


def xy(s):
    la, lo, z, _ = STN[s]
    return (lo + 128.63) * 111.32 * math.cos(math.radians(54.05)), (la - 54.05) * 110.57, z


XYZ = {s: xy(s) for s in NAMES}


def dist(a, b):
    return math.hypot(XYZ[a][0] - XYZ[b][0], XYZ[a][1] - XYZ[b][1])


A = pd.read_pickle(f"{W}/obs.pkl")
IDX = A.index


def load_fg():
    fg = {}
    for s in NAMES:
        per = []
        for m in MODELS:
            fr = []
            for f in sorted(glob.glob(f"{D}/om/{s}_{m}_*.json")):
                h = json.load(open(f))["hourly"]
                fr.append(pd.DataFrame(h).assign(time=lambda x: pd.to_datetime(x.time)).set_index("time"))
            if fr:
                per.append(pd.concat(fr))
        cat = pd.concat(per, keys=range(len(per)), names=["m", "time"])
        g = cat.groupby(level="time")
        fg[s] = pd.DataFrame({
            "T": g["temperature_2m"].mean(), "Td": g["dew_point_2m"].mean(),
            "P": g["precipitation"].mean(),
            "Pwet": g["precipitation"].apply(lambda v: (v >= 0.2).mean()),
            "SF": g["snowfall"].mean(), "n": g["temperature_2m"].count(),
        }).reindex(IDX)
    return fg


def level1(O, FG, var, T=None):
    """MADIS-style level 1 and 2 single-station checks. Returns dict of fail masks."""
    f = {}
    lo, hi = (-45, 42) if var == "T" else (-50, 32)
    rep = O.notna()
    f["range"] = rep & ((O < lo) | (O > hi))
    Ov = O.where(~f["range"])
    if var == "Td" and T is not None:
        f["internal"] = rep & (Ov > T + 0.5)
    else:
        f["internal"] = rep & False
    f["step"] = rep & ((Ov - Ov.shift(1)).abs() > 8)
    rng = Ov.rolling(6, min_periods=6).max() - Ov.rolling(6, min_periods=6).min()
    fgr = FG.rolling(6, min_periods=6).max() - FG.rolling(6, min_periods=6).min()
    f["stuck"] = rep & (rng < 0.01) & (fgr > 1.5)
    return f


def oi_weights(stns, target, L, H, eps2):
    """Correlation matrix among stns and vector to target."""
    n = len(stns)
    R = np.empty((n, n))
    for i, a in enumerate(stns):
        for j, b in enumerate(stns):
            R[i, j] = math.exp(-(dist(a, b) / L) ** 2 - ((XYZ[a][2] - XYZ[b][2]) / H) ** 2)
    k = np.array([math.exp(-(dist(target, b) / L) ** 2 - ((XYZ[target][2] - XYZ[b][2]) / H) ** 2) for b in stns])
    return R, k


def oi(Y, E2, R, k):
    """Batched OI increment. Y, E2: (N, n) with NaN where unavailable."""
    avail = ~np.isnan(Y)
    e2 = np.where(avail, E2, 1e9)
    M = R[None, :, :] + e2[:, :, None] * np.eye(R.shape[0])[None]
    w = np.linalg.solve(M, np.broadcast_to(k, Y.shape)[..., None])[..., 0]
    inc = np.nansum(np.where(avail, w * np.nan_to_num(Y), 0.0), axis=1)
    return np.where(avail.any(axis=1), inc, np.nan), w


def block(idx):
    return ((idx.hour - 8) % 24) // 6  # local standard time 6-hour blocks


def roll_offset(d):
    """Learned steady offset: trailing 30-day mean per 6-hour local block, past data only."""
    out = pd.Series(np.nan, index=d.index)
    b = block(d.index)
    for k in range(4):
        s = d[b == k].dropna()
        if len(s) == 0:
            continue
        m = s.rolling("30D", min_periods=40).mean().shift(1)
        out.loc[m.index] = m
    return out.reindex(d.index).ffill(limit=6).fillna(0.0)


def network(var, members, lag, fg, L=25, H=150, eps2=0.25, qc=True, buddy=True, offmode="net"):
    """QC + offsets + track record for a set of stations (the hidden one excluded).
    Returns departures Y (already lagged), error variances E2, flags and stats."""
    O = pd.DataFrame({s: A[(s, var)] for s in members})
    Traw = pd.DataFrame({s: A[(s, "T")] for s in members})
    FG = pd.DataFrame({s: fg[s][var] for s in members})
    stats = {}
    ok = pd.DataFrame(True, index=IDX, columns=members)
    fails = {}
    for s in members:
        f = level1(O[s], FG[s], var, Traw[s] if var == "Td" else None)
        fails[s] = f
        bad = f["range"] | f["internal"] | f["step"] | f["stuck"]
        ok[s] = O[s].notna() & ~bad
    inn = (O - FG).where(ok)
    # network-relative offsets
    med_others = pd.DataFrame({s: inn.drop(columns=s).median(axis=1) for s in members})
    off = pd.DataFrame({s: roll_offset(inn[s] - med_others[s]) for s in members})
    if offmode == "none":
        off = off * 0.0
    y = inn - off
    # buddy check (leave one out OI among the members, same hour)
    buddy_fail = pd.DataFrame(False, index=IDX, columns=members)
    resid = pd.DataFrame(np.nan, index=IDX, columns=members)
    if buddy and len(members) > 1:
        for s in members:
            others = [o for o in members if o != s]
            R, k = oi_weights(others, s, L, H, eps2)
            inc, _ = oi(y[others].to_numpy(), np.full((len(IDX), len(others)), eps2), R, k)
            r = y[s] - inc
            resid[s] = r
            sd = r.rolling("30D", min_periods=200).std().shift(1).fillna(1.5).clip(lower=0.5)
            buddy_fail[s] = ok[s] & (r.abs() > np.maximum(3 * sd, 3.0))
    ok2 = ok & ~buddy_fail
    # MADIS level 2 statistical check: reject a station after it failed 75% of its
    # reported hours in the previous 7 days, until that falls below 25%.
    rejected = pd.DataFrame(False, index=IDX, columns=members)
    for s in members:
        rep = O[s].notna()
        anyfail = rep & ~ok2[s]
        frac = (anyfail.astype(float).rolling(168, min_periods=24).sum() /
                rep.astype(float).rolling(168, min_periods=24).sum()).shift(1).to_numpy()
        st = False; out = np.zeros(len(frac), bool)
        for i, v in enumerate(frac):
            if not np.isnan(v):
                if not st and v >= 0.75: st = True
                elif st and v < 0.25: st = False
            out[i] = st
        rejected[s] = out
    use = ok2 & ~rejected
    # track record: trailing 30-day mean squared buddy residual
    tr = (resid.where(use) ** 2).rolling("30D", min_periods=100).mean().shift(1)
    med = tr.median(axis=1)
    scale = tr.div(med, axis=0).clip(0.5, 4).fillna(1.0)
    for s in members:
        rep = O[s].notna().sum()
        stats[s] = dict(reported=int(rep),
                        **{k: int(v.sum()) for k, v in fails[s].items()},
                        buddy=int(buddy_fail[s].sum()), rejected_h=int((rejected[s] & O[s].notna()).sum()),
                        usable=int(use[s].sum()))
    Y = pd.DataFrame({s: y[s].where(use[s]).shift(lag[s]) for s in members})
    SC = pd.DataFrame({s: scale[s].shift(lag[s]) for s in members})
    Oraw = pd.DataFrame({s: O[s].where(ok[s]).shift(lag[s]) for s in members})  # level-1 ok only
    return dict(Y=Y, SC=SC, Oraw=Oraw, off=off, stats=stats, ok=ok, use=use)


def truth_ok(var, s, fg):
    O = A[(s, var)]
    f = level1(O, fg[s][var], var, A[(s, "T")] if var == "Td" else None)
    bad = f["range"] | f["internal"] | f["step"] | f["stuck"]
    return O.where(O.notna() & ~bad)


def prepare(var, lagname, fg, stations=None, offmode="net"):
    lag = LAG_REAL if lagname == "real" else LAG_FRESH
    stations = stations or [s for s in NAMES if A[(s, var)].notna().sum() > 1000]
    full = network(var, stations, lag, fg, offmode="net")
    prep = {"_full": full, "_lag": lag, "_stations": stations}
    for t in stations:
        members = [s for s in stations if s != t]
        net = network(var, members, lag, fg, offmode=offmode)
        Oraw = net["Oraw"]
        order = sorted(members, key=lambda s: dist(t, s))
        nearest = pd.Series(np.nan, index=IDX)
        for s in reversed(order):
            nearest = Oraw[s].where(Oraw[s].notna(), nearest)
        prep[t] = dict(net=net, members=members, own=full["off"][t], truth=truth_ok(var, t, fg),
                       current=Oraw["forest"] if "forest" in members else pd.Series(np.nan, index=IDX),
                       nearest=nearest, average=Oraw.mean(axis=1), fgt=fg[t][var])
    return prep


def run(prep, L, H, eps2, kappa):
    lag = prep["_lag"]; res = {}
    for t in prep["_stations"]:
        p = prep[t]; members = p["members"]; net = p["net"]
        R, k = oi_weights(members, t, L, H, eps2)
        E2 = (eps2 * net["SC"] * (1 + kappa * np.array([lag[s] for s in members]))).to_numpy()
        inc, _ = oi(net["Y"].to_numpy(), E2, R, k)
        blend = p["fgt"] + pd.Series(inc, index=IDX).fillna(0.0)
        res[t] = pd.DataFrame({"truth": p["truth"], "current": p["current"], "nearest": p["nearest"],
                               "average": p["average"], "fg": p["fgt"],
                               "blend": blend.where(p["fgt"].notna()),
                               "blend_off": (blend + p["own"]).where(p["fgt"].notna()),
                               "n_used": net["Y"].notna().sum(axis=1)})
    return res


def score(res, methods=("current", "nearest", "average", "fg", "blend", "blend_off"), common=True,
          period=None, by=None):
    rows = []
    for t, df in res.items():
        d = df if period is None else df.loc[period[0]:period[1]]
        ms = [m for m in methods if d[m].notna().any()]
        mask = d["truth"].notna() & d[[m for m in ms]].notna().all(axis=1) if common else d["truth"].notna()
        d = d[mask]
        e = {m: (d[m] - d["truth"]) for m in ms}
        g = pd.Series("all", index=d.index) if by is None else by(d.index)
        for key, idx in d.groupby(g).groups.items():
            row = dict(station=t, group=key, n=len(idx))
            for m in ms:
                row[m] = e[m].loc[idx].abs().mean()
                row[m + "_w2"] = (e[m].loc[idx].abs() <= 2).mean()
            rows.append(row)
    return pd.DataFrame(rows)


def season(idx):
    return pd.Index(np.select([idx.month.isin([12, 1, 2]), idx.month.isin([3, 4, 5]), idx.month.isin([6, 7, 8])],
                              ["winter", "spring", "summer"], "fall"))


def tod(idx):
    h = (idx.hour - 8) % 24
    return pd.Index(np.select([h < 6, h < 12, h < 18], ["night 00-06", "morning 06-12", "afternoon 12-18"], "evening 18-24"))


if __name__ == "__main__":
    mode = sys.argv[3]
    fg = load_fg()
    pd.to_pickle(fg, f"{W}/fg.pkl")
    if mode == "tune":
        out = []
        preps = {om: prepare("T", "real", fg, offmode=om) for om in ("net", "none")}
        for om, L, H, e2, kap in itertools.product(("net", "none"), [3, 6, 12, 25, 50, 100], [50, 150, 500], [0.02, 0.05, 0.15, 0.4, 1.0], [0, 1]):
            res = run(preps[om], L, H, e2, kap)
            sc = score(res, methods=("fg", "blend"), period=("2023-01-01", "2023-12-31"))
            out.append(dict(off=om, L=L, H=H, eps2=e2, kappa=kap, blend=(sc.blend * sc.n).sum() / sc.n.sum()))
            print(out[-1], flush=True)
        pd.DataFrame(out).to_csv(f"{W}/tune_T.csv", index=False)
