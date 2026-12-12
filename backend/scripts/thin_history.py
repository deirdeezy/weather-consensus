"""Thin-history adaptive estimates, as pre-registered in docs/ALGORITHM.md
("Thin-history adaptive estimates (pre-registered 11 Dec 2026, second attempt on 2026)").

Research only; nothing here changes the app. Reads the git-ignored cache only
(no network), through backend/scripts/word_certainty.py and the sky scripts.

  uv run python backend/scripts/thin_history.py select   # 2024 to 2025 only: frozen.json, inner_*.csv
  uv run python backend/scripts/thin_history.py test     # 2026 once, with frozen.json: the results
  uv run python backend/scripts/thin_history.py posthoc  # breakdowns written after the run (not registered)
  uv run python backend/scripts/thin_history.py dry --out <dir>   # the whole report on 2025 (code check)

A. Weather-word Certainty, walk-forward: each test day from days before its
   issue day only; the place's own hit rate in the cell pulled toward the other
   place of its kind, then all other places, with weight n / (n + m) on its own
   n (recency-weighted) days; recency half-life h.
B. Sky model weights per place: habit fix (30 days) and error (60 days) per
   model, the place's own record pulled toward the other places' with
   n / (n + m), then inverse-error weights with the 2% floor and 35% cap.
C. Learning curve: each place's own history cut to 0 to 365 days.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import statistics
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import word_certainty as wc  # noqa: E402
from wxc.consensus import apply_guardrails  # noqa: E402
from wxc.nowcast import hour_key, sky_class  # noqa: E402

OUT = ROOT / "docs" / "research" / "thin_history"
EPOCH = dt.date(2024, 1, 1)
FIT_END = dt.date(2025, 12, 31)
INNER_START = dt.date(2025, 1, 1)
TEST_START = dt.date(2026, 1, 1)
TEST_END = dt.date(2026, 12, 8)
LEADS = (1, 2, 3)
TRUNC = (0, 7, 14, 30, 60, 120, 365, None)    # own days kept before the issue day; None: full history
THIN_DAYS = 60
INF = math.inf

# A
SHRINK = 20.0                 # pseudo-days for the wider levels (the first attempt's, fixed)
CLIP = (0.01, 0.99)
GRID_M_A = (5, 10, 20, 40, 80, 160, 320, INF)
GRID_H_A = (30, 60, 120, 240, 365, 730, INF)
CLIM_MIN_DAYS = 20
REL_MIN_DAYS = 100
REL_TOL = 0.05
JUDGE_MIN = 300

# B
GRID_M_B = (2, 5, 10, 20, 40, 80, 160, 320, INF)
BIAS_DAYS = 30
ERR_DAYS = 60
BIAS_MIN_OTH = 10
ERR_MIN_OTH = 20
LOCAL_ONLY_MIN = (10, 20)     # the current method: habit fix needs 10 days, error 20
MIN_MODELS = 5
MSE_FLOOR = 1e-6
BREAKS_MAX = 70.0
PLACE_TOL = 0.010             # B: no place worse than the shipped rule by more than 1.0 point
BOOT_N = 1000
SEED = 0

PLACE_IDS = ("terrace", "kitimat", "mk-bay-marina", "lakelse-lake")
STATION = {"terrace": True, "kitimat": True, "mk-bay-marina": False, "lakelse-lake": False}
KIND = {"kitimat": "coastal", "mk-bay-marina": "coastal", "terrace": "inland", "lakelse-lake": "inland"}
WORDS5 = ("sunny", "partly", "breaks", "cloudy", "wet")
AGREE = ("lt50", "50to79", "80plus")
SEASONS = ("DJF", "MAM", "JJA", "SON")
CLS3 = ("clear", "partly", "cloudy")


def mates(place: str) -> list[str]:
    """The other places of the same kind."""
    return [q for q in PLACE_IDS if q != place and KIND[q] == KIND[place]]


def other_event(place: str) -> str:
    """Which hit column other places' days count with for this target (same event at every level)."""
    return "w1" if STATION[place] else "w1_sky"


def _inf(x) -> float:
    return INF if x in (None, "inf", "infinity") else float(x)


def _label(x) -> str:
    return "inf" if math.isinf(x) else str(int(x)) if float(x).is_integer() else str(x)


# --- A: pooling (plain reference implementation) ------------------------------------------

def recency_weight(age_days, h: float):
    age = np.asarray(age_days, float)
    return np.ones_like(age) if math.isinf(h) else 0.5 ** (age / h)


def shrink(hits: float, days: float, prior: float, strength: float) -> float:
    """(hits + strength x prior) / (days + strength); the prior alone with no days or infinite strength."""
    if math.isinf(strength) or days <= 0:
        return prior
    return (hits + strength * prior) / (days + strength)


def estimate_one(hist: pd.DataFrame, target, m: float, h: float, T: int | None = None) -> float:
    """P(word comes true) for one target row, from hist rows known at its issue day.

    Plain and slow; WordArrays.predict is the fast version and must match it
    (tests/test_thin_history.py). hist: place, lead, date, word, agree, season,
    w1 (hit as scored at that place), w1_sky (sky-only hit, NaN for wet words).
    """
    place, lead, date = target["place"], int(target["lead"]), target["date"]
    issue = date - dt.timedelta(days=lead)
    newest = issue - dt.timedelta(days=1)
    d = hist[(hist["lead"] == lead) & (hist["date"] <= newest)]
    age = np.array([(newest - x).days for x in d["date"]], float)
    wt = recency_weight(age, h)

    def sums(mask, col):
        y = d[col].to_numpy(float)
        mask = mask & ~np.isnan(y)
        return float(np.sum(wt[mask] * y[mask])), float(np.sum(wt[mask]))

    ev = other_event(place)
    oth = (d["place"] != place).to_numpy()
    H, N = sums(oth, ev)
    r = H / N if N > 1e-12 else 0.5
    cell = oth.copy()
    for key in ("word", "agree", "season"):
        cell = cell & (d[key] == target[key]).to_numpy()
        H, N = sums(cell, ev)
        r = shrink(H, N, r, SHRINK)
    H, N = sums(cell & d["place"].isin(mates(place)).to_numpy(), ev)
    K = shrink(H, N, r, SHRINK)
    own = ((d["place"] == place) & (d["word"] == target["word"]) & (d["agree"] == target["agree"])
           & (d["season"] == target["season"])).to_numpy()
    if T is not None:
        own = own & (d["date"] >= issue - dt.timedelta(days=T)).to_numpy()
    H, N = sums(own, "w1")
    return float(min(CLIP[1], max(CLIP[0], shrink(H, N, K, m))))


# --- A: fast arrays ------------------------------------------------------------------------

class WordArrays:
    """Daily hit and day counts per place, lead, word, agreement band and season, with
    exponential filters so any issue day's recency-weighted sums are a lookup.

    F[i] = sum over days d <= i - 1 of lam^(i - 1 - d) x X[d]: index i is the issue day,
    so nothing from the issue day on is ever included (walk-forward).
    """

    def __init__(self, rows: pd.DataFrame, start: dt.date = EPOCH, end: dt.date | None = None):
        self.start = start
        self.D = int(max((x - start).days for x in rows["date"])) + 1
        r = rows if end is None else rows[rows["date"] <= end]
        shape = (self.D, len(PLACE_IDS), len(LEADS), len(WORDS5), len(AGREE), len(SEASONS))
        idx = self._index(r)
        self.X = {}
        for ev in ("w1", "w1_sky"):
            y = r[ev].to_numpy(float)
            ok = ~np.isnan(y)
            H, N = np.zeros(shape), np.zeros(shape)
            sel = tuple(a[ok] for a in idx)
            np.add.at(H, sel, y[ok])
            np.add.at(N, sel, 1.0)
            self.X[ev] = (H, N)
        # climatology: the place's own hits by lead and calendar month, unweighted
        cshape = (self.D, len(PLACE_IDS), len(LEADS), 12)
        y = r["w1"].to_numpy(float)
        ok = ~np.isnan(y)
        mo = np.array([x.month - 1 for x in r["date"]], int)
        Hm, Nm = np.zeros(cshape), np.zeros(cshape)
        sel = (idx[0][ok], idx[1][ok], idx[2][ok], mo[ok])
        np.add.at(Hm, sel, y[ok])
        np.add.at(Nm, sel, 1.0)
        z = np.zeros((1,) + cshape[1:])
        self.CH = np.concatenate([z, np.cumsum(Hm, axis=0)])
        self.CN = np.concatenate([z, np.cumsum(Nm, axis=0)])
        self._f: dict = {}

    def _index(self, r: pd.DataFrame, issue: bool = False):
        d = np.array([(x - self.start).days for x in r["date"]], int)
        lead = r["lead"].to_numpy().astype(int)
        if issue:
            d = d - lead
            if len(d) and (d.min() < 0 or d.max() > self.D):
                raise ValueError("issue day outside the arrays")
        p = np.array([PLACE_IDS.index(x) for x in r["place"]], int)
        w = np.array([WORDS5.index(x) for x in r["word"]], int)
        a = np.array([AGREE.index(x) for x in r["agree"]], int)
        s = np.array([SEASONS.index(x) for x in r["season"]], int)
        return d, p, lead - 1, w, a, s

    def _filtered(self, h: float):
        if h not in self._f:
            lam = 1.0 if math.isinf(h) else 0.5 ** (1.0 / h)
            out = {}
            for ev, (H, N) in self.X.items():
                FH = np.zeros((self.D + 1,) + H.shape[1:])
                FN = np.zeros_like(FH)
                for i in range(1, self.D + 1):
                    FH[i] = lam * FH[i - 1] + H[i - 1]
                    FN[i] = lam * FN[i - 1] + N[i - 1]
                out[ev] = (FH, FN)
            self._f[h] = (lam, out)
        return self._f[h]

    def wider(self, test: pd.DataFrame, h: float) -> np.ndarray:
        """K: other places (all, then the same kind), as estimate_one."""
        _, F = self._filtered(h)
        i, p, l, w, a, s = self._index(test, issue=True)
        K = np.full(len(test), np.nan)
        for pi, place in enumerate(PLACE_IDS):
            sel = p == pi
            if not sel.any():
                continue
            FH, FN = F[other_event(place)]
            others = [q for q in range(len(PLACE_IDS)) if q != pi]
            mate = [PLACE_IDS.index(q) for q in mates(place)]
            OH, ON = FH[:, others].sum(axis=1), FN[:, others].sum(axis=1)
            ii, ll, ww, aa, ss = i[sel], l[sel], w[sel], a[sel], s[sel]
            H0, N0 = OH[ii, ll].sum(axis=(1, 2, 3)), ON[ii, ll].sum(axis=(1, 2, 3))
            r = np.where(N0 > 1e-12, H0 / np.where(N0 > 1e-12, N0, 1.0), 0.5)
            for Hx, Nx in ((OH[ii, ll, ww].sum(axis=(1, 2)), ON[ii, ll, ww].sum(axis=(1, 2))),
                           (OH[ii, ll, ww, aa].sum(axis=1), ON[ii, ll, ww, aa].sum(axis=1)),
                           (OH[ii, ll, ww, aa, ss], ON[ii, ll, ww, aa, ss])):
                r = (Hx + SHRINK * r) / (Nx + SHRINK)
            MH = FH[:, mate].sum(axis=1)[ii, ll, ww, aa, ss]
            MN = FN[:, mate].sum(axis=1)[ii, ll, ww, aa, ss]
            K[sel] = (MH + SHRINK * r) / (MN + SHRINK)
        return K

    def own(self, test: pd.DataFrame, h: float, T: int | None = None):
        """The place's own weighted hits and days in the cell, the last T days before the issue day."""
        lam, F = self._filtered(h)
        i, p, l, w, a, s = self._index(test, issue=True)
        FH, FN = F["w1"]
        H, N = FH[i, p, l, w, a, s], FN[i, p, l, w, a, s]
        if T is None:
            return H, N
        if T == 0:
            return np.zeros_like(H), np.zeros_like(N)
        j = i - T
        ok = j >= 0
        jj = np.maximum(j, 0)
        decay = lam ** T
        return (H - np.where(ok, decay * FH[jj, p, l, w, a, s], 0.0),
                N - np.where(ok, decay * FN[jj, p, l, w, a, s], 0.0))

    def predict(self, test: pd.DataFrame, m: float, h: float, T: int | None = None,
                K: np.ndarray | None = None) -> np.ndarray:
        if K is None:
            K = self.wider(test, h)
        if math.isinf(m):
            p = K
        else:
            H, N = self.own(test, h, T)
            p = (H + m * K) / (N + m)
        return np.clip(p, *CLIP)

    def climatology(self, test: pd.DataFrame) -> np.ndarray:
        """The place's own hit rate by lead and calendar month before the issue day
        (place and lead if the month has fewer than 20 days)."""
        i, p, l, *_ = self._index(test, issue=True)
        mo = test["month"].to_numpy().astype(int) - 1
        H, N = self.CH[i, p, l, mo], self.CN[i, p, l, mo]
        Ha, Na = self.CH[i, p, l].sum(axis=1), self.CN[i, p, l].sum(axis=1)
        return np.where(N >= CLIM_MIN_DAYS, H / np.maximum(N, 1.0),
                        np.where(Na > 0, Ha / np.maximum(Na, 1.0), np.nan))


# --- B: pooled habit fix and error ------------------------------------------------------------

def combine(n_loc, v_loc, v_oth, m: float, local_min: float = 1):
    """(n x local + m x others) / (n + m); one part alone if the other is missing."""
    n = np.asarray(n_loc, float)
    vl = np.asarray(v_loc, float)
    vo = np.asarray(v_oth, float)
    loc_ok = (n >= local_min) & ~np.isnan(vl)
    oth_ok = ~np.isnan(vo)
    vl0, vo0 = np.where(loc_ok, vl, 0.0), np.where(oth_ok, vo, 0.0)
    if math.isinf(m):
        both = vo0
    else:
        both = (n * vl0 + m * vo0) / np.where(n + m > 0, n + m, 1.0)
    return np.where(loc_ok & oth_ok, both, np.where(loc_ok, vl0, np.where(oth_ok, vo0, np.nan)))


def _nanmean_rows(x: np.ndarray):
    n = (~np.isnan(x)).sum(axis=1)
    s = np.where(np.isnan(x), 0.0, x).sum(axis=1)
    return np.where(n > 0, s / np.maximum(n, 1), np.nan), n


def habit_and_error_ref(E_loc: np.ndarray, E_oths: list, i: int, T: int | None, m: float,
                        local_min=(1, 1), use_others: bool = True):
    """Habit fix b and error mse per model for one issue day index i (plain version).

    E arrays are (models, days) of model minus truth, NaN where missing. Windows end
    at day i - 1. The place's own days are cut to the T days before i.
    """
    lo30, lo60 = max(i - BIAS_DAYS, 0), max(i - ERR_DAYS, 0)
    tl = 0 if T is None else max(i - T, 0)
    a30, a60 = max(lo30, tl), max(lo60, tl)
    J = E_loc.shape[0]
    b_loc, n30 = _nanmean_rows(E_loc[:, a30:i])
    b_oth = np.full(J, np.nan)
    if use_others and E_oths:
        o30 = np.concatenate([e[:, lo30:i] for e in E_oths], axis=1)
        mo, no = _nanmean_rows(o30)
        b_oth = np.where(no >= BIAS_MIN_OTH, mo, np.nan)
    b = combine(n30, b_loc, b_oth, m, local_min[0])
    L60 = E_loc[:, a60:i]
    mse_loc, n60 = _nanmean_rows((L60 - b[:, None]) ** 2)
    n60 = (~np.isnan(L60)).sum(axis=1)
    mse_oth = np.full(J, np.nan)
    if use_others and E_oths:
        ss, nn = np.zeros(J), np.zeros(J)
        for e in E_oths:
            bq, nq = _nanmean_rows(e[:, lo30:i])
            for j in range(J):
                if nq[j] < BIAS_MIN_OTH:
                    continue
                v = e[j, lo60:i]
                v = v[~np.isnan(v)]
                ss[j] += float(np.sum((v - bq[j]) ** 2))
                nn[j] += len(v)
        mse_oth = np.where(nn >= ERR_MIN_OTH, ss / np.maximum(nn, 1), np.nan)
    mse = combine(n60, mse_loc, mse_oth, m, local_min[1])
    return b, mse


def _cums(E: np.ndarray):
    ok = ~np.isnan(E)
    x = np.where(ok, E, 0.0)
    z = np.zeros((E.shape[0], 1))
    return (np.concatenate([z, np.cumsum(x, axis=1)], axis=1),
            np.concatenate([z, np.cumsum(x * x, axis=1)], axis=1),
            np.concatenate([z, np.cumsum(ok, axis=1)], axis=1))


def habit_and_error(E_loc: np.ndarray, E_oths: list, issues, T: int | None, m: float,
                    local_min=(1, 1), use_others: bool = True, cums=None):
    """habit_and_error_ref for many issue days at once; returns (b, mse) shaped (days, models)."""
    i = np.asarray(issues, int)
    lo30, lo60 = np.maximum(i - BIAS_DAYS, 0), np.maximum(i - ERR_DAYS, 0)
    tl = np.zeros_like(i) if T is None else np.maximum(i - T, 0)
    a30, a60 = np.maximum(lo30, tl), np.maximum(lo60, tl)
    cl = cums[0] if cums else _cums(E_loc)
    co = cums[1] if cums else [_cums(e) for e in E_oths]

    def win(cs, a, b):
        return cs[:, b] - cs[:, a]

    c1, c2, cn = cl
    n30 = win(cn, a30, i)
    b_loc = np.where(n30 > 0, win(c1, a30, i) / np.maximum(n30, 1), np.nan)
    b_oth = np.full_like(b_loc, np.nan)
    if use_others and co:
        S30 = sum(win(q[0], lo30, i) for q in co)
        N30 = sum(win(q[2], lo30, i) for q in co)
        b_oth = np.where(N30 >= BIAS_MIN_OTH, S30 / np.maximum(N30, 1), np.nan)
    b = combine(n30, b_loc, b_oth, m, local_min[0])
    n60 = win(cn, a60, i)
    s1, s2 = win(c1, a60, i), win(c2, a60, i)
    mse_loc = np.where((n60 > 0) & ~np.isnan(b),
                       np.maximum(s2 - 2 * b * s1 + b * b * n60, 0.0) / np.maximum(n60, 1), np.nan)
    mse_oth = np.full_like(b_loc, np.nan)
    if use_others and co:
        ss, nn = np.zeros_like(b_loc), np.zeros_like(b_loc)
        for q1, q2, qn in co:
            nq = win(qn, lo30, i)
            bq = np.where(nq >= BIAS_MIN_OTH, win(q1, lo30, i) / np.maximum(nq, 1), np.nan)
            ok = ~np.isnan(bq)
            r1, r2, rn = win(q1, lo60, i), win(q2, lo60, i), win(qn, lo60, i)
            bq0 = np.where(ok, bq, 0.0)
            ss += np.where(ok, np.maximum(r2 - 2 * bq0 * r1 + bq0 * bq0 * rn, 0.0), 0.0)
            nn += np.where(ok, rn, 0.0)
        mse_oth = np.where(nn >= ERR_MIN_OTH, ss / np.maximum(nn, 1), np.nan)
    mse = combine(n60, mse_loc, mse_oth, m, local_min[1])
    return b.T, mse.T


# --- B: the weighted word ------------------------------------------------------------------

def _word(cls: str | None, brk: bool) -> str | None:
    if cls is None:
        return None
    return "sunny" if cls == "clear" else "partly" if cls == "partly" else ("breaks" if brk else "cloudy")


def weighted_words(C, B, M, k, equal: bool = False):
    """Words from each model's daylit cloud C, habit fix B and error M, all (days, models).

    Weights 1 / M with the 2% floor and 35% cap (equal: the same models, equal weights).
    Cloud = weighted mean of C - B, clipped to 0 to 100. A cloudy day says sunny breaks
    when (weighted models) x (weighted share with raw C at 70% or less) >= k. Fewer than
    5 weighted models: None (the caller uses the shipped word). Returns (words, class
    probabilities (days, 3) from the weighted share of models in each class, n weighted).
    """
    C, B, M = (np.asarray(x, float) for x in (C, B, M))
    present = ~np.isnan(C) & ~np.isnan(B) & ~np.isnan(M)
    n_w = present.sum(axis=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if equal:
            W = pd.DataFrame(np.where(present, 1.0, np.nan))
            W = W.div(W.sum(axis=1), axis=0).to_numpy()
        else:
            W = pd.DataFrame(np.where(present, 1.0 / np.maximum(M, MSE_FLOOR), np.nan))
            W = apply_guardrails(W).to_numpy()
    fixed = C - B
    cloud = np.clip(np.nansum(W * fixed, axis=1), 0, 100)
    share = np.nansum(np.where(present, W, 0.0) * (C <= BREAKS_MAX), axis=1)
    kk = np.broadcast_to(np.asarray(k, float), n_w.shape)
    brk = n_w * share >= kk - 1e-9
    words = [None if n_w[r] < MIN_MODELS else _word(sky_class(float(cloud[r])), bool(brk[r]))
             for r in range(len(n_w))]
    fc = np.clip(fixed, 0, 100)
    probs = np.stack([np.nansum(np.where(present, W, 0.0) * cond, axis=1)
                      for cond in (fc < 30, (fc >= 30) & (fc <= 70), fc > 70)], axis=1)
    probs[n_w < MIN_MODELS] = np.nan
    return words, probs, n_w


def week_bootstrap(diff, dates, n: int = BOOT_N, seed: int = SEED):
    """95% interval of the mean difference, resampling ISO weeks (every row in a week moves together)."""
    keys = [f"{d.isocalendar()[0]}-{d.isocalendar()[1]}" for d in dates]
    codes = pd.factorize(pd.Series(keys))[0]
    diff = np.asarray(diff, float)
    sums, cnts = np.bincount(codes, weights=diff), np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n, len(sums)))
    stat = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return float(np.percentile(stat, 2.5)), float(np.percentile(stat, 97.5))


# --- data -------------------------------------------------------------------------------------

def word_rows() -> pd.DataFrame:
    df, _ = wc.build_rows()
    return df[(df["date"] <= TEST_END)].reset_index(drop=True)


def sky_data(acm: dict) -> tuple[list, dict]:
    """Per place: GOES-18 day truth and, per lead, each model's daylit mean cloud and the shipped word."""
    import sky_backtest as sb
    import sky_experiments as se
    from wxc import hourly as hr
    from wxc import sky
    from wxc import sky_truth as st
    from wxc.daily import CLIMATE_DAY_OFFSET_H

    pool = sb.sources_cfg()["deterministic_pool"]
    cfg = {p["id"]: p for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]}
    days = [EPOCH + dt.timedelta(days=k) for k in range((TEST_END - EPOCH).days + 1)]
    D = len(days)
    out = {}
    for pid in PLACE_IDS:
        lat, lon = cfg[pid]["lat"], cfg[pid]["lon"]
        kmap = cfg[pid]["sky_breaks_k"]
        tc, tw, tcls, tsun = np.full(D, np.nan), [None] * D, [None] * D, [None] * D
        keys_day, keys24 = [], []
        for di, day in enumerate(days):
            r = st.goes_day(acm.get(pid, {}), lat, lon, day)
            if r is not None:
                tc[di], tw[di], tcls[di], tsun[di] = r["cloud"], r["word"], r["cls"], bool(r["sun"])
            keys_day.append([hour_key(t) for t in sky.local_day_times(lat, lon, day, sky.BREAKS_MIN_ELEV)])
            start = dt.datetime.combine(day, dt.time(0)) - dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)
            keys24.append([hour_key(start + dt.timedelta(hours=h)) for h in range(24)])
        leads = {}
        for lead in LEADS:
            cloud = {}
            for mdl in pool:
                s = se.load_series(sb.CACHE / "om" / f"{pid}__{mdl}.json", ["cloud_cover"], [lead])
                cloud[mdl] = {x: v for x, v in s.get(("cloud_cover", lead), {}).items() if v is not None}
            sources = {mdl: {"cloud": cloud[mdl], "precip": {}, "snowfall": {}} for mdl in pool}
            C = np.full((len(pool), D), np.nan)
            s_word, s_probs = [None] * D, np.full((D, 3), np.nan)
            for di, day in enumerate(days):
                keys = keys_day[di]
                if not keys:
                    continue
                for j, mdl in enumerate(pool):
                    vals = [cloud[mdl][x] for x in keys if x in cloud[mdl]]
                    if vals and len(vals) * 2 >= len(keys):
                        C[j, di] = sum(vals) / len(vals)
                if (~np.isnan(C[:, di])).sum() < MIN_MODELS:
                    continue
                cls_b = hr.day_condition(sources, day, 0, None, None)["class"]
                if cls_b is None:
                    continue
                n_b, used_b = sky.breaks_count(sources, day, lat, lon, pool)
                s_word[di] = _word(cls_b, sky.sunny_breaks(cls_b, n_b, used_b, kmap[str(lead)]))
                c24 = []
                for mdl in pool:
                    v = [cloud[mdl][x] for x in keys24[di] if x in cloud[mdl]]
                    if len(v) >= 20:
                        c24.append(sky_class(sum(v) / len(v)))
                s_probs[di] = [c24.count(c) / len(c24) for c in CLS3]
            leads[lead] = {"C": C, "S_word": s_word, "S_probs": s_probs, "k": kmap[str(lead)]}
        out[pid] = {"truth_cloud": tc, "truth_word": tw, "truth_cls": tcls, "truth_sun": tsun, "leads": leads}
    return days, out


def mask_sky(days: list, data: dict, end: dt.date) -> dict:
    """A copy with every truth, forecast and shipped word after `end` removed."""
    cut = np.array([d > end for d in days])
    out = {}
    for pid, v in data.items():
        tc = v["truth_cloud"].copy()
        tc[cut] = np.nan
        nv = {"truth_cloud": tc, "leads": {}}
        for key in ("truth_word", "truth_cls", "truth_sun"):
            nv[key] = [None if c else x for x, c in zip(v[key], cut)]
        for lead, lv in v["leads"].items():
            C = lv["C"].copy()
            C[:, cut] = np.nan
            sp = lv["S_probs"].copy()
            sp[cut] = np.nan
            nv["leads"][lead] = {"C": C, "S_word": [None if c else x for x, c in zip(lv["S_word"], cut)],
                                 "S_probs": sp, "k": lv["k"]}
        out[pid] = nv
    return out


# --- B: evaluation ---------------------------------------------------------------------------

class SkyEval:
    """Every B method on the test days of one window, reusing cumulative sums."""

    def __init__(self, days: list, data: dict, start: dt.date, end: dt.date):
        self.days, self.data = days, data
        self.cases = []      # (place, lead, test day indices)
        self.cums = {}
        dates = np.array(days)
        for pid in PLACE_IDS:
            v = data[pid]
            for lead in LEADS:
                lv = v["leads"][lead]
                td = [di for di, d in enumerate(dates) if start <= d <= end
                      and v["truth_word"][di] is not None and lv["S_word"][di] is not None]
                self.cases.append((pid, lead, np.array(td, int)))
                E = lv["C"] - v["truth_cloud"][None, :]
                self.cums[(pid, lead)] = (E, _cums(E))

    def run(self, method: str, m: float = INF, T: int | None = None) -> pd.DataFrame:
        rows = []
        for pid, lead, td in self.cases:
            if not len(td):
                continue
            v, lv = self.data[pid], self.data[pid]["leads"][lead]
            s_words = [lv["S_word"][d] for d in td]
            s_probs = lv["S_probs"][td]
            if method == "S":
                words, probs, n_w = s_words, s_probs, np.full(len(td), -1)
                fell = np.zeros(len(td), bool)
            else:
                E, cl = self.cums[(pid, lead)]
                others = [q for q in PLACE_IDS if q != pid]
                co = [self.cums[(q, lead)][1] for q in others]
                Eo = [self.cums[(q, lead)][0] for q in others]
                issues = td - lead
                if method == "W_local":
                    B, M = habit_and_error(E, Eo, issues, T, 0.0, LOCAL_ONLY_MIN, False, (cl, co))
                else:
                    B, M = habit_and_error(E, Eo, issues, T, m, (1, 1), True, (cl, co))
                w, probs, n_w = weighted_words(lv["C"][:, td].T, B, M, lv["k"], equal=(method == "E"))
                fell = np.array([x is None for x in w])
                words = [s if x is None else x for x, s in zip(w, s_words)]
                probs = np.where(fell[:, None], s_probs, probs)
            for r, d in enumerate(td):
                tw = v["truth_word"][d]
                tcls = v["truth_cls"][d]
                y = np.array([1.0 if c == tcls else 0.0 for c in CLS3])
                wcls = {"sunny": "clear", "partly": "partly"}.get(words[r], "cloudy")
                rows.append({"place": pid, "lead": lead, "date": self.days[d], "word": words[r],
                             "truth": tw, "right": float(words[r] == tw), "cls_right": float(wcls == tcls),
                             "brier3": float(np.sum((probs[r] - y) ** 2)), "breaks": words[r] == "breaks",
                             "sun": bool(v["truth_sun"][d]), "fallback": bool(fell[r])})
        return pd.DataFrame(rows)


# --- select (2024 to 2025 only) -----------------------------------------------------------------

def select_a(rows: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    fit = rows[rows["date"] <= FIT_END].reset_index(drop=True)
    arr = WordArrays(fit, end=FIT_END)
    test = fit[fit["date"] >= INNER_START].reset_index(drop=True)
    y = test["w1"].to_numpy(float)
    recs = []
    for h in GRID_H_A:
        K = arr.wider(test, h)
        for T in TRUNC:
            H, N = arr.own(test, h, T)
            for m in GRID_M_A:
                p = np.clip(K if math.isinf(m) else (H + m * K) / (N + m), *CLIP)
                recs.append({"h": _label(h), "m": _label(m), "T": "full" if T is None else T,
                             "brier": float(np.mean((p - y) ** 2)), "days": len(y)})
    G = pd.DataFrame(recs)
    mean = G.groupby(["h", "m"]).brier.mean().reset_index()
    mean["h_f"], mean["m_f"] = mean.h.map(_inf), mean.m.map(_inf)
    best = mean.sort_values(["brier", "m_f", "h_f"], ascending=[True, False, False]).iloc[0]
    G = G.merge(mean[["h", "m", "brier"]].rename(columns={"brier": "mean_brier_8_lengths"}), on=["h", "m"])
    return {"m": best.m, "h": best.h, "mean_brier_8_lengths": round(float(best.brier), 6),
            "inner_test_days": int(len(y))}, G


def select_b(days: list, data: dict) -> tuple[dict, pd.DataFrame]:
    ev = SkyEval(days, mask_sky(days, data, FIT_END), INNER_START, FIT_END)
    recs = []
    for m in GRID_M_B:
        for T in TRUNC:
            R = ev.run("W_pool", m, T)
            recs.append({"m": _label(m), "T": "full" if T is None else T, "right": float(R.right.mean()),
                         "days": len(R)})
    G = pd.DataFrame(recs)
    mean = G.groupby("m").right.mean().reset_index()
    mean["m_f"] = mean.m.map(_inf)
    best = mean.sort_values(["right", "m_f"], ascending=[False, False]).iloc[0]
    G = G.merge(mean[["m", "right"]].rename(columns={"right": "mean_right_8_lengths"}), on="m")
    return {"m": best.m, "mean_four_words_right_8_lengths": round(float(best.right), 6),
            "inner_test_days": int(G.days.iloc[0])}, G


# --- test (one window) ----------------------------------------------------------------------------

def _tl(T) -> str:
    return "full" if T is None else str(T)


def run_a(rows: pd.DataFrame, m: float, h: float, start: dt.date, end: dt.date) -> dict:
    data = rows[rows["date"] <= end].reset_index(drop=True)
    arr = WordArrays(data, end=end)
    test = data[data["date"] >= start].reset_index(drop=True)
    K = arr.wider(test, h)
    test["p"] = arr.predict(test, m, h, None, K)
    test["p_wider"] = np.clip(K, *CLIP)
    test["p_clim"] = arr.climatology(test)
    cells = wc.fit_cells(data[data["date"] < start], "w1")
    test["p_first"] = [wc.predict(cells, r) for _, r in test.iterrows()]
    for T in TRUNC[:-1]:
        test[f"p_T{T}"] = arr.predict(test, m, h, T, K)
    y = test["w1"].to_numpy(float)

    def bri(col, g):
        return float(np.mean((g[col].to_numpy(float) - g["w1"].to_numpy(float)) ** 2))

    summ = []
    for scope in list(PLACE_IDS) + ["pooled"]:
        g0 = test if scope == "pooled" else test[test.place == scope]
        for lead in ("all",) + LEADS:
            g = g0 if lead == "all" else g0[g0.lead == lead]
            if not len(g):
                continue
            summ.append({"scope": scope, "lead": lead, "test_days": len(g), "came_true": g.w1.mean(),
                         "said": g.p.mean(), "brier": bri("p", g), "said_wider": g.p_wider.mean(),
                         "brier_wider": bri("p_wider", g), "brier_clim": bri("p_clim", g),
                         "said_first": g.p_first.mean(), "brier_first": bri("p_first", g),
                         "thin": len(g) < THIN_DAYS})
    S = pd.DataFrame(summ)
    rel = []
    for col, name in (("p", "adaptive"), ("p_wider", "wider only"), ("p_first", "first attempt")):
        R = wc.reliability(test[col], y)
        rel.append(R.assign(estimate=name, scope="pooled"))
    for pl in PLACE_IDS:
        g = test[test.place == pl]
        rel.append(wc.reliability(g.p, g.w1).assign(estimate="adaptive", scope=pl))
    Rl = pd.concat(rel)
    curve = []
    for T in TRUNC:
        col = "p" if T is None else f"p_T{T}"
        for scope in list(PLACE_IDS) + ["pooled"]:
            g = test if scope == "pooled" else test[test.place == scope]
            curve.append({"own_days": _tl(T), "scope": scope, "test_days": len(g), "said": g[col].mean(),
                          "came_true": g.w1.mean(), "brier": bri(col, g), "brier_wider": bri("p_wider", g),
                          "brier_clim": bri("p_clim", g), "thin": T is not None and T < THIN_DAYS})
    Cv = pd.DataFrame(curve)
    pooled = S[(S.scope == "pooled") & (S.lead == "all")].iloc[0]
    places = S[(S.scope != "pooled") & (S.lead == "all")]
    judged = places[places.test_days >= THIN_DAYS]
    Rp = Rl[(Rl.estimate == "adaptive") & (Rl.scope == "pooled")]
    trunc_ok = {}
    for T in TRUNC[:-1]:
        c = Cv[(Cv.scope == "pooled") & (Cv.own_days == _tl(T))].iloc[0]
        trunc_ok[_tl(T)] = bool(c.brier <= c.brier_wider)
    v = {"test_days": int(len(test)), "enough": bool(len(test) >= JUDGE_MIN),
         "reliability_ok": bool(Rp.ok.all()), "reliability_bins_judged": int(Rp.judged.sum()),
         "reliability_failing_bins": [f"{10 * b} to {10 * b + 10}%" for b in Rp[~Rp.ok].bin],
         "brier_pooled_ok": bool(pooled.brier < pooled.brier_clim),
         "places_ok": bool((judged.brier < judged.brier_clim).all()),
         "places_not_better": list(judged[judged.brier >= judged.brier_clim].scope),
         "truncation_ok": trunc_ok}
    v["pass"] = (v["enough"] and v["reliability_ok"] and v["brier_pooled_ok"] and v["places_ok"]
                 and all(trunc_ok.values()))
    return {"summary": S, "reliability": Rl, "curve": Cv, "verdict": v, "test": test}


def run_b(days: list, data: dict, m: float, start: dt.date, end: dt.date) -> dict:
    ev = SkyEval(days, mask_sky(days, data, end), start, end)
    runs = {"S": ev.run("S"), "E": ev.run("E", m), "W_all": ev.run("W_all", INF),
            "W_local": ev.run("W_local"), "W_pool": ev.run("W_pool", m)}
    for T in TRUNC[:-1]:
        runs[f"W_pool_T{T}"] = ev.run("W_pool", m, T)
    base = runs["S"]
    for k, R in runs.items():
        assert len(R) == len(base) and (R.date.values == base.date.values).all(), k
    summ = []
    for k, R in runs.items():
        for scope in list(PLACE_IDS) + ["pooled"]:
            g0 = R if scope == "pooled" else R[R.place == scope]
            for lead in ("all",) + LEADS:
                g = g0 if lead == "all" else g0[g0.lead == lead]
                if not len(g):
                    continue
                said = g[g.breaks]
                summ.append({"method": k, "scope": scope, "lead": lead, "test_days": len(g),
                             "four_words_right": g.right.mean(), "three_classes_right": g.cls_right.mean(),
                             "brier3": g.brier3.mean(), "breaks_said": len(said),
                             "breaks_sun_seen": int(said.sun.sum()), "fallback_days": int(g.fallback.sum()),
                             "thin": len(g) < THIN_DAYS})
    S = pd.DataFrame(summ)
    diff = runs["W_pool"].right.to_numpy() - base.right.to_numpy()
    lo, hi = week_bootstrap(diff, list(base.date))

    def right(k, scope="pooled"):
        return float(S[(S.method == k) & (S.scope == scope) & (S.lead == "all")].four_words_right.iloc[0])

    place_diff = {pl: right("W_pool", pl) - right("S", pl) for pl in PLACE_IDS}
    trunc_ok = {_tl(T): bool(right(f"W_pool_T{T}") >= right("W_all")) for T in TRUNC[:-1]}
    v = {"test_days": int(len(base)), "pooled_gain": float(diff.mean()), "interval_95": [lo, hi],
         "gain_ok": bool(lo > 0), "place_gain": place_diff,
         "places_ok": bool(all(d >= -PLACE_TOL - 1e-12 for d in place_diff.values())),
         "truncation_ok": trunc_ok}
    v["pass"] = v["gain_ok"] and v["places_ok"] and all(trunc_ok.values())
    curve = []
    for T in TRUNC:
        k = "W_pool" if T is None else f"W_pool_T{T}"
        for scope in list(PLACE_IDS) + ["pooled"]:
            curve.append({"own_days": _tl(T), "scope": scope, "right": right(k, scope),
                          "right_w_all": right("W_all", scope), "right_shipped": right("S", scope),
                          "thin": T is not None and T < THIN_DAYS})
    return {"summary": S, "curve": pd.DataFrame(curve), "verdict": v}


# --- output -------------------------------------------------------------------------------------

def _p(x) -> str:
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.1f}%"


def _md(head, rows) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
        ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


NAMES_B = {"S": "Shipped rule", "E": "Equal weights (pooled habit fix)", "W_all": "Other places' weights only",
           "W_local": "Own record only (current method)", "W_pool": "Pooled weights (chosen m)"}


def write_outputs(out: Path, frozen: dict, A: dict, Bres: dict, start: dt.date, end: dt.date) -> None:
    out.mkdir(parents=True, exist_ok=True)
    A["summary"].round(4).to_csv(out / "a_summary.csv", index=False)
    A["reliability"].round(4).to_csv(out / "a_reliability.csv", index=False)
    A["curve"].round(4).to_csv(out / "a_learning_curve.csv", index=False)
    Bres["summary"].round(4).to_csv(out / "b_summary.csv", index=False)
    Bres["curve"].round(4).to_csv(out / "b_learning_curve.csv", index=False)
    verdicts = {"A": A["verdict"], "B": Bres["verdict"], "frozen": frozen,
                "window": [start.isoformat(), end.isoformat()]}
    (out / "verdicts.json").write_text(json.dumps(verdicts, indent=2, default=float) + "\n")
    va, vb = A["verdict"], Bres["verdict"]
    S, Cv, Rl = A["summary"], A["curve"], A["reliability"]
    L = ["# Thin-history adaptive estimates: results (run by `backend/scripts/thin_history.py`)", "",
         "Pre-registered in `docs/ALGORITHM.md`, \"Thin-history adaptive estimates (pre-registered 11 Dec 2026, "
         "second attempt on 2026)\". Second attempt on 2026: the first weather-word test already used 2026, so a "
         "pass here is a candidate to re-check on 2027, not a result to ship. Every number below is written by the "
         f"script; test window {start} to {end}, leads 1 to 3 together unless stated. Settings chosen on 2024 to "
         f"2025 only (`frozen.json`): A m {frozen['A']['m']}, h {frozen['A']['h']} days; B m {frozen['B']['m']}. "
         "\"thin\" = under 60 days (test days, or the place's own history in the learning curve).", "",
         "## Verdict", ""]
    L += _md(["Test", "Part", "Result"], [
        ["A", "Reliability, every pooled bin with 100+ days within 5 points",
         "ok" if va["reliability_ok"] else "fail: " + ", ".join(va["reliability_failing_bins"])],
        ["A", "Brier lower than climatology, pooled", "ok" if va["brier_pooled_ok"] else "fail"],
        ["A", "Brier lower than climatology at every place",
         "ok" if va["places_ok"] else "fail: " + ", ".join(va["places_not_better"])],
        ["A", "No worse than wider-only at every truncation",
         "ok" if all(va["truncation_ok"].values()) else
         "fail at " + ", ".join(k for k, x in va["truncation_ok"].items() if not x) + " days"],
        ["A", "Overall", "PASS" if va["pass"] else "FAIL"],
        ["B", f"Pooled gain over the shipped rule {100 * vb['pooled_gain']:+.1f} points, 95% interval "
              f"{100 * vb['interval_95'][0]:+.1f} to {100 * vb['interval_95'][1]:+.1f}",
         "ok" if vb["gain_ok"] else "fail"],
        ["B", "No place worse by more than 1.0 point",
         "ok" if vb["places_ok"] else "fail: " + ", ".join(f"{k} {100 * d:+.1f}" for k, d in vb["place_gain"].items()
                                                         if d < -PLACE_TOL)],
        ["B", "No worse than other places' weights at every truncation",
         "ok" if all(vb["truncation_ok"].values()) else
         "fail at " + ", ".join(k for k, x in vb["truncation_ok"].items() if not x) + " days"],
        ["B", "Overall", "PASS" if vb["pass"] else "FAIL"]])
    L += ["", "## A. Weather-word Certainty, per place and pooled (full history, leads 1 to 3)", ""]
    rows = []
    for _, r in S[S.lead == "all"].iterrows():
        rows.append([r.scope, r.test_days, _p(r.said), _p(r.came_true), f"{r.brier:.4f}", f"{r.brier_wider:.4f}",
                     f"{r.brier_clim:.4f}", f"{r.brier_first:.4f}", "thin" if r.thin else ""])
    L += _md(["Place", "Test days", "Said (mean)", "Came true", "Brier", "Brier wider only", "Brier climatology",
              "Brier first attempt", ""], rows)
    L += ["", "Per lead: `a_summary.csv`.", "", "## A. Reliability, pooled (10-point bins; judged with 100+ test days)",
          ""]
    rows = []
    for _, r in Rl[Rl.scope == "pooled"].iterrows():
        rows.append([r.estimate, f"{10 * r.bin} to {10 * r.bin + 10}%", r.days, _p(r.said), _p(r.came_true),
                     f"{100 * r.gap:+.1f}",
                     (("ok" if r.ok else "fail") if r.judged else "not judged") if r.estimate == "adaptive" else
                     "reference", "thin" if r.days < THIN_DAYS else ""])
    L += _md(["Estimate", "Bin", "Test days", "Said", "Came true", "Gap (points)", "Judged", ""], rows)
    L += ["", "Per place reliability: `a_reliability.csv`.", "",
          "## C. Learning curve, A (Brier; the place's own days cut to the last N before each issue day)", ""]
    head = ["Own days"] + [f"{pl}" for pl in PLACE_IDS] + ["pooled", "pooled wider only", "pooled climatology", ""]
    rows = []
    for T in TRUNC:
        c = Cv[Cv.own_days == _tl(T)]
        get = {r.scope: r for _, r in c.iterrows()}
        rows.append([_tl(T)] + [f"{get[pl].brier:.4f}" for pl in PLACE_IDS] + [
            f"{get['pooled'].brier:.4f}", f"{get['pooled'].brier_wider:.4f}", f"{get['pooled'].brier_clim:.4f}",
            "thin" if T is not None and T < THIN_DAYS else ""])
    L += _md(head, rows)
    Sb, Cb = Bres["summary"], Bres["curve"]
    L += ["", "## B. Sky words, per place and pooled (four words right, leads 1 to 3)", ""]
    rows = []
    for k in ("S", "E", "W_all", "W_local", "W_pool"):
        g = Sb[(Sb.method == k) & (Sb.lead == "all")].set_index("scope")
        rows.append([NAMES_B[k]] + [_p(g.loc[pl].four_words_right) for pl in PLACE_IDS + ("pooled",)] + [
            _p(g.loc["pooled"].three_classes_right), f"{g.loc['pooled'].brier3:.3f}",
            f"{g.loc['pooled'].breaks_said} ({_p(g.loc['pooled'].breaks_sun_seen / g.loc['pooled'].breaks_said if g.loc['pooled'].breaks_said else None)})",
            int(g.loc["pooled"].fallback_days)])
    L += _md(["Method"] + list(PLACE_IDS) + ["pooled", "Pooled three classes right", "Pooled Brier (3 classes)",
                                             "Sunny breaks said (sun seen)", "Fallback days"], rows)
    days_b = Sb[(Sb.method == "S") & (Sb.lead == "all")].set_index("scope").test_days
    L += ["", "Test days: " + ", ".join(f"{pl} {int(days_b[pl])}" for pl in PLACE_IDS + ("pooled",))
          + ". Per lead: `b_summary.csv`. Fallback days: fewer than 5 weighted models, so the shipped word is used.",
          "", "## C. Learning curve, B (four words right)", ""]
    rows = []
    for T in TRUNC:
        c = Cb[Cb.own_days == _tl(T)].set_index("scope")
        rows.append([_tl(T)] + [_p(c.loc[pl].right) for pl in PLACE_IDS + ("pooled",)] + [
            _p(c.loc["pooled"].right_w_all), _p(c.loc["pooled"].right_shipped),
            "thin" if T is not None and T < THIN_DAYS else ""])
    L += _md(["Own days"] + list(PLACE_IDS) + ["pooled", "pooled other places' weights", "pooled shipped", ""], rows)
    L += ["", "Truth: GOES-18 clear sky mask (NOAA open data); station precipitation: Environment and Climate "
          "Change Canada. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). MK Bay Marina and Lakelse Lake: "
          "sky words only in A (no precipitation truth yet). B scores the sky word on every day, wet or dry.", ""]
    (out / "results.md").write_text("\n".join(L))


def _frozen_path(out: Path) -> Path:
    return out / "frozen.json"


def cmd_select(out: Path) -> None:
    t0 = time.perf_counter()
    import sky_experiments as se
    rows = word_rows()
    rows = rows[rows["date"] <= FIT_END].reset_index(drop=True)      # 2026 removed before anything else
    acm, _ = se.goes_samples()
    days, data = sky_data(acm)
    data = mask_sky(days, data, FIT_END)
    a, GA = select_a(rows)
    b, GB = select_b(days, data)
    out.mkdir(parents=True, exist_ok=True)
    GA.round(6).to_csv(out / "inner_A.csv", index=False)
    GB.round(6).to_csv(out / "inner_B.csv", index=False)
    frozen = {"chosen_on": f"walk-forward over {INNER_START} to {FIT_END}, history from {EPOCH}; "
                           "data after 2025-12-31 removed before selection",
              "A": a, "B": b, "generated": dt.date.today().isoformat(), "seconds": round(time.perf_counter() - t0, 1)}
    _frozen_path(out).write_text(json.dumps(frozen, indent=2) + "\n")
    print(json.dumps(frozen, indent=2))


def cmd_test(out: Path, start: dt.date, end: dt.date, frozen_from: Path) -> None:
    t0 = time.perf_counter()
    import sky_experiments as se
    frozen = json.loads(_frozen_path(frozen_from).read_text())
    rows = word_rows()
    acm, _ = se.goes_samples()
    days, data = sky_data(acm)
    A = run_a(rows, _inf(frozen["A"]["m"]), _inf(frozen["A"]["h"]), start, end)
    Bres = run_b(days, data, _inf(frozen["B"]["m"]), start, end)
    write_outputs(out, frozen, A, Bres, start, end)
    print((out / "results.md").read_text())
    print("seconds", round(time.perf_counter() - t0, 1))


CHANCE_DRAWS = 2000


def chance_pass_rate(p, draws: int = CHANCE_DRAWS, seed: int = SEED) -> float:
    """Share of simulated years in which outcomes drawn from p itself (a perfectly calibrated
    estimate, by construction) pass the 5-point reliability rule on the same days."""
    rng = np.random.default_rng(seed)
    p = np.asarray(p, float)
    passes = 0
    for _ in range(draws):
        y = (rng.random(len(p)) < p).astype(float)
        passes += bool(wc.reliability(p, y).ok.all())
    return passes / draws


def cmd_posthoc(out: Path) -> None:
    """Breakdowns of the 2026 run, after it: not pre-registered, they do not change the verdicts."""
    import sky_experiments as se
    frozen = json.loads(_frozen_path(OUT).read_text())
    mA, hA, mB = _inf(frozen["A"]["m"]), _inf(frozen["A"]["h"]), _inf(frozen["B"]["m"])
    rows = word_rows()
    A = run_a(rows, mA, hA, TEST_START, TEST_END)
    t = A["test"].copy()
    t["bin"] = np.minimum((t.p * 10).astype(int), 9)
    t["station"] = t.place.map(STATION)
    words = t.groupby(["station", "word"]).agg(test_days=("w1", "size"), said=("p", "mean"),
                                               came_true=("w1", "mean")).reset_index()
    fit = rows[rows["date"] <= FIT_END]
    shift = (fit.groupby(["place", "word"]).w1.agg(fit_days="size", fit_came_true="mean")
             .join(t.groupby(["place", "word"]).w1.agg(test_days="size", test_came_true="mean")).reset_index())
    Rl = A["reliability"]
    Rp = Rl[(Rl.estimate == "adaptive") & (Rl.scope == "pooled")]
    failing = list(Rp[Rp.judged & ~Rp.ok].bin)
    fb = (t[t.bin.isin(failing)].groupby(["bin", "word"])
          .agg(test_days=("w1", "size"), said=("p", "mean"), came_true=("w1", "mean")).reset_index())
    rate_adaptive = chance_pass_rate(t.p)
    rate_first = chance_pass_rate(t.p_first)
    out.mkdir(parents=True, exist_ok=True)
    words.round(4).to_csv(out / "posthoc_a_words.csv", index=False)
    shift.round(4).to_csv(out / "posthoc_a_word_shift.csv", index=False)
    fb.round(4).to_csv(out / "posthoc_a_failing_bins.csv", index=False)

    acm, _ = se.goes_samples()
    days, data = sky_data(acm)
    recs = []
    for year, (s, e) in (("2026", (TEST_START, TEST_END)), ("2025", (INNER_START, FIT_END))):
        ev = SkyEval(days, mask_sky(days, data, e), s, e)
        S_, E_ = ev.run("S"), ev.run("E", mB)
        assert (S_.date.values == E_.date.values).all()
        for scope in list(PLACE_IDS) + ["pooled"]:
            for lead in ("all",) + LEADS:
                sel = np.ones(len(S_), bool) if scope == "pooled" else np.array(S_.place == scope, bool)
                if lead != "all":
                    sel = sel & np.array(S_.lead == lead, bool)
                d = E_.right.to_numpy()[sel] - S_.right.to_numpy()[sel]
                lo, hi = week_bootstrap(d, list(S_.date[sel]))
                recs.append({"year": year, "scope": scope, "lead": lead, "test_days": int(sel.sum()),
                             "shipped": S_.right[sel].mean(), "equal_weights_habit_fix": E_.right[sel].mean(),
                             "gain": d.mean(), "lo95": lo, "hi95": hi})
    EB = pd.DataFrame(recs)
    EB.round(4).to_csv(out / "posthoc_b_equal_weights.csv", index=False)

    L = ["# Thin-history estimates: post hoc breakdowns (run by `backend/scripts/thin_history.py posthoc`)", "",
         "Written after the one 2026 run. Not pre-registered: these explain the failures and suggest what to "
         "pre-register next; they do not change any verdict in `results.md`.", "",
         "## A. Why reliability failed", "",
         f"- Chance check: if the estimate were perfectly calibrated (outcomes drawn from its own 2026 "
         f"probabilities, {CHANCE_DRAWS} simulated years, seed {SEED}), it would pass the 5-point rule in "
         f"{_p(rate_adaptive)} of years (the first attempt's estimate on the same days: {_p(rate_first)}). "
         "The rule is strict for 100 to 300-day bins, but the real misses are far outside chance.", "",
         "Failing bins by word (2026):", ""]
    L += _md(["Bin", "Word", "Test days", "Said", "Came true"],
             [[f"{10 * r.bin} to {10 * r.bin + 10}%", r.word, r.test_days, _p(r.said), _p(r.came_true)]
              for _, r in fb.iterrows()])
    L += ["", "Came true by place and word, fit years (2024 to 2025) against 2026:", ""]
    L += _md(["Place", "Word", "Fit days", "Fit came true", "2026 days", "2026 came true"],
             [[r.place, r.word, r.fit_days, _p(r.fit_came_true), r.test_days, _p(r.test_came_true)]
              for _, r in shift.iterrows()])
    L += ["", "By word, station places (with the gauge's dry check) and the others (2026):", ""]
    L += _md(["Station", "Word", "Test days", "Said", "Came true"],
             [["yes" if r.station else "no", r.word, r.test_days, _p(r.said), _p(r.came_true)]
              for _, r in words.iterrows()])
    L += ["", "## B. Equal weights after the pooled habit fix against the shipped rule", "",
          f"A reference method in B (not a candidate in the pass rule). Same days and truth as B; habit fix "
          f"pooled with m {frozen['B']['m']}. 2025 is inside the years m was chosen on (for the pooled weights, "
          "not for this method), so it is a second look, not a clean test. Week-block bootstrap, 1,000 draws.", ""]
    rows_md = []
    for _, r in EB[EB.lead == "all"].iterrows():
        rows_md.append([r.year, r.scope, r.test_days, _p(r.shipped), _p(r.equal_weights_habit_fix),
                        f"{100 * r.gain:+.1f}", f"{100 * r.lo95:+.1f} to {100 * r.hi95:+.1f}"])
    L += _md(["Year", "Place", "Test days", "Shipped", "Equal weights + habit fix", "Gain (points)",
              "95% interval"], rows_md)
    L += ["", "Per lead: `posthoc_b_equal_weights.csv`.", ""]
    (out / "posthoc.md").write_text("\n".join(L))
    print((out / "posthoc.md").read_text())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("select", "test", "dry", "posthoc"))
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    if args.cmd == "select":
        cmd_select(args.out)
    elif args.cmd == "test":
        cmd_test(args.out, TEST_START, TEST_END, OUT)
    elif args.cmd == "posthoc":
        cmd_posthoc(args.out)
    else:
        # dry run of the whole report on the inner year (2025, data to 31 Dec 2025): checks the code
        # paths without scoring a single 2026 day
        cmd_test(args.out, INNER_START, FIT_END, OUT)


if __name__ == "__main__":
    main()
