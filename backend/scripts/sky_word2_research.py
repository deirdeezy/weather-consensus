"""Research behind rule S2 (backend/scripts/sky_word2.py): every table in
docs/research/sky_word2/REPORT.md comes from this file.

    python backend/scripts/sky_word2_research.py --data <folder with the four csv files> --out docs/research/sky_word2

No network. numpy and pandas only. Every test is walk-forward: a block of target days starting at
day s uses, at lead L, only days up to s - L - 1. Intervals: 95%, whole ISO weeks resampled
(every place in a week moves together), 10,000 draws, seed 0.

The "dry" days here are a stand-in: the gauge files were not in the hand-out, so a day counts as dry
when the Terrace airport observer reported precipitation in at most one hour between 06 and 20 PST.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sky_word2 as sw  # noqa: E402

BOOT_N, SEED = 10000, 0
TERM_DEFAULT = (0.0, 25.0, 70.0, 100.0, 100.0, 75.0, 100.0)     # wxc/sky.py values (fog as steady)
TERM_NAMES = ("Clear", "Mainly Clear", "Mostly Cloudy", "Cloudy", "steady rain or snow", "showers only", "fog only")
CAL_EDGES = (0, 2.5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 97.5, 100.001)
TERRACE_AIRPORT, TERRACE_PLACE = "1068134", "terrace"


# ----------------------------------------------------------------------------- scoring
def week_boot(diff, day_idx, epoch, n=BOOT_N, seed=SEED):
    dates = [epoch + dt.timedelta(days=int(i)) for i in day_idx]
    keys = [f"{d.isocalendar()[0]}-{d.isocalendar()[1]}" for d in dates]
    u = {k: i for i, k in enumerate(dict.fromkeys(keys))}
    codes = np.array([u[k] for k in keys])
    diff = np.asarray(diff, float)
    sums, cnts = np.bincount(codes, weights=diff), np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n, len(sums)))
    stat = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(np.percentile(stat, 2.5)), float(np.percentile(stat, 97.5)), len(sums)


def score(words, live, W, mask, L, epoch):
    """One lead (0-based): the hidden test's four checks, new word against live word."""
    ok = np.broadcast_to(mask, W.shape) & (W >= 0) & (live[:, L] >= 0) & (words[:, L] >= 0)
    pi, di = np.nonzero(ok)
    w, l, t = words[:, L][ok], live[:, L][ok], W[ok]
    if len(t) == 0:
        return {"n": 0}
    hw, hl = (w == t).astype(float), (l == t).astype(float)
    lo, hi, weeks = week_boot(hw - hl, di, epoch)
    place = [round(100 * float(hw[pi == p].mean() - hl[pi == p].mean()), 1) if (pi == p).any() else None
             for p in range(W.shape[0])]
    def bp(x):
        s = x == 2
        return (round(100 * float((t[s] == 2).mean()), 1) if s.any() else None, int(s.sum()))
    sev = lambda x: round(100 * float((np.abs(x - t) >= 2).mean()), 1)
    out = {"n": int(len(t)), "weeks": weeks, "live": round(100 * hl.mean(), 1), "new": round(100 * hw.mean(), 1),
           "gain": round(100 * (hw - hl).mean(), 1), "lo": round(100 * lo, 1), "hi": round(100 * hi, 1),
           "place": place, "breaks_live": bp(l), "breaks_new": bp(w), "severe_live": sev(l), "severe_new": sev(w),
           "severe_live_n": int((np.abs(l - t) >= 2).sum()), "severe_new_n": int((np.abs(w - t) >= 2).sum()),
           "changed": int((w != l).sum())}
    pl = [x for x in place if x is not None]
    out["pass"] = {"interval": out["lo"] > 0, "place": min(pl) >= -2.0,
                   "breaks": (out["breaks_new"][0] or 0) >= (out["breaks_live"][0] or 0),
                   "severe": out["severe_new_n"] <= out["severe_live_n"]}
    out["all_pass"] = all(out["pass"].values())
    return out


# ----------------------------------------------------------------------------- airports
def dry_proxy(prep) -> np.ndarray:
    """[d] True when the Terrace airport observer reported precipitation (steady or showers) in at most
    one hour of 06 to 20 PST; False otherwise or without airport rows that day."""
    air = prep["air"]
    s = air["stations"].index(TERRACE_AIRPORT)
    base = prep["base"]
    cat = air["rawcat"][s][base]                          # [d, 24] every hourly report
    has = (air["AMany"][s][base]).any(1)
    wet = ((cat == 4) | (cat == 5)).sum(1)
    return has & (wet <= 1)


def attach_air_extras(prep, airport_cloud):
    """Every hourly report's category (not only the sky-usable ones) and where the file has rows."""
    air = prep["air"]
    ac = airport_cloud
    st = ac["station"].map(lambda k: str(int(k)) if not isinstance(k, str) else k)
    si = st.map({s: i for i, s in enumerate(air["stations"])}).to_numpy(float)
    ah = sw._hours(ac["hour_utc"], prep["epoch"])
    ok = ~np.isnan(si) & (ah >= 0) & (ah < prep["H"])
    raw = np.full((len(air["stations"]), prep["H"]), -1)
    anyrow = np.zeros((len(air["stations"]), prep["H"]), bool)
    cc = ac["report"].map(sw.term_category).to_numpy()
    raw[si[ok].astype(int), ah[ok]] = np.maximum(raw[si[ok].astype(int), ah[ok]], cc[ok])
    anyrow[si[ok].astype(int), ah[ok]] = True
    air["rawcat"], air["AMany"] = raw, anyrow


def airport_days(prep, s, cutoff=None):
    """Per PST day at station index s: counts of each term over the daylit synoptic hours [d, 7]."""
    air = prep["air"]
    base = prep["base"]
    syn = (base % 24) % 3 == 0
    cat = np.where(air["lit"][s][base] & syn, air["cat"][s][base], -1)
    return np.stack([(cat == k).sum(1) for k in range(7)], 1).astype(float)


def fit_terms(prep, cutoff, min_days=120):
    """Observer term -> satellite cloud scale from Terrace days up to `cutoff`: least squares of the
    GOES-18 day cloud at Terrace on the day's share of each term over the daylit synoptic hours
    (2 or more reports); sky terms kept in order, all within 0 to 100."""
    air = prep["air"]
    s = air["stations"].index(TERRACE_AIRPORT)
    p = prep["places"].index(TERRACE_PLACE)
    F = airport_days(prep, s)[:cutoff + 1]
    n = F.sum(1)
    y = prep["T"][p, :cutoff + 1]
    ok = (n >= 2) & ~np.isnan(y)
    v = np.array(TERM_DEFAULT)
    if ok.sum() < min_days:
        return v, int(ok.sum())
    X = F[ok] / n[ok][:, None]
    seen = X.sum(0) > 0
    sol, *_ = np.linalg.lstsq(X[:, seen], y[ok], rcond=None)
    v[seen] = sol
    v = np.clip(v, 0, 100)
    v[:4] = np.maximum.accumulate(v[:4])
    return v, int(ok.sum())


def observer_day(prep, s, v):
    """Mapped observer day cloud, sun seen and word [d] at station index s (2 or more daylit synoptic reports)."""
    F = airport_days(prep, s)
    n = F.sum(1)
    with np.errstate(all="ignore"):
        cloud = np.where(n >= 2, (F @ v) / np.maximum(n, 1), np.nan)
    sun = F[:, :3].sum(1) > 0
    word = np.where(np.isnan(cloud), -1, np.where(cloud < 30, 0, np.where(cloud <= 70, 1, np.where(sun, 2, 3))))
    return cloud, sun, word


def _pav(y, w):
    vals, wts, size = [], [], []
    for yi, wi in zip(y, w):
        vals.append(yi); wts.append(wi); size.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            tw = wts[-2] + wts[-1]
            vals[-2] = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / tw
            wts[-2] = tw; size[-2] += size[-1]
            vals.pop(); wts.pop(); size.pop()
    return np.repeat(vals, size)


def usable_stations(prep, cutoff, skip=()):
    air = prep["air"]
    hmax = min((cutoff + 1) * 24 + sw.PST_H, prep["H"])
    sky_n = ((air["cat"][:, :hmax] >= 0) & (air["cat"][:, :hmax] <= 3)).sum(1)
    return [i for i, s in enumerate(air["stations"]) if s not in skip and sky_n[i] >= 100]


def fit_airports(prep, L, cutoff, skip=(), months=None, min_rows=300):
    """Per-model calibration curves (mean mapped observer cloud in bins of the model's hourly cloud,
    made non-decreasing) and day-level skill weights at lead L (0-based) from airport daylit synoptic
    hours of PST days up to `cutoff`. months: only those calendar months (season test)."""
    J = len(sw.POOL)
    edges = np.array(CAL_EDGES, float)
    nb = len(edges) - 1
    air = prep["air"]
    v, _ = fit_terms(prep, cutoff)
    out = {"terms": v, "x": [None] * J, "y": [None] * J, "w": np.full(J, np.nan), "rows": np.zeros(J, int),
           "bins": np.full((J, nb), np.nan)}
    keep = usable_stations(prep, cutoff, skip)
    hmax = min((cutoff + 1) * 24 + sw.PST_H, prep["H"])
    hh = np.arange(hmax)
    cat = air["cat"][keep][:, :hmax]
    ok = (cat >= 0) & air["lit"][keep][:, :hmax] & (hh % 3 == 0)[None]
    if months is not None:
        mon = (np.datetime64(prep["epoch"]) + ((hh - sw.PST_H) // 24).astype("timedelta64[D]")).astype("datetime64[M]").astype(int) % 12 + 1
        ok = ok & np.isin(mon, months)[None]
    si, hi = np.nonzero(ok)
    if len(si) == 0:
        return out
    y = v[cat[si, hi]]
    day = (hi - sw.PST_H) // 24
    AM = air["AM"][keep][:, L]
    _, inv = np.unique(si.astype(np.int64) * (prep["n_days"] + 5) + day, return_inverse=True)
    nd = inv.max() + 1
    ysum, ycnt = np.bincount(inv, weights=y, minlength=nd), np.bincount(inv, minlength=nd)
    G = np.full((J, len(y)), np.nan)
    for j in range(J):
        c = AM[si, j, hi]
        m = ~np.isnan(c)
        out["rows"][j] = int(m.sum())
        if m.sum() < min_rows:
            continue
        cj = np.clip(c[m], 0, 100)
        b = np.clip(np.searchsorted(edges, cj, side="right") - 1, 0, nb - 1)
        swt = np.bincount(b, minlength=nb).astype(float)
        sx = np.bincount(b, weights=cj, minlength=nb)
        sy = np.bincount(b, weights=y[m], minlength=nb)
        has = swt > 0
        xs, ys = sx[has] / swt[has], _pav(sy[has] / swt[has], swt[has])
        out["x"][j], out["y"][j] = xs, ys
        out["bins"][j, has] = sy[has] / swt[has]
        G[j, m] = np.interp(cj, xs, ys)
    full = ycnt >= 2
    ybar = ysum / np.maximum(ycnt, 1)
    gd = np.full((J, nd), np.nan)
    for j in range(J):
        m = ~np.isnan(G[j])
        if m.any():
            s_ = np.bincount(inv[m], weights=G[j, m], minlength=nd)
            n_ = np.bincount(inv[m], minlength=nd)
            gd[j] = np.where((n_ == ycnt) & full, s_ / np.maximum(n_, 1), np.nan)
    cnt = (~np.isnan(gd)).sum(0)
    ref = np.where(cnt > 0, np.nansum(gd, 0) / np.maximum(cnt, 1), np.nan)
    out["rmse"] = np.full(J, np.nan)
    for j in range(J):
        m = ~np.isnan(gd[j]) & ~np.isnan(ref)
        if m.sum() >= 60:
            out["w"][j] = np.mean((ref[m] - ybar[m]) ** 2) / max(np.mean((gd[j, m] - ybar[m]) ** 2), 1e-6)
            out["rmse"][j] = np.sqrt(np.mean((gd[j, m] - ybar[m]) ** 2))
    return out


def calibrated_index(prep, L, fit, power=0.0, min_models=4):
    """z[p, d]: (skill-weighted, weight = w^power) mean over models of the daylit mean of the calibrated hourly cloud."""
    A, base, lit = prep["A"], prep["base"], prep["lit"]
    P, D, J = len(prep["places"]), prep["n_days"], len(sw.POOL)
    G = np.full((P, J, D), np.nan)
    w = np.zeros(J)
    for j in range(J):
        if fit["x"][j] is None:
            continue
        X = A[:, L, j]
        Y = np.where(np.isnan(X), np.nan, np.interp(np.clip(np.nan_to_num(X), 0, 100), fit["x"][j], fit["y"][j]))
        for p in range(P):
            G[p, j] = sw.daylit_mean(Y[p], base, lit[p])
        w[j] = 1.0 if power == 0 or np.isnan(fit["w"][j]) else fit["w"][j] ** power
    pres = ~np.isnan(G)
    ws = (pres * w[None, :, None]).sum(1)
    n = (pres & (w[None, :, None] > 0)).sum(1)
    z = (np.where(pres, G, 0.0) * w[None, :, None]).sum(1) / np.maximum(ws, 1e-12)
    return np.where(n >= min_models, z, np.nan)


def auc(x, y):
    ok = ~np.isnan(x)
    x, y = x[ok], y[ok]
    o = np.argsort(x, kind="stable")
    xs = x[o]
    ranks = np.empty(len(x))
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[i]:
            j += 1
        ranks[o[i:j + 1]] = (i + j + 2) / 2
        i = j + 1
    n1 = y.sum(); n0 = len(y) - n1
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# ----------------------------------------------------------------------------- variants of the rule
def walk(prep, live, cfg, feat_fn=None, extra_rows=None, row_weight=None, cols=None, leads=(0, 1, 2)):
    """The rule's walk-forward loop with hooks for the variants. feat_fn(L, cutoff) -> X [p, d, k];
    extra_rows(L, cutoff) -> (X, y) added to the training rows; cols: feature columns kept."""
    cfg = {**sw.CFG, **cfg}
    P, D = len(prep["places"]), prep["n_days"]
    words = live["words"].copy()
    W = prep["W"]
    for L in leads:
        X0 = sw.features(prep, live, L)
        for s0 in range(cfg["offset"] - cfg["block"] if cfg["offset"] else 0, D, cfg["block"]):
            s, e = max(s0, 0), min(D, s0 + cfg["block"])
            cutoff = s - (L + 1) - 1
            if cutoff < 0:
                continue
            X = X0 if feat_fn is None else feat_fn(L, cutoff, X0)
            if cols is not None:
                X = X[..., cols]
            Xc, wc = X[:, :cutoff + 1], W[:, :cutoff + 1]
            ok = ~np.isnan(Xc).any(-1) & (wc >= 0)
            if ok.sum() < cfg["min_rows"] or len(np.unique(wc[ok])) < 4:
                continue
            Xt, yt = Xc[ok], wc[ok]
            rw = None if row_weight is None else row_weight[:, :cutoff + 1][ok]
            if extra_rows is not None:
                Xe, ye = extra_rows(L, cutoff)
                if cols is not None:
                    Xe = Xe[..., cols]
                Xt, yt = np.concatenate([Xt, Xe]), np.concatenate([yt, ye])
            model = sw.fit_chances(Xt, yt, cfg["l2"], sw=rw)
            words[:, L, s:e] = sw.choose(sw.chances(model, X[:, s:e]), live["words"][:, L, s:e], cfg["lam"],
                                         cfg["delta"], cfg["same_side"])
    return words


def cut_words(prep, live, sigma=3.0, block=7, min_rows=1000):
    """Three fitted cut-offs on the live index (sunny < t1 <= partly < t2 <= breaks < t3 <= cloudy),
    the most exact words on past rows (count smoothed over sigma cloud points), walk-forward."""
    grid = np.arange(0.0, 101.0, 1.0)
    P, D = len(prep["places"]), prep["n_days"]
    W = prep["W"]
    words = live["words"].copy()
    for L in range(3):
        z = live["cloud"][:, L]
        for s in range(0, D, block):
            cutoff = s - (L + 1) - 1
            if cutoff < 0:
                continue
            zc, wc = z[:, :cutoff + 1], W[:, :cutoff + 1]
            ok = ~np.isnan(zc) & (wc >= 0)
            if ok.sum() < min_rows:
                continue
            below = np.stack([(1.0 / (1.0 + np.exp(-(grid[None, :] - zc[ok][wc[ok] == c][:, None]) / (sigma * 0.5513)))).sum(0)
                              for c in range(4)])
            a = [below[m - 1] - below[m] for m in (1, 2, 3)]
            f1 = np.maximum.accumulate(a[0]); i1 = np.array([int(np.argmax(a[0][:g + 1])) for g in range(len(grid))])
            a2 = f1 + a[1]
            f2 = np.maximum.accumulate(a2); i2 = np.array([int(np.argmax(a2[:g + 1])) for g in range(len(grid))])
            g3 = int(np.argmax(f2 + a[2])); g2 = i2[g3]; g1 = i1[g2]
            t1, t2, t3 = grid[g1], grid[g2], grid[g3]
            e = min(D, s + block)
            zz = z[:, s:e]
            new = np.where(zz < t1, 0, np.where(zz < t2, 1, np.where(zz < t3, 2, 3)))
            words[:, L, s:e] = np.where(np.isnan(zz), words[:, L, s:e], new)
    return words



# ----------------------------------------------------------------------------- tables
PLACE_NAMES = {"kitimat": "Kitimat", "terrace": "Terrace", "mk-bay-marina": "MK Bay Marina", "lakelse-lake": "Lakelse Lake"}
MODEL_NAMES = {"ecmwf_ifs": "ECMWF IFS", "ecmwf_aifs025_single": "ECMWF AIFS", "gfs_seamless": "NOAA GFS", "gem_seamless": "ECCC GEM",
               "icon_seamless": "DWD ICON", "ukmo_seamless": "UK Met Office", "jma_seamless": "JMA", "meteofrance_seamless": "Météo-France"}
CHECKS = (("interval", "interval"), ("place", "place"), ("breaks", "breaks"), ("severe", "bad misses"))


def _verdict(s):
    return "pass" if s["all_pass"] else "fail: " + ", ".join(lab for k, lab in CHECKS if not s["pass"][k])


def _line(label, s):
    if not s.get("n"):
        return f"| {label} | 0 | | | | | | | | |"
    pl = min(x for x in s["place"] if x is not None)
    f1 = lambda b: "none said" if b[0] is None else f"{b[0]:.1f}% of {b[1]}"
    return (f"| {label} | {s['n']:,} | {s['live']:.1f}% | {s['new']:.1f}% | {s['gain']:+.1f} ({s['lo']:+.1f} to {s['hi']:+.1f}) | {pl:+.1f} | "
            f"{f1(s['breaks_live'])} | {f1(s['breaks_new'])} | {s['severe_live_n']} to {s['severe_new_n']} | {_verdict(s)} |")


HEAD = ("| {0} | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | "
        "Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |\n|---|---:|---:|---:|---|---:|---|---|---|---|")


def render(R: dict) -> dict:
    """Markdown blocks by name, from results.json only."""
    B = {}
    places = R["places"]
    # E0
    L = ["| Place | Rows (place, day, lead) | Older shipped word, rebuilt | Live word, rebuilt | Repo's own figures (shipped, live) |", "|---|---:|---:|---:|---|"]
    for k, v in R["E0_live_check_2025"].items():
        L.append(f"| {PLACE_NAMES.get(k, 'All four')} | {v['rows']:,} | {v['shipped']:.1f}% | {v['live']:.1f}% | {v['repo'][1]:.1f}%, {v['repo'][2]:.1f}% |")
    B["E0"] = "\n".join(L)
    # E6 main
    e6 = R["E6_frozen_rule"]
    def block(keys, leads=(0, 1, 2), first="Days scored"):
        out = [HEAD.format(first)]
        for k in keys:
            for Li in leads:
                out.append(_line(f"{k}, day {Li + 1}", e6[k][Li]))
        return "\n".join(out)
    B["E6_main"] = block(["Jan 2025-Apr 2026 dry", "Jan 2025-Apr 2026 all"])
    B["E6_parts"] = block(["2025 dry", "May 1-Dec 3 2025 dry", "Jan-Apr 2026 dry (confirmation)", "Jan-Apr 2026 all (confirmation)"], leads=(0,))
    B["E6_proxy"] = block([k for k in e6 if "proxy with" in k], leads=(0,))
    B["E6_day23"] = block(["2025 dry", "Jan-Apr 2026 dry (confirmation)", "Jan 2025-Apr 2026 dry"], leads=(1, 2))
    s = e6["Jan 2025-Apr 2026 dry"][0]; s2 = e6["Jan 2025-Apr 2026 all"][0]
    L = ["| Place | Dry days, gain in points | All days, gain in points |", "|---|---:|---:|"]
    for i, p in enumerate(places):
        L.append(f"| {PLACE_NAMES[p]} | {s['place'][i]:+.1f} | {s2['place'][i]:+.1f} |")
    B["E6_places"] = "\n".join(L)
    L = [HEAD.format("Quarter (dry days, day 1)")]
    for q, v in R["E6_by_quarter"].items():
        L.append(_line(q, v["dry"][0]))
    B["E6_quarters"] = "\n".join(L)
    ch = R["E6_changes"]
    L = ["| Change on day 1 | Dry days changed | Right before | Right after | Two or more steps wrong, before | After | All days changed | Right before | Right after |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    names = {"partly->sunny": "Partly cloudy to Sunny", "sunny->partly": "Sunny to Partly cloudy", "breaks->cloudy": "Cloudy with sunny breaks to Cloudy",
             "cloudy->breaks": "Cloudy to Cloudy with sunny breaks"}
    for k, lab in names.items():
        d, a = ch[f"lead1 dry {k}"], ch[f"lead1 all {k}"]
        L.append(f"| {lab} | {d['changes']} | {d['right_before']} | {d['right_after']} | {d['bad_before']} | {d['bad_after']} | {a['changes']} | {a['right_before']} | {a['right_after']} |")
    B["E6_changes"] = "\n".join(L)
    def conf(M):
        w = ("Sunny", "Partly cloudy", "Cloudy with sunny breaks", "Cloudy")
        out = ["| Said (rows), seen (columns) | Sunny | Partly cloudy | Breaks | Cloudy |", "|---|---:|---:|---:|---:|"]
        for i in range(4):
            out.append(f"| {w[i]} | " + " | ".join(str(x) for x in M[i]) + " |")
        return "\n".join(out)
    B["E6_conf_live"] = conf(ch["lead1 dry confusion live (rows said, cols seen)"])
    B["E6_conf_new"] = conf(ch["lead1 dry confusion new"])
    # E3 ladder
    e3 = R["E3_ladder_2025"]
    L = [HEAD.format("Method (2025, dry days)")]
    for k, v in e3.items():
        for Li in range(3):
            L.append(_line(f"{k}, day {Li + 1}", v["2025 dry"][Li]))
    B["E3_dry"] = "\n".join(L)
    L = [HEAD.format("Method (2025, dry days, day 1)")]
    for k, v in e3.items():
        L.append(_line(k, v["2025 dry"][0]))
    B["E3_dry_day1"] = "\n".join(L)
    L = [HEAD.format("Method (2025, every day, day 1)")]
    for k, v in e3.items():
        L.append(_line(k, v["2025 all"][0]))
    B["E3_all_day1"] = "\n".join(L)
    # E1
    e1 = R["E1_terms"]
    L = ["| Observer report | Reports in the fit | Cloud % in wxc/sky.py | Fitted to the satellite (95% interval) |", "|---|---:|---:|---|"]
    for k, v in e1["terms"].items():
        L.append(f"| {k} | {v['reports']} | {v['default']:.0f} | {v['fitted']:.1f} ({v['lo']:.1f} to {v['hi']:.1f}) |")
    B["E1_terms"] = "\n".join(L)
    L = ["| Mapping | Days | Day cloud miss, RMSE (points) | Bias | Three classes agree | Four words agree | Four words agree, dry days |", "|---|---:|---:|---:|---:|---:|---|"]
    for k, lab in (("default_all", "wxc/sky.py values, all days"), ("fitted_in_sample", "Fitted values, same days (in sample)"),
                   ("default_second_half", "wxc/sky.py values, second half only"), ("fitted_first_half_scored_second", "Fitted on the first half, scored on the second")):
        v = e1[k]
        dry = f"{v['dry_word4_agree']:.1f}% of {v['dry_days']}" if "dry_days" in v else ""
        L.append(f"| {lab} | {v['days']} | {v['rmse']:.1f} | {v['bias']:+.1f} | {v['class3_agree']:.1f}% | {v['word4_agree']:.1f}% | {dry} |")
    B["E1_agree"] = "\n".join(L)
    B["E1_conf"] = conf(e1["fitted_in_sample"]["confusion_rows_observer_cols_satellite"]).replace("Said (rows), seen (columns)", "Observer (rows), satellite (columns)")
    # E2 curves
    e2 = R["E2_airport_calibration"]
    bins = e2["bins"]
    pick = [0, 2, 5, 8, 11]
    for key, nm in (("lead1_all", "E2_curve_l1"), ("lead3_all", "E2_curve_l3"), ("lead1_May-Oct", "E2_curve_l1_warm"), ("lead1_Nov-Apr", "E2_curve_l1_cold")):
        L = ["| Model | Airport hours | " + " | ".join(f"Model says {bins[i]}%" for i in pick) + " | Day miss, RMSE (points) | Skill against the plain mean |",
             "|---|---:|" + "---:|" * (len(pick) + 2)]
        for m, v in e2["curves"][key].items():
            L.append(f"| {MODEL_NAMES[m]} | {v['hours']:,} | " + " | ".join("" if v["obs_by_bin"][i] is None else f"{v['obs_by_bin'][i]:.0f}" for i in pick)
                     + f" | {v['day_rmse']} | {v['skill_vs_mean']} |")
        B[nm] = "\n".join(L)
    ho = e2["curves"]["lead1_station_halves_obs_at_0_50_100"]
    ks = list(ho)
    L = ["| Model | Observed cloud when the model says 0, 50, 100%: airports " + ks[0].replace("fit_", "").replace("+", ", ") + " | Airports " + ks[1].replace("fit_", "").replace("+", ", ") + " |", "|---|---|---|"]
    for m in ho[ks[0]]:
        L.append(f"| {MODEL_NAMES[m]} | " + ", ".join(f"{x:.0f}" for x in ho[ks[0]][m]) + " | " + ", ".join(f"{x:.0f}" for x in ho[ks[1]][m]) + " |")
    B["E2_halves"] = "\n".join(L)
    L = ["| Day | Cloud number | Days | Sunny against the rest | Over 70% against not | Cloudy against the rest | Correlation with the satellite day cloud |", "|---|---|---:|---:|---:|---:|---:|"]
    for Li in (1, 2, 3):
        for k, v in e2["auc"][f"lead{Li}"].items():
            if "power 6" in k:
                continue
            x = v["dry"]
            L.append(f"| {Li} | {k} | {x['n']} | {x['sunny_vs_rest']:.3f} | {x['over70_vs_not']:.3f} | {x['cloudy_vs_rest']:.3f} | {x['corr']:.3f} |")
    B["E2_auc"] = "\n".join(L)
    # E4
    L = ["| Day | Satellite history used for the fit | Fit rows | Test rows | Log loss (lower is better) | Gain on every test day, points | Gain on dry test days, points |", "|---|---|---:|---:|---:|---|---|"]
    for Lk, v in R["E4_learning_curve"].items():
        for tn, x in v.items():
            L.append(f"| {Lk[-1]} | {tn} | {x['train_rows']:,} | {x['test_rows']} | {x['log_loss']:.3f} | {x['all']['gain']:+.1f} ({x['all']['lo']:+.1f} to {x['all']['hi']:+.1f}), n {x['all']['n']} | "
                     f"{x['dry']['gain']:+.1f} ({x['dry']['lo']:+.1f} to {x['dry']['hi']:+.1f}), n {x['dry']['n']} |")
    B["E4"] = "\n".join(L)
    # E5
    L = [HEAD.format("Place whose own satellite record was withheld (day 1)")]
    for name, v in R["E5_leave_one_place_out"].items():
        L.append(_line(f"{PLACE_NAMES[name]}, 2025 dry", v["2025 dry"][0]))
        L.append(_line(f"{PLACE_NAMES[name]}, Jan 2025 to Apr 2026, every day", v["Jan 2025-Apr 2026 all"][0]))
    B["E5"] = "\n".join(L)
    # E8
    L = ["| Refit weekday | Day 1 gain, dry days Jan 2025 to Apr 2026 (95% interval) | Four checks | Day 2 gain | Four checks |", "|---|---|---|---|---|"]
    wd = ("Monday (frozen)", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    for i, (k, v) in enumerate(R["E8_refit_weekday"].items()):
        a, b = v["Jan 2025-Apr 2026 dry"][0], v["Jan 2025-Apr 2026 dry"][1]
        L.append(f"| {wd[i]} | {a['gain']:+.1f} ({a['lo']:+.1f} to {a['hi']:+.1f}) | {_verdict(a)} | {b['gain']:+.1f} ({b['lo']:+.1f} to {b['hi']:+.1f}) | {_verdict(b)} |")
    B["E8"] = "\n".join(L)
    # E7
    e7 = R["E7_ceiling"]
    L = ["| Pair of places | Apart (km) | Days | Same word | Dry days | Same word, dry days | Day cloud differs by (mean, points) |", "|---|---:|---:|---:|---:|---:|---:|"]
    for k, v in e7["neighbours"].items():
        a, b = k.split(" / ")
        L.append(f"| {PLACE_NAMES[a]} and {PLACE_NAMES[b]} | {v['km']:.0f} | {v['days']} | {v['word_agree']:.1f}% | {v['dry_days']} | {v['dry_word_agree']:.1f}% | {v['cloud_mean_abs_diff']:.1f} |")
    B["E7_pairs"] = "\n".join(L)
    L = ["| Day ahead | Dry place-days | Live misses | One step off | Satellite cloud within 10 points of the line crossed | Breaks against Cloudy | Either of the two | Terrace misses with an observer word | Observer's word is our word |",
         "|---|---:|---:|---:|---:|---:|---|---:|---|"]
    for Li in (1, 2, 3):
        v = e7[f"live_misses_lead{Li}_dry"]
        L.append(f"| {Li} | {v['days']} | {v['misses']} | {v['one_step']} | {v['cloud_within_10_of_the_border_crossed']} | {v['breaks_against_cloudy']} | "
                 f"{v['near_border_or_breaks_cloudy']} ({100 * v['near_border_or_breaks_cloudy'] / v['misses']:.0f}%) | {v['terrace_misses_with_observer']} | "
                 f"{v['terrace_observer_word_equals_our_word']} ({100 * v['terrace_observer_word_equals_our_word'] / v['terrace_misses_with_observer']:.0f}%) |")
    B["E7_misses"] = "\n".join(L)
    L = ["| Terrace, same days | Days | Live forecast word = satellite word | Observer's word = satellite word | Live forecast word = observer's word |", "|---|---:|---:|---:|---:|"]
    for Li in (1, 2, 3):
        for mn, lab in (("all", "every day"), ("dry", "dry days")):
            v = e7[f"terrace_lead{Li}_{mn}"]
            L.append(f"| Day {Li}, {lab} | {v['days']} | {v['live_vs_satellite']:.1f}% | {v['observer_vs_satellite']:.1f}% | {v['live_vs_observer']:.1f}% |")
    B["E7_terrace"] = "\n".join(L)
    v = e7["perfect_cloud_forecast_3class_ceiling_dry"]
    L = ["| Noise in the satellite day cloud (standard deviation, points) | " + " | ".join(k.replace("noise_sd_", "") for k in v if k != "days") + " |",
         "|---|" + "---:|" * (len(v) - 1), "| Three cloud classes a perfect cloud forecast would get right | " + " | ".join(f"{x:.1f}%" for k, x in v.items() if k != "days") + " |"]
    B["E7_sim"] = "\n".join(L)
    for mn in ("all", "dry"):
        B[f"E7_border_{mn}"] = e7[f"border_share_{mn}"]
    return B


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--render", action="store_true", help="only rewrite results.md from results.json")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.render:
        B = render(json.loads((args.out / "results.json").read_text()))
        (args.out / "results.md").write_text("# Rule S2: every table, from results.json\n\n" + "\n\n".join(
            f"## {k}\n\n{v}" for k, v in B.items() if isinstance(v, str)) + "\n")
        print("wrote", args.out / "results.md")
        return 0
    if args.data is None:
        ap.error("--data is required unless --render is given")
    c = pd.read_csv(args.data / "cloud_hourly.csv.gz")
    t = pd.read_csv(args.data / "sky_truth.csv.gz")
    a = pd.read_csv(args.data / "airport_cloud.csv.gz")
    co = pd.read_csv(args.data / "stations.csv")
    prep = sw.prepare(c, t, a, co)
    attach_air_extras(prep, a)
    live = sw.live_rule(prep)
    ep, D, W, T = prep["epoch"], prep["n_days"], prep["W"], prep["T"]
    places = prep["places"]
    di = lambda y, m, d: (dt.date(y, m, d) - ep).days
    def span(a_, b_):
        m = np.zeros(D, bool); m[max(0, di(*a_)):di(*b_) + 1] = True; return m
    DRY = dry_proxy(prep)
    Y25, SEAS25 = span((2025, 1, 1), (2025, 12, 31)), span((2025, 5, 1), (2025, 12, 3))
    C26, FULL = span((2026, 1, 1), (2026, 4, 30)), span((2025, 1, 1), (2026, 4, 30))
    R: dict = {"places": places, "stations_used": [prep["air"]["stations"][i] for i in usable_stations(prep, D - 1)],
               "stations_in_file": sorted(set(a["station"].astype(int).astype(str))), "kept_back_skipped": list(sw.KEPT_BACK),
               "dry_proxy_days": {"2025": int((DRY & Y25).sum()), "2025-05-01..12-03": int((DRY & SEAS25).sum()),
                                  "2026-01..04": int((DRY & C26).sum())}}
    only = set(args.only.split(",")) if args.only else None
    want = lambda k: only is None or k in only

    def table(words, masks=None):
        masks = masks or {"2025 dry": Y25 & DRY, "2025 all": Y25, "May 1-Dec 3 2025 dry": SEAS25 & DRY}
        return {k: [score(words, live["words"], W, m, L, ep) for L in range(3)] for k, m in masks.items()}

    # E0 the live rule against the repo's own figures (docs/research/thin_history/live_rule_check.md, 2025 rows)
    if want("E0"):
        doc = {"kitimat": (1074, 60.1, 61.5), "terrace": (1074, 56.1, 58.5), "lakelse-lake": (1074, 56.9, 62.0), "mk-bay-marina": (1074, 59.5, 61.2)}
        e0 = {}
        hs = hl = nn = 0
        for p, name in enumerate(places):
            h = n = hsh = 0
            for L in range(3):
                ok = Y25 & (W[p] >= 0) & (live["shipped"][p, L] >= 0)
                h += int((live["words"][p, L][ok] == W[p][ok]).sum()); hsh += int((live["shipped"][p, L][ok] == W[p][ok]).sum()); n += int(ok.sum())
            e0[name] = {"rows": n, "shipped": round(100 * hsh / n, 1), "live": round(100 * h / n, 1), "repo": doc.get(name)}
            hs += hsh; hl += h; nn += n
        e0["pooled"] = {"rows": nn, "shipped": round(100 * hs / nn, 1), "live": round(100 * hl / nn, 1), "repo": (4296, 58.2, 60.8)}
        R["E0_live_check_2025"] = e0

    # E1 airport reports on the satellite scale (Terrace)
    if want("E1"):
        s = prep["air"]["stations"].index(TERRACE_AIRPORT); p = places.index(TERRACE_PLACE)
        v, npairs = fit_terms(prep, D - 1)
        F = airport_days(prep, s); n = F.sum(1); ok = (n >= 2) & ~np.isnan(T[p])
        days = np.nonzero(ok)[0]
        rng = np.random.default_rng(SEED)
        wk = np.array([f"{(ep + dt.timedelta(days=int(d))).isocalendar()[0]}-{(ep + dt.timedelta(days=int(d))).isocalendar()[1]}" for d in days])
        uw = np.unique(wk)
        boots = []
        for _ in range(1000):
            pick = rng.choice(uw, len(uw))
            idx = np.concatenate([days[wk == w_] for w_ in pick])
            X = F[idx] / n[idx][:, None]
            sol, *_ = np.linalg.lstsq(X, T[p][idx], rcond=None)
            sol = np.clip(sol, 0, 100); sol[:4] = np.maximum.accumulate(sol[:4]); boots.append(sol)
        boots = np.array(boots)
        e1 = {"pairs": npairs, "terms": {TERM_NAMES[k]: {"default": TERM_DEFAULT[k], "fitted": round(float(v[k]), 1),
                                                         "lo": round(float(np.percentile(boots[:, k], 2.5)), 1),
                                                         "hi": round(float(np.percentile(boots[:, k], 97.5)), 1),
                                                         "reports": int(F[ok][:, k].sum())} for k in range(7)}}
        # out of sample: terms fitted on the first half of the pairs, scored on the second half
        half = days[len(days) // 2]
        v_half, _ = fit_terms(prep, int(half))
        for nm, vv, sel in (("default_all", np.array(TERM_DEFAULT), ok), ("fitted_in_sample", v, ok),
                            ("fitted_first_half_scored_second", v_half, ok & (np.arange(D) > half)),
                            ("default_second_half", np.array(TERM_DEFAULT), ok & (np.arange(D) > half))):
            oc, osun, ow = observer_day(prep, s, vv)
            e1[nm] = {"days": int(sel.sum()), "rmse": round(float(np.sqrt(np.mean((oc[sel] - T[p][sel]) ** 2))), 1),
                      "bias": round(float(np.mean(oc[sel] - T[p][sel])), 1),
                      "word4_agree": round(100 * float((ow[sel] == W[p][sel]).mean()), 1),
                      "class3_agree": round(100 * float((np.minimum(ow[sel], 2) == np.minimum(W[p][sel], 2)).mean()), 1)}
            if nm in ("default_all", "fitted_in_sample"):
                sd = sel & DRY
                e1[nm]["dry_days"] = int(sd.sum()); e1[nm]["dry_word4_agree"] = round(100 * float((ow[sd] == W[p][sd]).mean()), 1)
                M = np.zeros((4, 4), int); np.add.at(M, (ow[sel], W[p][sel]), 1); e1[nm]["confusion_rows_observer_cols_satellite"] = M.tolist()
        R["E1_terms"] = e1

    # E2 how each model's cloud maps to the observed sky (airports), by lead, season and amount; AUC at the four places
    if want("E2"):
        e2 = {"bins": [f"{CAL_EDGES[i]:g}-{min(CAL_EDGES[i + 1], 100):g}" for i in range(len(CAL_EDGES) - 1)], "curves": {}, "auc": {}}
        for L in range(3):
            for nm, months in (("all", None), ("May-Oct", (5, 6, 7, 8, 9, 10)), ("Nov-Apr", (11, 12, 1, 2, 3, 4))):
                f = fit_airports(prep, L, D - 1, months=months)
                e2["curves"][f"lead{L + 1}_{nm}"] = {m: {"hours": int(f["rows"][j]), "obs_by_bin": [None if np.isnan(x) else round(float(x), 0) for x in f["bins"][j]],
                                                          "day_rmse": None if np.isnan(f["rmse"][j]) else round(float(f["rmse"][j]), 1),
                                                          "skill_vs_mean": None if np.isnan(f["w"][j]) else round(float(f["w"][j]), 2)}
                                                      for j, m in enumerate(sw.POOL) if f["x"][j] is not None}
            # station hold-out: curves from half the airports, error on the other half (and the reverse)
            use = usable_stations(prep, D - 1)
            names = [prep["air"]["stations"][i] for i in use]
            halves = (names[0::2], names[1::2])
            ho = {}
            for a_, b_ in ((0, 1), (1, 0)):
                f = fit_airports(prep, L, D - 1, skip=tuple(halves[b_]))            # fitted on halves[a_]
                g = fit_airports(prep, L, D - 1, skip=tuple(halves[a_]))            # the other half's own curves
                # error of half a's curves on half b's hours against half b's own curves: day rmse via a refit with fixed curves
                ho[f"fit_{'+'.join(halves[a_])}"] = {m: [None if f["y"][j] is None else round(float(np.interp(xx, f["x"][j], f["y"][j])), 0) for xx in (0, 50, 100)]
                                                      for j, m in enumerate(sw.POOL) if f["x"][j] is not None}
            e2["curves"][f"lead{L + 1}_station_halves_obs_at_0_50_100"] = ho
            # AUC on 2025 at the four places; airport curves from airports up to 31 Dec 2024 only
            cut = di(2024, 12, 31)
            f = fit_airports(prep, L, cut)
            C = live["C"][:, L]
            with np.errstate(all="ignore"):
                cand = {"plain mean of the models (raw)": np.nanmean(np.where(np.isnan(C).all(1, keepdims=True), 0, C), 1),
                        "live index (habit-fixed mean)": live["cloud"][:, L],
                        "airport-calibrated, equal weights": calibrated_index(prep, L, f, 0.0),
                        "airport-calibrated, skill weights (power 2)": calibrated_index(prep, L, f, 2.0),
                        "airport-calibrated, skill weights (power 6)": calibrated_index(prep, L, f, 6.0)}
            rows = {}
            for mn, mask in (("all", Y25), ("dry", Y25 & DRY)):
                base_ok = np.broadcast_to(mask, W.shape) & (W >= 0) & ~np.isnan(live["cloud"][:, L])
                for k, x in cand.items():
                    ok = base_ok & ~np.isnan(x)
                    rows.setdefault(k, {})[mn] = {"n": int(ok.sum()), "sunny_vs_rest": round(auc(-x[ok], W[ok] == 0), 3),
                                                  "over70_vs_not": round(auc(x[ok], W[ok] >= 2), 3), "cloudy_vs_rest": round(auc(x[ok], W[ok] == 3), 3),
                                                  "corr": round(float(np.corrcoef(x[ok], T[ok])[0, 1]), 3)}
            e2["auc"][f"lead{L + 1}"] = rows
        R["E2_airport_calibration"] = e2

    # E3 the ladder, walk-forward, scored on 2025
    if want("E3"):
        e3 = {}
        e3["A three fitted cut-offs on the live index"] = table(cut_words(prep, live))
        e3["B chances from the live index only (z, z2), free choice, lam 0"] = table(walk(prep, live, {"lam": 0.0, "same_side": False}, cols=[0, 1]))
        e3["C chances from eight features, free choice, lam 0"] = table(walk(prep, live, {"lam": 0.0, "same_side": False}))
        e3["D as C with the bad-miss weight (lam 2)"] = table(walk(prep, live, {"lam": 2.0, "same_side": False}))
        e3["E as D, never across the 70% line (the rule, all three leads)"] = table(walk(prep, live, {}))
        for lam in (0.0, 1.0, 4.0, 8.0):
            e3[f"E with lam {lam:g}"] = table(walk(prep, live, {"lam": lam}))
        e3["E with margin 0.1"] = table(walk(prep, live, {"delta": 0.1}))
        e3["E with index features only (z, z2)"] = table(walk(prep, live, {}, cols=[0, 1]))
        # airports in the index: calibrated index added as two more features, or replacing z
        cache = {}
        def air_feat(replace, power):
            def fn(L, cutoff, X0):
                key = (L, cutoff, power)
                if key not in cache:
                    cache[key] = calibrated_index(prep, L, fit_airports(prep, L, cutoff), power)
                za = cache[key]
                if replace:
                    X = X0.copy(); X[..., 0] = np.where(np.isnan(X0[..., 0]), np.nan, za); X[..., 1] = (X[..., 0] - 60) ** 2 / 100
                    return X
                return np.concatenate([X0, za[..., None], ((za - 60) ** 2 / 100)[..., None]], -1)
            return fn
        e3["F rule + airport-calibrated index as extra features (equal weights)"] = table(walk(prep, live, {}, feat_fn=air_feat(False, 0.0)))
        e3["G rule + airport-calibrated index as extra features (skill weights, power 2)"] = table(walk(prep, live, {}, feat_fn=air_feat(False, 2.0)))
        e3["H rule with the airport-calibrated index in place of the live index (skill weights, power 2)"] = table(walk(prep, live, {}, feat_fn=air_feat(True, 2.0)))
        # airports as extra truth: the same features at each airport, the mapped observer word as the label
        air = prep["air"]
        use = usable_stations(prep, D - 1)
        acache = {}
        def air_rows(L, cutoff):
            blk = cutoff // 28                                        # airport rows rebuilt every 28 days
            if (L, blk) not in acache:
                cut = blk * 28 - 1
                v, _ = fit_terms(prep, cut)
                ap_ = {"epoch": ep, "n_days": D, "H": prep["H"], "places": [air["stations"][i] for i in use], "coords": prep["coords"],
                       "A": air["AM"][use], "lit": np.stack([air["lit"][i][prep["base"]] for i in use]), "base": prep["base"],
                       "T": np.stack([observer_day(prep, i, v)[0] for i in use]), "W": np.stack([observer_day(prep, i, v)[2] for i in use])}
                ap_["T"][:, cut + 1:] = np.nan; ap_["W"][:, cut + 1:] = -1
                lv = sw.live_rule(ap_)
                acache[(L, blk)] = (sw.features(ap_, lv, L), ap_["W"], cut)
            X, Wa, cut = acache[(L, blk)]
            ok = ~np.isnan(X[:, :cut + 1]).any(-1) & (Wa[:, :cut + 1] >= 0)
            return X[:, :cut + 1][ok], Wa[:, :cut + 1][ok]
        e3["I rule + airport days as extra truth (mapped observer word)"] = table(walk(prep, live, {}, extra_rows=air_rows))
        R["E3_airport_rows_final"] = int(len(air_rows(0, D - 1)[1]))
        # dry-weighted training (Terrace airport precipitation reports as the dry flag)
        known = (prep["air"]["AMany"][prep["air"]["stations"].index(TERRACE_AIRPORT)][prep["base"]]).any(1)
        rw = np.where(DRY, 1.0, np.where(known, 0.25, 0.5))[None].repeat(len(places), 0)
        e3["J rule trained with dry days weighted 4 to 1"] = table(walk(prep, live, {}, row_weight=rw))
        R["E3_ladder_2025"] = e3

    # E4 does more truth help? fixed test window, growing training window (one fit each, the rule's features)
    if want("E4"):
        TEST = span((2025, 9, 1), (2026, 4, 30))
        trains = {"3 months (Jun to Aug 2025)": ((2025, 6, 1), (2025, 8, 25)), "6 months (Mar to Aug 2025)": ((2025, 3, 1), (2025, 8, 25)),
                  "12 months (Sep 2024 to Aug 2025)": ((2024, 9, 1), (2025, 8, 25)), "18 months (Mar 2024 to Aug 2025)": ((2024, 3, 1), (2025, 8, 25))}
        e4 = {}
        for L in range(3):
            X = sw.features(prep, live, L)
            okall = (W >= 0) & ~np.isnan(X).any(-1)
            for tn, (a_, b_) in trains.items():
                tr = okall & span(a_, b_)[None]
                model = sw.fit_chances(X[tr], W[tr], sw.CFG["l2"])
                Pm = sw.chances(model, X)
                te = okall & TEST[None]
                ll = float(-np.mean(np.log(np.clip(Pm[te][np.arange(te.sum()), W[te]], 1e-9, 1))))
                words = live["words"].copy()
                words[:, L] = sw.choose(Pm, live["words"][:, L], sw.CFG["lam"], sw.CFG["delta"], sw.CFG["same_side"])
                sc_all, sc_dry = score(words, live["words"], W, TEST, L, ep), score(words, live["words"], W, TEST & DRY, L, ep)
                e4.setdefault(f"lead{L + 1}", {})[tn] = {"train_rows": int(tr.sum()), "test_rows": int(te.sum()), "log_loss": round(ll, 3),
                                                        "all": {k: sc_all[k] for k in ("n", "live", "new", "gain", "lo", "hi")},
                                                        "dry": {k: sc_dry[k] for k in ("n", "live", "new", "gain", "lo", "hi")}}
        R["E4_learning_curve"] = e4

    # E5 fit on some places, test on another: each place in turn has its own satellite record withheld
    if want("E5"):
        e5 = {}
        for name in places:
            t2 = t[t["place"] != name]
            pr = sw.prepare(c, t2, None, co)
            lv = sw.live_rule(pr)
            res = sw.run(pr, {"leads": (1, 2, 3)})
            p = places.index(name)
            wd = np.full_like(live["words"], -1); ld = np.full_like(live["words"], -1)
            q = pr["places"].index(name)
            wd[p], ld[p] = res["words"][q], lv["words"][q]
            e5[name] = {k: [score(wd, ld, W, m, L, ep) for L in range(3)] for k, m in (("2025 dry", Y25 & DRY), ("2025 all", Y25), ("Jan 2025-Apr 2026 all", FULL))}
        R["E5_leave_one_place_out"] = e5

    # E6 the frozen rule: confirmation window, whole period, by quarter, by place
    if want("E6"):
        res = sw.run(prep)
        res3 = sw.run(prep, {"leads": (1, 2, 3)})
        masks = {"2025 dry": Y25 & DRY, "2025 all": Y25, "May 1-Dec 3 2025 dry": SEAS25 & DRY, "Jan-Apr 2026 dry (confirmation)": C26 & DRY,
                 "Jan-Apr 2026 all (confirmation)": C26, "Jan 2025-Apr 2026 dry": FULL & DRY, "Jan 2025-Apr 2026 all": FULL}
        for thr in (0, 2):
            air = prep["air"]; s = air["stations"].index(TERRACE_AIRPORT)
            cat = air["rawcat"][s][prep["base"]]; has = air["AMany"][s][prep["base"]].any(1)
            masks[f"Jan 2025-Apr 2026 dry, proxy with at most {thr} wet hours"] = FULL & has & (((cat == 4) | (cat == 5)).sum(1) <= thr)
        R["E6_frozen_rule"] = {k: [score(res3["words"], live["words"], W, m, L, ep) for L in range(3)] for k, m in masks.items()}
        R["E6_frozen_rule_output_equals_live_at_leads_2_3"] = bool((res["words"][:, 1:] == live["words"][:, 1:]).all())
        q = {}
        for y, m0 in ((2025, 1), (2025, 4), (2025, 7), (2025, 10), (2026, 1)):
            end = (dt.date(y + (m0 + 3 > 12), (m0 + 3 - 1) % 12 + 1, 1) - dt.timedelta(days=1))
            mk = span((y, m0, 1), (end.year, end.month, end.day))
            q[f"{y} Q{(m0 - 1) // 3 + 1}"] = {"dry": [score(res3["words"], live["words"], W, mk & DRY, L, ep) for L in range(3)],
                                              "all": [score(res3["words"], live["words"], W, mk, L, ep) for L in range(3)]}
        ap26 = span((2026, 4, 1), (2026, 4, 30))
        q["2026 April"] = {"dry": [score(res3["words"], live["words"], W, ap26 & DRY, L, ep) for L in range(3)],
                           "all": [score(res3["words"], live["words"], W, ap26, L, ep) for L in range(3)]}
        R["E6_by_quarter"] = q
        # what changes, lead 1
        ch = {}
        for L in range(3):
            for mn, mk in (("dry", FULL & DRY), ("all", FULL)):
                ok = np.broadcast_to(mk, W.shape) & (W >= 0) & (live["words"][:, L] >= 0)
                w_, l_, t_ = res3["words"][:, L][ok], live["words"][:, L][ok], W[ok]
                for a_, b_ in ((1, 0), (0, 1), (2, 3), (3, 2)):
                    m = (l_ == a_) & (w_ == b_)
                    ch[f"lead{L + 1} {mn} {sw.WORDS[a_]}->{sw.WORDS[b_]}"] = {"changes": int(m.sum()), "right_before": int((t_[m] == a_).sum()), "right_after": int((t_[m] == b_).sum()),
                                                                              "bad_before": int((np.abs(a_ - t_[m]) >= 2).sum()), "bad_after": int((np.abs(b_ - t_[m]) >= 2).sum())}
                M1 = np.zeros((4, 4), int); M2 = np.zeros((4, 4), int); np.add.at(M1, (l_, t_), 1); np.add.at(M2, (w_, t_), 1)
                ch[f"lead{L + 1} {mn} confusion live (rows said, cols seen)"] = M1.tolist(); ch[f"lead{L + 1} {mn} confusion new"] = M2.tolist()
        R["E6_changes"] = ch

    # E8 does the result hang on the weekday of the refit? the rule with each of the seven weekdays
    if want("E8"):
        e8 = {}
        for off in range(7):
            r8 = sw.run(prep, {"offset": off, "leads": (1, 2, 3)})
            e8[f"refit weekday {off}"] = {k: [score(r8["words"], live["words"], W, m, L, ep) for L in range(3)]
                                          for k, m in (("2025 dry", Y25 & DRY), ("Jan 2025-Apr 2026 dry", FULL & DRY), ("Jan 2025-Apr 2026 all", FULL))}
        R["E8_refit_weekday"] = e8

    # E7 the ceiling: how much of the remaining error is truth noise at the class borders
    if want("E7"):
        e7 = {}
        pairs = {}
        for a_ in range(len(places)):
            for b_ in range(a_ + 1, len(places)):
                ok = (W[a_] >= 0) & (W[b_] >= 0)
                okd = ok & DRY
                km = 6371 * 2 * np.arcsin(np.sqrt(np.sin(np.radians(prep["coords"][places[a_]][0] - prep["coords"][places[b_]][0]) / 2) ** 2
                                                  + np.cos(np.radians(prep["coords"][places[a_]][0])) * np.cos(np.radians(prep["coords"][places[b_]][0]))
                                                  * np.sin(np.radians(prep["coords"][places[a_]][1] - prep["coords"][places[b_]][1]) / 2) ** 2))
                pairs[f"{places[a_]} / {places[b_]}"] = {"km": round(float(km), 1), "days": int(ok.sum()), "word_agree": round(100 * float((W[a_][ok] == W[b_][ok]).mean()), 1),
                                                         "dry_days": int(okd.sum()), "dry_word_agree": round(100 * float((W[a_][okd] == W[b_][okd]).mean()), 1),
                                                         "cloud_mean_abs_diff": round(float(np.abs(T[a_][ok] - T[b_][ok]).mean()), 1),
                                                         "cloud_sd_diff": round(float(np.std(T[a_][ok] - T[b_][ok])), 1)}
        e7["neighbours"] = pairs
        # border shares
        for mn, mk in (("all", np.ones(D, bool)), ("dry", DRY)):
            tt = T[:, mk]; ww = W[:, mk]; ok = ww >= 0
            x = tt[ok]
            e7[f"border_share_{mn}"] = {"days": int(ok.sum()), "within_5_of_30_or_70": round(100 * float(((np.abs(x - 30) < 5) | (np.abs(x - 70) < 5)).mean()), 1),
                                        "within_10_of_30_or_70": round(100 * float(((np.abs(x - 30) < 10) | (np.abs(x - 70) < 10)).mean()), 1),
                                        "words": {sw.WORDS[k]: int((ww[ok] == k).sum()) for k in range(4)}}
        # the live rule's misses, lead by lead, on dry days from Jan 2025: how many are next to a border
        k_i, m_i, tr_i, l_i = (places.index(x) for x in ("kitimat", "mk-bay-marina", "terrace", "lakelse-lake"))
        twin = {k_i: m_i, m_i: k_i, tr_i: l_i, l_i: tr_i}
        s_air = prep["air"]["stations"].index(TERRACE_AIRPORT)
        v, _ = fit_terms(prep, D - 1)
        oc, osun, ow = observer_day(prep, s_air, v)
        for L in range(3):
            lw = live["words"][:, L]
            base_ok = np.broadcast_to(FULL & DRY, W.shape) & (W >= 0) & (lw >= 0)
            miss = base_ok & (lw != W)
            one = miss & (np.abs(lw - W) == 1)
            near = np.zeros_like(miss)
            for b in (30.0, 70.0):
                near |= miss & (np.abs(T - b) < 10) & (((lw <= 0) != (W <= 0)) if b == 30 else ((lw <= 1) != (W <= 1)))
            hinge = miss & (np.minimum(lw, W) == 2) & (np.maximum(lw, W) == 3)        # breaks against cloudy: one hour at 90% decides
            twin_agree = np.zeros_like(miss); twin_n = np.zeros_like(miss)
            for p_, q_ in twin.items():
                has = miss[p_] & (W[q_] >= 0)
                twin_n[p_] = has; twin_agree[p_] = has & (W[q_] == lw[p_])
            obs_has = miss[tr_i] & (ow >= 0)
            e7[f"live_misses_lead{L + 1}_dry"] = {
                "days": int(base_ok.sum()), "misses": int(miss.sum()), "one_step": int(one.sum()),
                "cloud_within_10_of_the_border_crossed": int(near.sum()), "breaks_against_cloudy": int(hinge.sum()),
                "near_border_or_breaks_cloudy": int((near | hinge).sum()),
                "neighbour_truth_has": int(twin_n.sum()), "neighbour_truth_equals_our_word": int(twin_agree.sum()),
                "terrace_misses_with_observer": int(obs_has.sum()), "terrace_observer_word_equals_our_word": int((obs_has & (ow == lw[tr_i])).sum())}
            # the forecast against the satellite beside the observer against the satellite, same Terrace days
            both = (W[tr_i] >= 0) & (ow >= 0) & (lw[tr_i] >= 0) & FULL
            for mn, mk in (("all", both), ("dry", both & DRY)):
                e7[f"terrace_lead{L + 1}_{mn}"] = {"days": int(mk.sum()), "live_vs_satellite": round(100 * float((lw[tr_i][mk] == W[tr_i][mk]).mean()), 1),
                                                   "observer_vs_satellite": round(100 * float((ow[mk] == W[tr_i][mk]).mean()), 1),
                                                   "live_vs_observer": round(100 * float((lw[tr_i][mk] == ow[mk]).mean()), 1)}
        # a perfect forecast of the day cloud scored against a noisy reading of it (three cloud classes only)
        rng = np.random.default_rng(SEED)
        x = T[:, DRY & FULL]; x = x[~np.isnan(x)]
        c3 = lambda z: np.where(z < 30, 0, np.where(z <= 70, 1, 2))
        sim = {}
        for sd in (2.5, 5.0, 7.5, 10.0, 15.0):
            flips = [float((c3(np.clip(x + rng.normal(0, sd, len(x)), 0, 100)) == c3(x)).mean()) for _ in range(200)]
            sim[f"noise_sd_{sd:g}"] = round(100 * float(np.mean(flips)), 1)
        e7["perfect_cloud_forecast_3class_ceiling_dry"] = {"days": int(len(x)), **sim}
        R["E7_ceiling"] = e7

    name = "results.json" if only is None else f"results_{'_'.join(sorted(only))}.json"
    (args.out / name).write_text(json.dumps(R, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print("wrote", args.out / name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
