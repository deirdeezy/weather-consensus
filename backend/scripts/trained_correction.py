"""Rule C1: a small trained correction on top of rule T1 for the daily high and low.

Research only; nothing here changes the app. Python 3.12, numpy, pandas and scikit-learn; no network.

  from trained_correction import fit, predict
  model = fit(forecasts, truth, until="2026-04-30")   # monthly job, a few minutes
  out = predict(model, forecasts, truth)              # station, date, lead, high, low, sd_high, sd_low

What it does. Rule T1 (weather_correction.py, rebuilt here, never a simpler stand-in) leaves a
miss. Two small learners forecast that miss from values known at issue time and their mean is
added to T1, limited to +/- CAP:
  1. boosted trees (scikit-learn HistGradientBoostingRegressor, absolute-error loss);
  2. a neural network with one hidden layer of 16 units that gives a mean and a spread and is
     trained on the closed-form CRPS of a normal distribution (Rasp and Lerch 2018), five
     members from fixed seeds, written in numpy.
Inputs (52, the same for every station, no station identity): how far each source, after its
own faded habit, stands from the consensus; how far the sources disagree; the forecast cloud,
wind, gust, humidity, rain, rain hours and snow (median of the sources) and each minus its
usual value at the station; the forecast daily range; the change from the last observed day;
T1's own recent misses at the station; the lead.

Monthly retraining, walk-forward. A snapshot is fitted at each month end on every row whose
day is on or before that date. A forecast for day D at lead L (made on day D - L) uses the
newest snapshot whose date is on or before D - L - 1, so nothing fitted has seen a later day.
predict() refits the snapshots itself from the rows kept in `model` (days up to `until`) plus
the rows of the stations it is given, each month using only days already past. A station the
model never saw therefore starts on what other stations taught and adds its own days month by
month. predict(model, f, t, refit=False) skips the refit and applies the newest stored snapshot
(the fast path for the app: well under a second).

Fall-back to T1, row by row: no model, no snapshot old enough (a snapshot needs MIN_ROWS rows over
MIN_DAYS days), fewer than MIN_SOURCES sources,
an input more than OUT_OF_RANGE of its training range outside that range, or a learner that
returns a non-finite value. Then high and low are exactly T1's and the spread comes from the
live Certainty rule applied to the forecast's own record.

Spread: sd = the network's spread, scaled by the station's own recent record of the final
forecast (root mean of squared standardised misses, faded, limits SCALE_LIMITS), so the
chance of landing within 2 C is 2 * Phi(2 / sd) - 1.

No look-ahead: tests/test_trained_correction.py changes every observation from a day K on and
every forecast issued after K and checks that no forecast issued on or before K moves.
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weather_correction as wc  # noqa: E402  (rule T1 and the live method)

# --- Rule C1, every setting frozen 25 Dec 2026 on nine stations, days to 30 Apr 2026 ---
VERSION = "C1"
MODELS = ["cma_grapes_global", "ecmwf_aifs025_single", "ecmwf_ifs", "gem_seamless", "gfs_seamless",
          "icon_seamless", "jma_seamless", "meteofrance_seamless", "ukmo_seamless"]
WEATHER = ["cloud", "wind", "rh", "gust", "rain", "pcp_hours", "snow", "pmax"]
VARIABLES = {"high": "tmax", "low": "tmin"}
CAP = 1.0                 # deg C, limit on the learned correction
MIN_ROWS = 6000           # station-lead-days with an observation a snapshot needs
MIN_DAYS = 210            # and this many different days among them (about seven months), else no snapshot
MIN_SOURCES = 3           # sources a day needs, else T1
ROUND = 6                 # decimals kept in every input. The live method's weight limits (wc._guardrails) repeat until
                          # the whole table has settled to 1e-9, so later days shift earlier values by that much; trees
                          # can turn such dust into a different split. Rounding removes it (found by the real-station test).
OUT_OF_RANGE = 0.25       # an input this share of its training range outside it sends the row back to T1
TREES = dict(loss="absolute_error", max_iter=400, learning_rate=0.03, max_leaf_nodes=12, min_samples_leaf=80,
             l2_regularization=20.0, early_stopping=False, random_state=0)
NET = dict(hidden=16, members=5, epochs=15, rate=0.01, decay=0.03, batch=256, seed=0)
SCALE_HALF_LIFE = 30.0    # days, the station's own record that scales the spread
SCALE_LEAST = 20
SCALE_LIMITS = (0.7, 1.5)
RULE_FACTOR = 1.25        # the live Certainty rule, used for the spread when a row falls back to T1
RULE_POWER = 0.25
RULE_DAYS = 60
RULE_LEAST = 20
WITHIN_C = 2.0
COLUMNS = ["station", "date", "lead", "high", "low", "sd_high", "sd_low"]


# --- Inputs ---

def _names(v: str) -> list[str]:
    p, u = v[0] + "_", ("l_" if v == "high" else "h_")
    own = ["dev_" + m for m in MODELS] + ["sp", "rng", "med_dev", "raw_dev", "sp_anom", "t1_shift", "live_dev", "n_src",
                                          "chg", "obs_trend", "anom", "e1", "e2", "ef3", "ef10", "ef40", "e1L1", "ef5L1"]
    other = ["chg", "sp", "med_dev", "t1_shift", "anom"]
    return ([p + c for c in own] + [u + c for c in other] + ["wx_" + k for k in WEATHER] + ["wx_cloud_sd"]
            + ["wxa_" + k for k in WEATHER] + ["dtr", "dtr_anom", "lead"])


def _lag(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full(x.shape, np.nan)
    if k < len(x):
        out[k:] = x[:len(x) - k]
    return out


def _faded(x: np.ndarray, lead: int, half_life: float, least: int) -> np.ndarray:
    """wc.faded_mean on any shape: for day t the faded average of days up to t - lead - 1."""
    return wc.faded_mean(x.reshape(x.shape[0], -1), lead, half_life, least).reshape(x.shape)


def table(forecasts: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """One row per station, date and lead in `forecasts`: rule T1 (`h_t1`, `l_t1`), the live method, the
    observation, and the inputs. Every value of a row (day D, lead L) uses observations up to D - L - 1,
    the forecasts for day D at lead L, and forecasts for days up to D - L - 1."""
    f, t, days = wc._prepare(forecasts, truth)
    f["station"], t["station"] = f["station"].astype(str), t["station"].astype(str)
    r = wc.run(f, t)
    stations = sorted(f["station"].unique())
    leads = sorted(int(x) for x in f["lead"].unique())
    T, S, M = len(days), len(stations), len(MODELS)
    si, mi, d0 = {s: i for i, s in enumerate(stations)}, {m: i for i, m in enumerate(MODELS)}, days[0]

    def grid(df, col):
        a = np.full((T, S), np.nan)
        a[(df["date"] - d0).dt.days.to_numpy(), df["station"].map(si).to_numpy()] = df[col].to_numpy(float)
        return a

    obs = {v: grid(t[t["station"].isin(stations)], c) for v, c in VARIABLES.items()}
    f["rain"] = np.log1p(f["pcp"].clip(lower=0))
    f["snow"] = np.log1p(f["snowfall_cm"].clip(lower=0)) if "snowfall_cm" in f else np.nan
    f["pmax"] = np.log1p(f["pcp_max1h"].clip(lower=0)) if "pcp_max1h" in f else np.nan
    for c in WEATHER:
        if c not in f:
            f[c] = np.nan
    parts = []
    first = {v: grid(r[r["lead"] == leads[0]], v) for v in VARIABLES} if leads else {}     # T1 at the shortest lead
    for L in leads:
        rl, fl = r[r["lead"] == L], f[f["lead"] == L]
        present = np.zeros((T, S), bool)
        present[(rl["date"] - d0).dt.days.to_numpy(), rl["station"].map(si).to_numpy()] = True
        t1 = {v: grid(rl, v) for v in VARIABLES}
        a = {v: grid(rl, v + "_a") for v in VARIABLES}
        lv = {v: grid(rl, v + "_live") for v in VARIABLES}
        ti, sj = (fl["date"] - d0).dt.days.to_numpy(), fl["station"].map(si).to_numpy()
        med = fl.groupby(["station", "date"])[WEATHER].median().reset_index()
        csd = fl.groupby(["station", "date"])[["cloud"]].std().reset_index()
        cols = {}
        for k in WEATHER:
            x = grid(med, k)
            cols["wx_" + k], cols["wxa_" + k] = x, x - _faded(x, L, wc.HALF_LIFE, wc.FADED_LEAST)
        cols["wx_cloud_sd"] = grid(csd, "cloud")
        cols["dtr"] = t1["high"] - t1["low"]
        cols["dtr_anom"] = cols["dtr"] - _faded(obs["high"] - obs["low"], L, wc.HALF_LIFE, wc.FADED_LEAST)
        for v, c in VARIABLES.items():
            p = v[0] + "_"
            ok = fl["model"].isin(MODELS).to_numpy()
            F = np.full((T, S, M), np.nan)
            F[ti[ok], sj[ok], fl["model"][ok].map(mi).to_numpy()] = fl[c].to_numpy(float)[ok]
            E = F - obs[v][:, :, None]
            habit = _faded(E, L, wc.HALF_LIFE, wc.FADED_LEAST)
            flat = (pd.DataFrame(E.reshape(T, -1)).shift(L + 1).rolling(wc.BIAS_DAYS, min_periods=10).mean()
                    .to_numpy().reshape(T, S, M))
            habit = np.where(np.isfinite(habit), habit, flat)       # as wc.step_a
            Fc = F - habit
            for m, j in mi.items():
                cols[p + "dev_" + m] = Fc[:, :, j] - a[v]
            with warnings.catch_warnings(), np.errstate(all="ignore"):
                warnings.simplefilter("ignore")
                cols[p + "sp"] = np.nanstd(Fc, axis=2)
                cols[p + "rng"] = np.nanmax(Fc, axis=2) - np.nanmin(Fc, axis=2)
                cols[p + "med_dev"] = np.nanmedian(Fc, axis=2) - a[v]
                cols[p + "raw_dev"] = np.nanmean(F, axis=2) - a[v]
            cols[p + "n_src"] = np.isfinite(Fc).sum(axis=2).astype(float)
            cols[p + "sp_anom"] = cols[p + "sp"] - _faded(cols[p + "sp"], L, wc.HALF_LIFE, wc.FADED_LEAST)
            cols[p + "t1_shift"], cols[p + "live_dev"] = t1[v] - a[v], lv[v] - t1[v]
            cols[p + "chg"] = t1[v] - _lag(obs[v], L + 1)
            cols[p + "obs_trend"] = _lag(obs[v], L + 1) - _lag(obs[v], L + 2)
            cols[p + "anom"] = t1[v] - _faded(obs[v], L, wc.HALF_LIFE, wc.FADED_LEAST)
            miss, miss1 = obs[v] - t1[v], obs[v] - first[v]         # T1's own misses, known up to D - L - 1
            cols[p + "e1"], cols[p + "e2"], cols[p + "e1L1"] = _lag(miss, L + 1), _lag(miss, L + 2), _lag(miss1, L + 1)
            cols[p + "ef3"], cols[p + "ef10"] = _faded(miss, L, 3, 2), _faded(miss, L, 10, 5)
            cols[p + "ef40"], cols[p + "ef5L1"] = _faded(miss, L, 40, 10), _faded(miss1, L, 5, 3)
            cols[p + "t1"], cols[p + "live"], cols[p + "obs"] = t1[v], lv[v], obs[v]
        pr = present.ravel()
        d = {"station": np.tile(stations, T)[pr], "date": np.repeat(days, S)[pr], "lead": float(L)}
        d.update({k: x.ravel()[pr] for k, x in cols.items()})
        parts.append(pd.DataFrame(d))
    if not parts:
        return pd.DataFrame(columns=["station", "date", "lead"])
    out = pd.concat(parts, ignore_index=True).sort_values(["station", "date", "lead"], ignore_index=True)
    inputs = sorted((set(_names("high")) | set(_names("low"))) - {"lead"})
    out[inputs] = out[inputs].round(ROUND)                     # see ROUND
    out["known"] = out["date"] - pd.to_timedelta(out["lead"] + 1, unit="D")     # the last day known at issue time
    return out


# --- The two learners ---

def _erf(x):
    """Abramowitz and Stegun 7.1.26, absolute error below 1.5e-7."""
    s, x = np.sign(x), np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * x)
    return s * (1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-x * x))


def _cdf(z):
    return 0.5 * (1 + _erf(z / np.sqrt(2)))


def _pdf(z):
    return np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)


def crps_normal(obs, mean, sd):
    """Continuous ranked probability score of a normal forecast (Gneiting et al. 2005)."""
    z = (obs - mean) / sd
    return sd * (z * (2 * _cdf(z) - 1) + 2 * _pdf(z) - 1 / np.sqrt(np.pi))


def chance_within(sd, within: float = WITHIN_C):
    """Chance that the value lands within `within` deg C of the forecast."""
    return 2 * _cdf(within / np.asarray(sd, float)) - 1


def _scale_fit(A: np.ndarray):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                    # an input no row has: middle 0, width 1
        mid = np.nanmedian(A, axis=0)
        q = np.nanpercentile(A, [16, 84], axis=0)
    width = np.maximum((q[1] - q[0]) / 2, 1e-6)
    return np.where(np.isfinite(mid), mid, 0.0), np.where(np.isfinite(width), width, 1.0)


def _scale(A: np.ndarray, mid, width) -> np.ndarray:
    Z = np.clip((A - mid) / width, -4, 4)
    return np.where(np.isfinite(Z), Z, 0.0)              # a missing input sits in the middle


def _net_train(Z: np.ndarray, y: np.ndarray, seed: int) -> dict:
    """One hidden layer (ReLU), outputs mean and log sd, Adam on the CRPS, cosine rate, weight decay."""
    rng = np.random.default_rng(seed)
    n, p = Z.shape
    H, rate0, decay, batch = NET["hidden"], NET["rate"], NET["decay"], NET["batch"]
    P = {"W1": rng.normal(0, np.sqrt(2 / p), (p, H)), "b1": np.zeros(H),
         "W2": rng.normal(0, 0.01, (H, 2)), "b2": np.array([0.0, np.log(max(y.std(), 1e-3))])}
    m1 = {k: np.zeros_like(x) for k, x in P.items()}
    m2 = {k: np.zeros_like(x) for k, x in P.items()}
    step = 0
    for ep in range(NET["epochs"]):
        rate = rate0 * 0.5 * (1 + np.cos(np.pi * ep / NET["epochs"])) + 1e-4
        order = rng.permutation(n)
        for i in range(0, n, batch):
            b = order[i:i + batch]
            x = Z[b]
            act = x @ P["W1"] + P["b1"]
            h = np.maximum(act, 0)
            out = h @ P["W2"] + P["b2"]
            sd = np.exp(np.clip(out[:, 1], -3, 3))
            z = (y[b] - out[:, 0]) / sd
            g = np.stack([-(2 * _cdf(z) - 1), sd * (2 * _pdf(z) - 1 / np.sqrt(np.pi))], axis=1) / len(b)
            back = (g @ P["W2"].T) * (act > 0)
            G = {"W2": h.T @ g + decay * P["W2"], "b2": g.sum(0), "W1": x.T @ back + decay * P["W1"], "b1": back.sum(0)}
            step += 1
            for k in P:
                m1[k] = 0.9 * m1[k] + 0.1 * G[k]
                m2[k] = 0.999 * m2[k] + 0.001 * G[k] ** 2
                P[k] -= rate * (m1[k] / (1 - 0.9 ** step)) / (np.sqrt(m2[k] / (1 - 0.999 ** step)) + 1e-8)
    return P


def _net_apply(nets: list, Z: np.ndarray):
    means, sds = [], []
    for P in nets:
        out = np.maximum(Z @ P["W1"] + P["b1"], 0) @ P["W2"] + P["b2"]
        means.append(out[:, 0])
        sds.append(np.exp(np.clip(out[:, 1], -3, 3)))
    return np.mean(means, axis=0), np.mean(sds, axis=0)


def _snapshot(rows: pd.DataFrame, cutoff) -> dict | None:
    """Both learners for the high and the low from the rows whose day is on or before `cutoff`."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    rows = rows[rows["date"] <= cutoff]
    snap = {"cutoff": pd.Timestamp(cutoff)}
    for v in VARIABLES:
        p, names = v[0] + "_", _names(v)
        y = (rows[p + "obs"] - rows[p + "t1"]).to_numpy(float)
        ok = np.isfinite(y)
        if ok.sum() < MIN_ROWS or rows.loc[ok, "date"].nunique() < MIN_DAYS:
            return None
        A, y = rows.loc[ok, names].to_numpy(float), y[ok]
        mid, width = _scale_fit(A)
        Z = _scale(A, mid, width)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            lo, hi = np.nanmin(A, axis=0), np.nanmax(A, axis=0)
        snap[v] = {"trees": HistGradientBoostingRegressor(**TREES).fit(A, y),
                   "nets": [_net_train(Z, y, NET["seed"] + i) for i in range(NET["members"])],
                   "mid": mid, "width": width, "lo": lo, "hi": hi, "rows": int(ok.sum())}
    return snap


def _apply(snap: dict, rows: pd.DataFrame, v: str):
    """The learned correction (0 where the row must fall back to T1), the network's spread, and the fall-back flag."""
    part, names = snap[v], _names(v)
    A = rows[names].to_numpy(float)
    span = part["hi"] - part["lo"]
    with np.errstate(invalid="ignore"):
        outside = ((A < part["lo"] - OUT_OF_RANGE * span) | (A > part["hi"] + OUT_OF_RANGE * span)).any(axis=1)
    A = np.clip(A, part["lo"], part["hi"])                     # inside the margin: held at the edge of what was seen
    net_mean, net_sd = _net_apply(part["nets"], _scale(A, part["mid"], part["width"]))
    corr = 0.5 * (part["trees"].predict(A) + net_mean)
    back = outside | ~np.isfinite(corr) | ~np.isfinite(net_sd) | ~(rows[v[0] + "_n_src"].to_numpy(float) >= MIN_SOURCES)
    return np.where(back, 0.0, np.clip(corr, -CAP, CAP)), np.where(back, np.nan, net_sd), back


# --- Spread from the forecast's own record (walk-forward, per station and lead) ---

def _by_series(rows: pd.DataFrame):
    for _, g in rows.groupby(["station", "lead"], sort=False):
        idx = pd.date_range(g["date"].min(), g["date"].max(), freq="D")
        yield g.index.to_numpy(), int(g["lead"].iloc[0]), g["date"], idx


def _rule_sd(rows: pd.DataFrame, miss: np.ndarray, spread: np.ndarray) -> np.ndarray:
    """The live Certainty rule: 1.25 x the forecast's own 60-day average miss x (disagreement / usual) ** 0.25."""
    out = np.full(len(rows), np.nan)
    for i, lead, dates, idx in _by_series(rows):
        m = pd.Series(np.abs(miss[i]), dates.to_numpy()).reindex(idx)
        s = pd.Series(spread[i], dates.to_numpy()).reindex(idx)
        usual = s.shift(lead + 1).rolling(RULE_DAYS, min_periods=RULE_LEAST).mean()
        sd = RULE_FACTOR * m.shift(lead + 1).rolling(RULE_DAYS, min_periods=RULE_LEAST).mean() * (s / usual) ** RULE_POWER
        out[i] = sd.reindex(dates.to_numpy()).to_numpy()
    return out


def _own_scale(rows: pd.DataFrame, z: np.ndarray) -> np.ndarray:
    """Root of the faded mean of the squared standardised misses already known at issue time; 1 until enough exist."""
    out = np.ones(len(rows))
    for i, lead, dates, idx in _by_series(rows):
        zz = pd.Series(z[i] ** 2, dates.to_numpy()).reindex(idx).to_numpy()[:, None]
        k = np.sqrt(wc.faded_mean(zz, lead, SCALE_HALF_LIFE, SCALE_LEAST))[:, 0]
        k = np.clip(np.where(np.isfinite(k), k, 1.0), *SCALE_LIMITS)
        out[i] = pd.Series(k, idx).reindex(dates.to_numpy()).to_numpy()
    return out


# --- fit and predict ---

def _month_ends(first, last) -> list:
    return list(pd.date_range(pd.Timestamp(first), pd.Timestamp(last), freq="ME"))


def _keep(tab: pd.DataFrame) -> pd.DataFrame:
    cols = ["station", "date", "lead"] + sorted((set(_names("high")) | set(_names("low"))) - {"lead"}) + [p + c for p in ("h_", "l_") for c in ("t1", "obs")]
    return tab[cols].reset_index(drop=True)


def fit(forecasts: pd.DataFrame, truth: pd.DataFrame, until) -> dict:
    """The model as of the end of day `until`: the training rows (days up to `until` only) and the snapshot
    fitted on them. Nothing dated after `until` is read."""
    until = pd.Timestamp(until)
    f, t = forecasts.copy(), truth.copy()
    f["date"], t["date"] = pd.to_datetime(f["date"]), pd.to_datetime(t["date"])
    f, t = f[f["date"] <= until], t[t["date"] <= until]
    rows = _keep(table(f, t)) if len(f) else pd.DataFrame(columns=["station", "date", "lead"])
    return {"version": VERSION, "until": until, "rows": rows, "snapshot": _snapshot(rows, until) if len(rows) else None}


def _valid(model) -> bool:
    return isinstance(model, dict) and model.get("version") == VERSION and isinstance(model.get("rows"), pd.DataFrame)


def predict(model, forecasts: pd.DataFrame, truth: pd.DataFrame, refit: bool = True) -> pd.DataFrame:
    """Rule C1's daily high and low with their spread: station, date, lead, high, low, sd_high, sd_low.
    One row per station, date and lead in `forecasts`; empty where T1 has no value either.
    model=None (or anything that is not a model of this version) gives rule T1 with the rule's spread."""
    if len(forecasts) == 0:
        return pd.DataFrame(columns=COLUMNS)
    tab = table(forecasts, truth)
    n = len(tab)
    known = tab["known"].to_numpy()
    corr = {v: np.zeros(n) for v in VARIABLES}
    net_sd = {v: np.full(n, np.nan) for v in VARIABLES}
    if _valid(model):
        snaps = []
        if refit:
            mine = _keep(tab)
            pool = pd.concat([model["rows"][~model["rows"]["station"].isin(mine["station"].unique())], mine], ignore_index=True)
            for c in _month_ends(pool["date"].min(), tab["known"].max()):
                nxt = c + pd.offsets.MonthEnd(1)
                if ((tab["known"] >= c) & (tab["known"] < nxt)).any():      # a snapshot only where rows wait for it
                    s = _snapshot(pool, c)
                    if s is not None:
                        snaps.append(s)
        elif model.get("snapshot") is not None:
            snaps = [model["snapshot"]]
        for j, s in enumerate(snaps):                                         # newest snapshot dated on or before D - L - 1
            later = snaps[j + 1]["cutoff"] if j + 1 < len(snaps) else pd.Timestamp.max
            pick = (known >= s["cutoff"].to_datetime64()) & (known < np.datetime64(later))
            if pick.any():
                for v in VARIABLES:
                    corr[v][pick], net_sd[v][pick], _ = _apply(s, tab[pick], v)
    out = tab[["station", "date", "lead"]].copy()
    out["lead"] = out["lead"].astype(int)
    for v in VARIABLES:
        p = v[0] + "_"
        t1, obs = tab[p + "t1"].to_numpy(float), tab[p + "obs"].to_numpy(float)
        final = t1 + corr[v]
        rule = _rule_sd(tab, final - obs, tab[p + "sp"].to_numpy(float))
        own = net_sd[v] * _own_scale(tab, (obs - final) / net_sd[v])
        sd = np.where(np.isfinite(own), own, rule)
        out[v], out["sd_" + v] = final, np.where(np.isfinite(final), sd, np.nan)
    return wc._as_given(out[COLUMNS], forecasts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("forecasts")
    ap.add_argument("truth")
    ap.add_argument("--until", help="fit on days up to this date (default: the last observed day)")
    ap.add_argument("--out", help="write station, date, lead, high, low, sd_high, sd_low here (csv)")
    args = ap.parse_args(argv)
    f, t = pd.read_csv(args.forecasts, dtype={"station": str}), pd.read_csv(args.truth, dtype={"station": str})
    model = fit(f, t, args.until or t["date"].max())
    out = predict(model, f, t)
    if args.out:
        out.to_csv(args.out, index=False, date_format="%Y-%m-%d")
    r = wc.run(f, t).merge(out.assign(date=pd.to_datetime(out["date"])), on=["station", "date", "lead"], suffixes=("_t1", ""))
    weeks = wc.week_of(r["date"])
    for v in VARIABLES:
        for name, old in (("T1", v + "_t1"), ("live", v + "_live")):
            c = wc.compare(r[v].to_numpy(float), r[old].to_numpy(float), r[v + "_obs"].to_numpy(float), weeks)
            print(f"{v} against {name}: {c['n']:,} rows, {c['before']:.3f} to {c['after']:.3f} C, "
                  f"{c['pct']:+.2f}% ({c['pct_low95']:+.2f} to {c['pct_high95']:+.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
