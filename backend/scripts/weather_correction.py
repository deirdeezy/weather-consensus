"""Rule T1: a faded habit fix and a weather-day correction for the daily high and low.

Research only; nothing here changes the app. Python 3.12, numpy and pandas only, no network.

  uv run python backend/scripts/weather_correction.py forecasts.csv.gz truth.csv.gz --out predictions.csv
  uv run python backend/scripts/weather_correction.py forecasts.csv.gz truth.csv.gz --report

The live method (wxc/consensus.temperature_consensus with joint=True: each source less its
30-day average miss, rule R1 shares from the 60-day pair matrix, 2% floor and 35% cap) makes
the same correction on a clear calm night as on a windy wet one. Rule T1 keeps the live
shares and changes two things, every setting frozen:

A. Faded habit. Each source's habit is the average of its misses already known at issue
   time, a day weighing 0.5 ** (age / 20 days), in place of the flat 30 days.
B. Weather-day correction. Per variable and lead, a small ridge regression of the step A
   consensus's own miss on six values known at issue time: cloud, wind, humidity and
   log(1 + rain) (each the median of the sources, minus its own faded average at that
   station), the forecast change from the last observed day, and how far the sources
   disagree (minus its faded average). One pooled set of slopes over all stations given,
   plus each station's own offsets from them, both shrunk. No constant term: the habit
   fix already holds the average.

No look-ahead: a forecast for day D at lead L was made on day D - L. Everything fitted for
it (habits, shares, faded averages, slopes) uses target days up to D - L - 1 only, and of
day D only its own forecasts at lead L. tests/test_weather_correction.py proves it.

predict(forecasts, truth) returns station, date, lead, high, low: one row per station, date
and lead in `forecasts`, empty where the live method has no value either.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

# --- The live method, copied from backend/wxc/consensus.py (the test checks they agree) ---
BIAS_DAYS = 30
WEIGHT_DAYS = 60
FLOOR = 0.02
CAP = 0.35
JOINT_KEEP = 0.5
JOINT_LEAST = 20

# --- Rule T1, frozen 25 Dec 2026 before any held-back station or month was scored ---
HALF_LIFE = 20.0          # days; step A and the faded averages of step B
FADED_LEAST = 10          # days a faded average needs
SCALES = {"cloud": 30.0, "wind": 4.0, "rh": 13.0, "rain": 1.0, "change": 4.0, "spread": 1.0}
CLIP = 3.0                # scaled units
POOL_PENALTY = 300.0      # ridge penalty on the pooled slopes
STATION_PENALTY = 300.0   # ridge penalty on a station's offsets from them
LEAST_ROWS = 200          # pooled station-days before step B says anything
LARGEST = 1.5             # deg C, limit on the step B correction
VARIABLES = {"high": "tmax", "low": "tmin"}
WITHIN_C = 2.0            # the app publishes the chance that the high lands this close
COLUMNS = ["station", "date", "lead"] + [v + s for v in VARIABLES for s in ("_live", "_a", "", "_obs")]


def _trailing(x: pd.DataFrame, lead: int, days: int, least: int) -> pd.DataFrame:
    return x.shift(lead + 1).rolling(days, min_periods=least).mean()


def _guardrails(w: pd.DataFrame, iters: int = 50) -> pd.DataFrame:
    w = w.div(w.sum(axis=1), axis=0)
    for _ in range(iters):
        clipped = w.clip(lower=FLOOR, upper=CAP)
        clipped = clipped.div(clipped.sum(axis=1), axis=0)
        if np.nanmax(np.abs((clipped - w).to_numpy(dtype=float)), initial=0.0) < 1e-9:
            return clipped
        w = clipped
    return w


def _joint_matrix(R: np.ndarray) -> np.ndarray:
    ok = np.isfinite(R)
    n = ok.T.astype(float) @ ok
    Z = np.where(ok, R, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n >= JOINT_LEAST, (Z.T @ Z) / n, np.nan)


def _joint_shares(C: np.ndarray) -> np.ndarray | None:
    if len(C) < 2 or not np.isfinite(C).all():
        return None
    C = np.where(np.eye(len(C), dtype=bool), C, JOINT_KEEP * C)
    try:
        x = np.clip(np.linalg.solve(C, np.ones(len(C))), 0, None)
    except np.linalg.LinAlgError:
        return None
    return x / x.sum() if np.isfinite(x).all() and x.sum() > 0 else None


def _joint_rows(w: pd.DataFrame, R: pd.DataFrame, lead: int) -> pd.DataFrame:
    W, E = w.to_numpy(float, copy=True), R.to_numpy(float)
    for i in range(lead + 1, len(W)):
        use = np.flatnonzero(np.isfinite(W[i]))
        stop = i - lead                                  # the last day known is i - lead - 1
        x = _joint_shares(_joint_matrix(E[max(0, stop - WEIGHT_DAYS):stop, use])) if len(use) > 1 else None
        if x is not None:
            W[i, use] = x
    return pd.DataFrame(W, w.index, w.columns)


def live_consensus(F: pd.DataFrame, obs: pd.Series, lead: int):
    """The live method for one station, lead and variable on a continuous daily index.
    Returns the consensus, the sources' disagreement and the shares (all as the live code)."""
    E = F.sub(obs, axis=0)
    bias = _trailing(E, lead, BIAS_DAYS, 10)
    mse = _trailing((E - bias).pow(2), lead, WEIGHT_DAYS, 20)
    Fbc = F - bias
    w = (1.0 / mse).where(Fbc.notna())
    w = w.div(w.sum(axis=1), axis=0)
    w = _guardrails(_joint_rows(w, E - bias, lead))
    has = w.notna().any(axis=1)
    cons = (Fbc * w).sum(axis=1).where(has)
    spread = np.sqrt((w * Fbc.sub(cons, axis=0).pow(2)).sum(axis=1)).where(has)
    return cons, spread, w


def faded_mean(X: np.ndarray, lead: int, half_life: float = HALF_LIFE, least: int = FADED_LEAST) -> np.ndarray:
    """For each row t, the average of the rows up to t - lead - 1 (the days known at issue
    time), a row weighing 0.5 ** (age in days / half_life). Missing values are skipped.
    Empty until `least` values exist. X is days by columns."""
    X = np.asarray(X, float)
    keep = 0.5 ** (1.0 / half_life)
    total, weight, count = (np.zeros(X.shape[1]) for _ in range(3))
    out = np.full(X.shape, np.nan)
    for t in range(lead + 1, len(X)):
        row = X[t - lead - 1]
        ok = np.isfinite(row)
        total = keep * total + np.where(ok, row, 0.0)
        weight = keep * weight + ok
        count = count + ok
        with np.errstate(invalid="ignore", divide="ignore"):
            out[t] = np.where(count >= least, total / weight, np.nan)
    return out


def step_a(F: pd.DataFrame, obs: pd.Series, lead: int, w: pd.DataFrame, live: pd.Series) -> np.ndarray:
    """The consensus with each source's faded habit and the live shares. Same days as the live method."""
    Fv = F.to_numpy(float)
    E = Fv - obs.to_numpy(float)[:, None]
    habit = faded_mean(E, lead)
    flat = _trailing(pd.DataFrame(E), lead, BIAS_DAYS, 10).to_numpy()
    habit = np.where(np.isfinite(habit), habit, flat)     # never missing where the live habit exists
    W = w.to_numpy(float)
    out = np.nansum(np.where(np.isfinite(W), W * (Fv - habit), 0.0), axis=1)
    return np.where(np.isfinite(live.to_numpy(float)), out, np.nan)


def walk_forward_ridge(y: np.ndarray, X: np.ndarray, lead: int, pool: np.ndarray | None = None) -> np.ndarray:
    """Step B's forecast of the miss y (days x stations) from X (days x stations x values).
    For day t only rows of days up to t - lead - 1 are used. Slopes = pooled + the station's
    own offset; `pool` marks the stations that feed the pooled slopes (all by default).
    NaN where nothing can be said."""
    T, S, P = X.shape
    ok = np.isfinite(y) & np.isfinite(X).all(axis=2)
    Xz, yz = np.where(ok[:, :, None], X, 0.0), np.where(ok, y, 0.0)
    G = np.cumsum(np.einsum("tsp,tsq->tspq", Xz, Xz), axis=0)   # station sums of x x' up to each day
    h = np.cumsum(Xz * yz[:, :, None], axis=0)
    n = np.cumsum(ok, axis=0)
    pool = np.ones(S, bool) if pool is None else np.asarray(pool, bool)
    eye = np.eye(P)
    out = np.full((T, S), np.nan)
    for t in range(lead + 1, T):
        last = t - lead - 1
        if n[last, pool].sum() < LEAST_ROWS:
            continue
        # A station's offset, given the pooled slopes b: (G + k I)^-1 (h - G b). Put back into the pooled equations.
        solved = [np.linalg.solve(G[last, s] + STATION_PENALTY * eye, np.c_[G[last, s], h[last, s]]) for s in range(S)]
        A, b = POOL_PENALTY * eye, np.zeros(P)
        for s in np.flatnonzero(pool):
            A = A + G[last, s] - G[last, s] @ solved[s][:, :P]
            b = b + h[last, s] - G[last, s] @ solved[s][:, P]
        pooled = np.linalg.solve(A, b)
        for s in range(S):
            if np.isfinite(X[t, s]).all():
                out[t, s] = X[t, s] @ (pooled + solved[s][:, P] - solved[s][:, :P] @ pooled)
    return out


def _prepare(forecasts: pd.DataFrame, truth: pd.DataFrame):
    f = forecasts.copy()
    t = truth.copy()
    f["date"] = pd.to_datetime(f["date"])
    t["date"] = pd.to_datetime(t["date"])
    for col in ("cloud", "wind", "rh", "pcp"):
        if col not in f:
            f[col] = np.nan
    days = pd.date_range(min(f["date"].min(), t["date"].min()), max(f["date"].max(), t["date"].max()), freq="D")
    return f, t, days


def run(forecasts: pd.DataFrame, truth: pd.DataFrame, pool_stations=None) -> pd.DataFrame:
    """Every step side by side: station, date, lead, then for the high and the low the live
    method (`*_live`), step A alone (`*_a`), rule T1 (`*`), and the observation (`*_obs`).
    pool_stations: stations that may feed step B's pooled slopes (for the test on unseen stations)."""
    if len(forecasts) == 0:
        return pd.DataFrame(columns=COLUMNS)
    f, t, days = _prepare(forecasts, truth)
    stations = sorted(f["station"].unique())
    leads = sorted(int(x) for x in f["lead"].unique())
    T, S = len(days), len(stations)
    pool = None if pool_stations is None else np.isin(stations, list(pool_stations))
    obs = {v: t.pivot_table(index="date", columns="station", values=col, aggfunc="first").reindex(index=days, columns=stations)
           for v, col in VARIABLES.items()}
    parts = []
    for lead in leads:
        fl = f[f["lead"] == lead]
        live = {v: np.full((T, S), np.nan) for v in VARIABLES}
        a = {v: np.full((T, S), np.nan) for v in VARIABLES}
        spread = {v: np.full((T, S), np.nan) for v in VARIABLES}
        sky = {k: np.full((T, S), np.nan) for k in ("cloud", "wind", "rh", "rain")}
        present = np.zeros((T, S), bool)
        for j, st in enumerate(stations):
            fs = fl[fl["station"] == st]
            if fs.empty:
                continue
            present[:, j] = days.isin(fs["date"])
            med = fs.groupby("date")[["cloud", "wind", "rh", "pcp"]].median().reindex(days)
            sky["cloud"][:, j], sky["wind"][:, j], sky["rh"][:, j] = med["cloud"], med["wind"], med["rh"]
            sky["rain"][:, j] = np.log1p(med["pcp"].clip(lower=0))
            for v, col in VARIABLES.items():
                F = fs.pivot_table(index="date", columns="model", values=col, aggfunc="first").reindex(days)
                cons, sp, w = live_consensus(F, obs[v][st], lead)
                live[v][:, j], spread[v][:, j] = cons, sp
                a[v][:, j] = step_a(F, obs[v][st], lead, w, cons)
        calm = {k: (x - faded_mean(x, lead)) / SCALES[k] for k, x in sky.items()}   # today against the usual
        out = {"station": np.tile(stations, T), "date": np.repeat(days, S), "lead": lead}
        for v in VARIABLES:
            o = obs[v].to_numpy(float)
            last_seen = np.full((T, S), np.nan)
            last_seen[lead + 1:] = o[:T - lead - 1]                       # the observation of day t - lead - 1
            X = np.stack([calm["cloud"], calm["wind"], calm["rh"], calm["rain"],
                          (a[v] - last_seen) / SCALES["change"],
                          (spread[v] - faded_mean(spread[v], lead)) / SCALES["spread"]], axis=2)
            X = np.clip(X, -CLIP, CLIP)
            miss = walk_forward_ridge(a[v] - o, X, lead, pool)
            final = a[v] - np.clip(np.where(np.isfinite(miss), miss, 0.0), -LARGEST, LARGEST)
            out[v + "_live"], out[v + "_a"], out[v], out[v + "_obs"] = live[v].ravel(), a[v].ravel(), final.ravel(), o.ravel()
        parts.append(pd.DataFrame(out)[present.ravel()])
    return pd.concat(parts, ignore_index=True)[COLUMNS].sort_values(["station", "date", "lead"], ignore_index=True)


def _as_given(r: pd.DataFrame, forecasts: pd.DataFrame) -> pd.DataFrame:
    """Dates come back as they were given in `forecasts` (text stays text, timestamps stay timestamps)."""
    if len(r) and not pd.api.types.is_datetime64_any_dtype(forecasts["date"]):
        given = forecasts["date"].drop_duplicates()
        r = r.assign(date=r["date"].map(dict(zip(pd.to_datetime(given), given))))
    return r


def predict(forecasts: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Rule T1's daily high and low: station, date, lead, high, low."""
    return _as_given(run(forecasts, truth)[["station", "date", "lead", "high", "low"]], forecasts)


def live(forecasts: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """The live method rebuilt on the same rows: station, date, lead, high, low."""
    r = run(forecasts, truth)
    return _as_given(r[["station", "date", "lead"]].assign(high=r["high_live"], low=r["low_live"]), forecasts)


# --- Scoring: average miss, change with a 95% interval from whole weeks drawn again ---

def week_of(dates: pd.Series) -> np.ndarray:
    """Whole weeks from Monday, numbered."""
    return ((pd.to_datetime(dates) - pd.Timestamp("2024-01-01")).dt.days // 7).to_numpy()


def compare(new: np.ndarray, old: np.ndarray, obs: np.ndarray, weeks: np.ndarray, draws: int = 10000, seed: int = 0) -> dict:
    """Average miss of `old` and `new` on the rows where both and the observation exist, the
    change in deg C and in percent, each with a 95% interval: whole weeks (every station and
    lead in them) drawn again with replacement."""
    ok = np.isfinite(new) & np.isfinite(old) & np.isfinite(obs)
    a, b = np.abs(new[ok] - obs[ok]), np.abs(old[ok] - obs[ok])
    if not ok.any():
        return {"n": 0}
    _, inv = np.unique(weeks[ok], return_inverse=True)
    d, base, n = np.bincount(inv, a - b), np.bincount(inv, b), np.bincount(inv)
    near = np.bincount(inv, (a <= WITHIN_C).astype(float) - (b <= WITHIN_C))
    pick = np.random.default_rng(seed).integers(0, len(n), (draws, len(n)))
    change, pct = d[pick].sum(1) / n[pick].sum(1), 100 * d[pick].sum(1) / base[pick].sum(1)
    within = 100 * near[pick].sum(1) / n[pick].sum(1)
    return {"n": int(ok.sum()), "weeks": len(n), "before": b.mean(), "after": a.mean(), "change": a.mean() - b.mean(),
            "low95": np.percentile(change, 2.5), "high95": np.percentile(change, 97.5),
            "pct": 100 * (a.mean() - b.mean()) / b.mean(), "pct_low95": np.percentile(pct, 2.5), "pct_high95": np.percentile(pct, 97.5),
            "within_before": 100 * (b <= WITHIN_C).mean(), "within_after": 100 * (a <= WITHIN_C).mean(),
            "within_low95": np.percentile(within, 2.5), "within_high95": np.percentile(within, 97.5)}


def marks(r: pd.DataFrame, new: str = "", old: str = "_live", draws: int = 10000) -> dict:
    """The hidden test's marks for one table from run(): per variable the pooled comparison,
    the stations, and the days with an observed low below 0 C."""
    weeks = week_of(r["date"])
    out = {}
    for v in VARIABLES:
        n, o, obs = (r[v + new].to_numpy(float), r[v + old].to_numpy(float), r[v + "_obs"].to_numpy(float))
        m = compare(n, o, obs, weeks, draws)
        per = {}
        for st, idx in r.groupby("station").indices.items():
            c = compare(n[idx], o[idx], obs[idx], weeks[idx], 200)
            if c["n"]:
                per[st] = c
        cold = (r["low_obs"] < 0).to_numpy()
        m["stations"] = per
        m["better"] = sum(c["change"] < 0 for c in per.values())
        m["worst"] = max((c["change"] for c in per.values()), default=np.nan)
        m["cold"] = compare(n[cold], o[cold], obs[cold], weeks[cold], draws)
        out[v] = m
    out["pass"] = all(out[v]["n"] and out[v]["pct"] <= -1 and out[v]["high95"] < 0 and out[v]["better"] >= 0.75 * len(out[v]["stations"])
                      and out[v]["worst"] <= 0.05 and not out[v]["cold"].get("change", 0) > 0 for v in VARIABLES)
    return out


def _line(name: str, c: dict) -> str:
    if not c.get("n"):
        return f"| {name} | 0 | | | | |"
    return (f"| {name} | {c['n']:,} | {c['before']:.3f} | {c['after']:.3f} | {c['change']:+.3f} ({c['low95']:+.3f} to {c['high95']:+.3f}) "
            f"| {c['pct']:+.2f}% ({c['pct_low95']:+.2f} to {c['pct_high95']:+.2f}) |")


def table(r: pd.DataFrame, title: str, new: str = "", old: str = "_live", draws: int = 10000) -> str:
    """Markdown: the marks for one set of rows, by variable, lead and station."""
    m = marks(r, new, old, draws)
    weeks = week_of(r["date"])
    lines = [f"### {title}", "", "| Rows | Station-lead-days | Before, C | After, C | Change, C (95%) | Change, % (95%) |", "|---|---:|---:|---:|---|---|"]
    for v in VARIABLES:
        lines.append(_line(f"**{v.title()}s, all leads**", m[v]))
        for lead in sorted(r["lead"].unique()):
            k = (r["lead"] == lead).to_numpy()
            lines.append(_line(f"{v.title()}, day {lead}", compare(r[v + new].to_numpy(float)[k], r[v + old].to_numpy(float)[k],
                                                               r[v + "_obs"].to_numpy(float)[k], weeks[k], draws)))
        lines.append(_line(f"{v.title()}s on days with a low below 0 C", m[v]["cold"]))
        for st, c in m[v]["stations"].items():
            lines.append(f"| {v.title()}, station {st} | {c['n']:,} | {c['before']:.3f} | {c['after']:.3f} | {c['change']:+.3f} | {c['pct']:+.2f}% |")
    h = m["high"]
    lines += ["", f"Stations better: highs {h['better']} of {len(h['stations'])}, lows {m['low']['better']} of {len(m['low']['stations'])}. "
              f"Worst station: highs {h['worst']:+.3f} C, lows {m['low']['worst']:+.3f} C. "
              f"Highs within {WITHIN_C:g} C: {h['within_before']:.1f}% before, {h['within_after']:.1f}% after, "
              f"change {h['within_after'] - h['within_before']:+.1f} points ({h['within_low95']:+.1f} to {h['within_high95']:+.1f}; {h['n']:,} rows, {h['weeks']} weeks). "
              f"All marks met: {'yes' if m['pass'] else 'no'}.", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("forecasts")
    ap.add_argument("truth")
    ap.add_argument("--out", help="write station, date, lead, high, low here (csv)")
    ap.add_argument("--report", action="store_true", help="print rule T1 and step A alone against the live method")
    ap.add_argument("--since", help="score target days from this date on only")
    args = ap.parse_args(argv)
    f, t = pd.read_csv(args.forecasts), pd.read_csv(args.truth)
    r = run(f, t)
    if args.out:
        r[["station", "date", "lead", "high", "low"]].to_csv(args.out, index=False, date_format="%Y-%m-%d")
    if len(r) == 0:
        return 0
    if args.report or not args.out:
        s = r[r["date"] >= pd.Timestamp(args.since)] if args.since else r
        print(table(s, "Rule T1 against the live method"))
        print(table(s, "Step A alone (faded habit) against the live method", new="_a"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
