"""Sky word for days 1 to 3, rule S2: the live word, corrected on day 1 by fitted word chances.

    predict(cloud_hourly, sky_truth, airport_cloud, coordinates) -> DataFrame place, date, lead, word

What it does (every setting is frozen in CFG; research and results in docs/research/sky_word2/REPORT.md):

1. Rebuilds the live word (live/sky_habit.py: plain mean of the models' daylit cloud after the pooled
   30-day habit fix against GOES-18, the shipped cut-offs and the shipped breaks count; the older
   shipped word when fewer than 5 models have a fix). Days 2 and 3 return this word unchanged.
2. Day 1 only: every Monday it fits, on every earlier day of every place that has a GOES-18 word,
   the chance of each of the four words from eight numbers of that day's forecast (FEATURES).
3. It then scores each word as (chance of being exactly right) minus 2 x (chance of being two or
   more steps wrong) and shows the best-scoring word, but only among the live word and its
   neighbour on the same side of the live rule's 70% line: Sunny or Partly cloudy; Cloudy with sunny
   breaks or Cloudy. The live rule's cloudy class is never changed.

No look-ahead: the fit used for target days from Monday s on, at lead L, uses only target days up to
s - L - 1 (forecasts and satellite words); the live habit fix uses days up to D - L - 1 as in the live
code. tests/test_sky_word2.py proves it by scrambling every later input.

The airport file is not used by the frozen rule: nothing learned from the airports improved the word
at the four places (REPORT.md, "What failed"). `prepare` can still read it for the research script;
station 1098941 (kept back for the one-off scoring, docs/ALGORITHM.md) is never read.

Inputs: cloud_hourly (place, model, lead, hour_utc, cloud), sky_truth (place, date, cloud, word, ...),
airport_cloud (ignored; may be None), coordinates (DataFrame with place or station, lat, lon; or a
dict name -> (lat, lon); the four starting places and the hand-out's stations are built in). Pass the
whole history: with fewer than 1,000 earlier place-days of satellite words the output is the live word.
Output words are sky_truth's tokens: sunny, partly, breaks, cloudy (DISPLAY maps them to the app's words).

Python 3.12, numpy and pandas only. No network and no file reads.
"""
from __future__ import annotations

import datetime as dt
import math
import warnings

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------- constants
POOL = ("ecmwf_ifs", "ecmwf_aifs025_single", "gfs_seamless", "gem_seamless", "icon_seamless",
        "ukmo_seamless", "jma_seamless", "cma_grapes_global", "meteofrance_seamless")
LEADS = (1, 2, 3)
WORDS = ("sunny", "partly", "breaks", "cloudy")          # the tokens of sky_truth.word, in order
DISPLAY = {"sunny": "Sunny", "partly": "Partly cloudy", "breaks": "Cloudy with sunny breaks", "cloudy": "Cloudy"}
FOUR = ("kitimat", "terrace", "lakelse-lake", "mk-bay-marina")
# config/places.json and stations.csv; used only when `coordinates` does not list a name.
KNOWN_COORDS = {"kitimat": (54.0536, -128.6336), "terrace": (54.52167, -128.6075),
                "lakelse-lake": (54.3958, -128.5236), "mk-bay-marina": (53.9806, -128.6520),
                "1021830": (49.7167, -124.9), "1026271": (50.6806, -127.3667), "1068134": (54.4683, -128.5781),
                "1100031": (49.0253, -122.36), "1108395": (49.1944, -123.1839), "1126146": (49.4625, -119.6019),
                "1163781": (50.7025, -120.4483), "1183001": (56.2381, -120.7403)}
K_SHIPPED = {"terrace": (1, 2, 2), "kitimat": (2, 2, 2), "mk-bay-marina": (2, 2, 2), "lakelse-lake": (2, 3, 3)}
K_DEFAULT = (2, 2, 2)
TERRACE_AIRPORT, TERRACE_PLACE = "1068134", "terrace"
# docs/ALGORITHM.md, "Outside look": stations kept back entirely for the one-off scoring. One of them
# is in airport_cloud.csv.gz; it is never read here, so the kept-back test stays clean.
KEPT_BACK = ("1018621", "1098941", "1152105")

# live rule (live/sky_habit.py)
MIN_ELEV, BIAS_DAYS, BIAS_MIN_OTH, M_POOL, MIN_MODELS, BREAKS_MAX = 5.0, 30, 10, 10.0, 5, 70.0
PST_H, CLIMATE_H = 8, 6

# observer terms (wxc/sky.py lists, plus fog on its own)
SKY_TERMS = {"Clear": 0, "Mainly Clear": 1, "Mostly Cloudy": 2, "Cloudy": 3}
_PRECIP = ("Rain", "Snow", "Drizzle", "Freezing Rain", "Freezing Drizzle", "Ice Pellets", "Moderate Rain",
           "Heavy Rain", "Moderate Snow", "Heavy Snow", "Moderate Freezing Rain")
_SHOWERY = ("Rain Showers", "Snow Showers", "Moderate Rain Showers", "Thunderstorms", "Snow Pellets")
_FOG = ("Fog", "Freezing Fog")
TERM_DEFAULT = (0.0, 25.0, 70.0, 100.0, 100.0, 75.0, 100.0)   # wxc/sky.py values; used until Terrace has enough pairs


# ----------------------------------------------------------------------------- sun and days
def solar_elevation(lat: float, lon: float, hour_index, epoch: dt.date):
    """Sun elevation (degrees) at HH:05 UTC for integer hours since `epoch` 00 UTC. The same NOAA
    equations as wxc/sky.py solar_elevation, vectorised."""
    h = np.asarray(hour_index)
    dates = np.datetime64(epoch) + (h // 24).astype("timedelta64[D]")
    doy = (dates - dates.astype("datetime64[Y]")).astype(int) + 1
    hour = (h % 24) + 5 / 60
    g = 2 * np.pi / 365 * (doy - 1 + (hour - 12) / 24)
    eqtime = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                       - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
            + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    ha = np.radians((hour * 60 + eqtime + 4 * lon) / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * np.sin(decl) + math.cos(la) * np.cos(decl) * np.cos(ha)
    return 90 - np.degrees(np.arccos(np.clip(cz, -1, 1)))


def term_category(term) -> int:
    """0 Clear, 1 Mainly Clear, 2 Mostly Cloudy, 3 Cloudy, 4 steady precipitation, 5 showers only,
    6 fog only, -1 when the report says nothing about the sky (NA, smoke, haze, blowing snow)."""
    if not isinstance(term, str) or term in ("", "NA"):
        return -1
    if term in SKY_TERMS:
        return SKY_TERMS[term]
    parts = [p.strip() for p in term.split(",")]
    if any(p in _PRECIP for p in parts):
        return 4
    if any(p in _SHOWERY for p in parts):
        return 5
    if any(p in _FOG for p in parts):
        return 6
    return -1


def _coords(coordinates) -> dict:
    out = dict(KNOWN_COORDS)
    if coordinates is None:
        return out
    if isinstance(coordinates, dict):
        for k, v in coordinates.items():
            if isinstance(v, dict):
                out[str(k)] = (float(v["lat"]), float(v["lon"]))
            else:
                out[str(k)] = (float(v[0]), float(v[1]))
        return out
    df = coordinates.reset_index() if "lat" in coordinates.columns else coordinates
    for col in ("place", "station", "id", "name"):
        if col in df.columns:
            for k, la, lo in zip(df[col], df["lat"], df["lon"]):
                if pd.notna(k) and pd.notna(la) and pd.notna(lo):
                    key = str(int(k)) if isinstance(k, (int, np.integer, float, np.floating)) else str(k)
                    out[key] = (float(la), float(lo))
    return out


def _hours(series, epoch: dt.date) -> np.ndarray:
    ts = pd.to_datetime(series)
    return ((ts - pd.Timestamp(epoch)) // pd.Timedelta(hours=1)).to_numpy().astype(int)


# ----------------------------------------------------------------------------- arrays
def prepare(cloud_hourly, sky_truth, airport_cloud, coordinates) -> dict:
    """Dense arrays from the four inputs. Day index d = PST local date minus the epoch date."""
    coords = _coords(coordinates)
    ch = cloud_hourly
    first = pd.to_datetime(ch["hour_utc"]).min()
    if sky_truth is not None and len(sky_truth):
        first = min(first, pd.to_datetime(sky_truth["date"]).min())
    epoch = (first - pd.Timedelta(days=2)).date()
    epoch -= dt.timedelta(days=epoch.weekday())           # day 0 is a Monday, so the weekly refits fall on Mondays
    hi = _hours(ch["hour_utc"], epoch)
    n_days = int(hi.max()) // 24 + 1
    if sky_truth is not None and len(sky_truth):
        n_days = max(n_days, int((pd.to_datetime(sky_truth["date"]).max().date() - epoch).days) + 1)
    H = (n_days + 2) * 24
    seen = list(dict.fromkeys(ch["place"].astype(str)))
    places = [p for p in seen if p in coords]
    if len(places) < len(seen):
        warnings.warn(f"no coordinates, so no words, for: {sorted(set(seen) - set(places))}")
    P, J = len(places), len(POOL)
    A = np.full((P, 3, J, H), np.nan)
    pi = ch["place"].astype(str).map({p: i for i, p in enumerate(places)}).to_numpy(float)
    ji = ch["model"].map({m: i for i, m in enumerate(POOL)}).to_numpy(float)
    li = ch["lead"].to_numpy(float) - 1
    ok = ~np.isnan(pi) & ~np.isnan(ji) & (li >= 0) & (li <= 2) & (hi >= 0) & (hi < H)
    A[pi[ok].astype(int), li[ok].astype(int), ji[ok].astype(int), hi[ok]] = ch["cloud"].to_numpy(float)[ok]

    base = np.arange(n_days)[:, None] * 24 + PST_H + np.arange(24)[None, :]      # hours of each PST day
    lit = np.stack([solar_elevation(*coords[p], base, epoch) >= MIN_ELEV for p in places]) if P else np.zeros((0, n_days, 24), bool)

    T = np.full((P, n_days), np.nan)
    W = np.full((P, n_days), -1)
    if sky_truth is not None and len(sky_truth):
        di = (pd.to_datetime(sky_truth["date"]) - pd.Timestamp(epoch)).dt.days.to_numpy()
        tp = sky_truth["place"].astype(str).map({p: i for i, p in enumerate(places)}).to_numpy(float)
        ok = ~np.isnan(tp) & (di >= 0) & (di < n_days) & sky_truth["cloud"].notna().to_numpy()
        T[tp[ok].astype(int), di[ok]] = sky_truth["cloud"].to_numpy(float)[ok]
        W[tp[ok].astype(int), di[ok]] = sky_truth["word"].map({w: i for i, w in enumerate(WORDS)}).fillna(-1).to_numpy()[ok].astype(int)

    air = None
    if airport_cloud is not None and len(airport_cloud):
        ac = airport_cloud
        st_all = ac["station"].map(lambda k: str(int(k)) if not isinstance(k, str) else k)
        stations = [s for s in dict.fromkeys(st_all) if s in coords and s not in KEPT_BACK]
        S = len(stations)
        ah = _hours(ac["hour_utc"], epoch)
        si = st_all.map({s: i for i, s in enumerate(stations)}).to_numpy(float)
        al = ac["lead"].to_numpy(float) - 1
        ok = ~np.isnan(si) & (ah >= 0) & (ah < H) & (al >= 0) & (al <= 2)
        AM = np.full((S, 3, J, H), np.nan)
        for j, mdl in enumerate(POOL):
            if mdl in ac.columns:
                AM[si[ok].astype(int), al[ok].astype(int), j, ah[ok]] = ac[mdl].to_numpy(float)[ok]
        cat = np.full((S, H), -1)
        cc = ac["report"].map(term_category).to_numpy()
        okc = ok & (cc >= 0)
        cat[si[okc].astype(int), ah[okc]] = cc[okc]
        hh = np.arange(H)
        alit = np.stack([solar_elevation(*coords[s], hh, epoch) >= MIN_ELEV for s in stations]) if S else np.zeros((0, H), bool)
        air = {"stations": stations, "AM": AM, "cat": cat, "lit": alit}
    return {"epoch": epoch, "n_days": n_days, "H": H, "places": places, "coords": coords, "A": A, "lit": lit,
            "base": base, "T": T, "W": W, "air": air}


def daylit_mean(X: np.ndarray, base: np.ndarray, lit: np.ndarray) -> np.ndarray:
    """Mean over the daylit hours of each PST day (last axis of X is hours); NaN with fewer than half."""
    V = X[..., base]                                   # [..., d, 24]
    pres = ~np.isnan(V) & lit
    n = pres.sum(-1)
    nk = lit.sum(-1)
    s = np.where(pres, V, 0.0).sum(-1)
    return np.where((n > 0) & (n * 2 >= nk), s / np.maximum(n, 1), np.nan)


# ----------------------------------------------------------------------------- the live rule
def _cls3(x):
    return np.where(np.isnan(x), -1, np.where(x < 30, 0, np.where(x <= 70, 1, 2)))


def live_rule(prep: dict) -> dict:
    """live/sky_habit.py replayed for every place, lead and day: the equal-weights word after the
    pooled 30-day habit fix, the older shipped word when fewer than 5 models have a fix."""
    A, base, lit, T, places = prep["A"], prep["base"], prep["lit"], prep["T"], prep["places"]
    P, _, J, _ = A.shape
    D = prep["n_days"]
    C = np.stack([daylit_mean(A[p], base, lit[p][None, None]) for p in range(P)]) if P else np.zeros((0, 3, J, D))
    b24 = np.arange(D)[:, None] * 24 + CLIMATE_H + np.arange(24)[None, :]
    V = A[..., b24]
    n24 = (~np.isnan(V)).sum(-1)
    C24 = np.where(n24 >= 20, np.where(np.isnan(V), 0.0, V).sum(-1) / np.maximum(n24, 1), np.nan)
    Cr, Tr = np.round(C, 1), np.round(T, 1)             # the nightly store keeps 0.1%
    E = Cr - Tr[:, None, None, :]
    okE = ~np.isnan(E)
    cs = np.concatenate([np.zeros((P, 3, J, 1)), np.cumsum(np.where(okE, E, 0.0), -1)], -1)
    cn = np.concatenate([np.zeros((P, 3, J, 1), int), np.cumsum(okE, -1)], -1)
    words = np.full((P, 3, D), -1)
    shipped = np.full((P, 3, D), -1)
    cloud = np.full((P, 3, D), np.nan)
    d = np.arange(D)
    for L in range(3):
        issue = d - (L + 1)
        hi, lo = np.clip(issue, 0, D), np.clip(issue - BIAS_DAYS, 0, D)   # target dates issue-30 .. issue-1
        s = cs[:, L][:, :, hi] - cs[:, L][:, :, lo]
        n = cn[:, L][:, :, hi] - cn[:, L][:, :, lo]
        for p, name in enumerate(places):
            so, no = s.sum(0) - s[p], n.sum(0) - n[p]
            with np.errstate(all="ignore"):
                bl = np.where(n[p] > 0, s[p] / np.maximum(n[p], 1), np.nan)
                bo = np.where(no >= BIAS_MIN_OTH, so / np.maximum(no, 1), np.nan)
                b = np.where(~np.isnan(bl) & ~np.isnan(bo), (n[p] * bl + M_POOL * bo) / (n[p] + M_POOL),
                             np.where(~np.isnan(bl), bl, bo))
            used = ~np.isnan(Cr[p, L]) & ~np.isnan(b)
            nu = used.sum(0)
            cl = np.clip(np.where(used, Cr[p, L] - b, 0.0).sum(0) / np.maximum(nu, 1), 0, 100)
            c = _cls3(cl)
            k = K_SHIPPED.get(name, K_DEFAULT)[L]
            nb = (used & (Cr[p, L] <= BREAKS_MAX)).sum(0)
            w = np.where(c == 0, 0, np.where(c == 1, 1, np.where(nb >= k, 2, 3)))
            # the older shipped word: 24-hour median class, count rule over the models with daylit cloud
            m24 = (~np.isnan(C24[p, L])).sum(0)
            with np.errstate(all="ignore"):
                med = np.where(m24 > 0, np.nanmedian(np.where(m24[None] > 0, C24[p, L], 0.0), axis=0), np.nan)
            cu = (~np.isnan(C[p, L])).sum(0)
            c0 = _cls3(med)
            nb0 = (C[p, L] <= BREAKS_MAX).sum(0)
            w0 = np.where(c0 == 0, 0, np.where(c0 == 1, 1, np.where((cu >= MIN_MODELS) & (nb0 >= k), 2, 3)))
            w0 = np.where((c0 >= 0) & (cu >= MIN_MODELS), w0, -1)
            good = nu >= MIN_MODELS
            words[p, L] = np.where(good, w, w0)
            shipped[p, L] = w0
            cloud[p, L] = np.where(good, cl, np.nan)
    return {"words": words, "cloud": cloud, "C": C, "shipped": shipped}


# ----------------------------------------------------------------------------- features
FEATURES = ("z", "z2", "nb", "med", "minhr", "sh90", "sd", "max")


def features(prep: dict, live: dict, L: int) -> np.ndarray:
    """Eight numbers per place and day at lead L (0-based), [p, d, 8]; NaN where the live index is missing.

    z      the live rule's cloud: mean of the models' daylit cloud after the pooled 30-day habit fix
    z2     (z - 60)^2 / 100, so the chances can bend with cloud amount
    nb     share of models whose raw daylit cloud is 70% or less (the live breaks count, as a share)
    med    median of the models' raw daylit cloud
    minhr  mean over models of each model's least cloudy daylit hour
    sh90   share of the models' daylit hours at 90% cloud or less
    sd     spread (standard deviation) of the models' raw daylit cloud
    max    the cloudiest model's raw daylit cloud
    """
    C = live["C"][:, L]                                   # [p, j, d]
    A, base, lit = prep["A"][:, L], prep["base"], prep["lit"]
    V = np.where(lit[:, None], np.clip(A[:, :, base], 0, 100), np.nan)       # [p, j, d, 24]
    ok = ~np.isnan(C)
    n = ok.sum(1)
    with np.errstate(all="ignore"):
        Cz = np.where(ok, C, 0.0)
        mean = Cz.sum(1) / np.maximum(n, 1)
        sd = np.sqrt(np.where(ok, (C - mean[:, None]) ** 2, 0.0).sum(1) / np.maximum(n, 1))
        nb = (ok & (C <= BREAKS_MAX)).sum(1) / np.maximum(n, 1)
        med = np.nanmedian(np.where(n[:, None] > 0, C, 0.0), axis=1)
        mx = np.where(ok, C, -np.inf).max(1)
        hv = ~np.isnan(V) & ok[..., None]                  # hours of the models that count
        mn = np.where(hv, V, np.inf).min(-1)               # [p, j, d]
        minhr = np.where(ok, mn, 0.0).sum(1) / np.maximum(n, 1)
        sh90 = (hv & (V <= 90)).sum((1, 3)) / np.maximum(hv.sum((1, 3)), 1)
    z = live["cloud"][:, L]
    X = np.stack([z, (z - 60.0) ** 2 / 100.0, nb, med, minhr, sh90, sd, mx], -1)
    X[(n < MIN_MODELS) | np.isnan(z)] = np.nan
    return X


# ----------------------------------------------------------------------------- the word chances
def fit_chances(X: np.ndarray, y: np.ndarray, l2: float, iters: int = 40, sw: np.ndarray | None = None) -> dict:
    """Four-word chances from the features: multinomial logistic regression (cloudy is the base
    word), features standardised, ridge penalty l2 on the slopes, Newton steps. numpy only."""
    sw = np.ones(len(X)) if sw is None else np.asarray(sw, float) * len(X) / np.sum(sw)
    mu = (X * sw[:, None]).sum(0) / sw.sum()
    sd = np.sqrt((sw[:, None] * (X - mu) ** 2).sum(0) / sw.sum())
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = np.concatenate([(X - mu) / sd, np.ones((len(X), 1))], 1)
    n, k = Xs.shape
    B = np.zeros((k, 3))
    Y = np.eye(4)[y][:, :3]
    pen = np.full(k, l2); pen[-1] = 0.0
    R = np.diag(np.tile(pen, 3)) * n
    for _ in range(iters):
        Z = np.concatenate([Xs @ B, np.zeros((n, 1))], 1)
        Z -= Z.max(1, keepdims=True)
        Pm = np.exp(Z); Pm /= Pm.sum(1, keepdims=True)
        P3 = Pm[:, :3]
        g = (Xs.T @ ((P3 - Y) * sw[:, None])).T.reshape(-1) + R @ B.T.reshape(-1)
        Hm = np.zeros((3 * k, 3 * k))
        for a in range(3):
            for b in range(a, 3):
                w = sw * P3[:, a] * ((a == b) - P3[:, b])
                blk = (Xs * w[:, None]).T @ Xs
                Hm[a * k:(a + 1) * k, b * k:(b + 1) * k] = blk
                Hm[b * k:(b + 1) * k, a * k:(a + 1) * k] = blk
        step = np.linalg.solve(Hm + R + 1e-8 * np.eye(3 * k), g)
        B = B - step.reshape(3, k).T
        if np.abs(step).max() < 1e-8:
            break
    return {"mu": mu, "sd": sd, "B": B}


def chances(model: dict, X: np.ndarray) -> np.ndarray:
    """P(sunny, partly, breaks, cloudy) for feature rows X [..., 8]; NaN rows give NaN."""
    Xs = (X - model["mu"]) / model["sd"]
    Z = Xs @ model["B"][:-1] + model["B"][-1]
    Z = np.concatenate([Z, np.zeros(Z.shape[:-1] + (1,))], -1)
    Z = Z - np.nanmax(Z, -1, keepdims=True)
    Pm = np.exp(Z)
    return Pm / Pm.sum(-1, keepdims=True)


_STEP = np.abs(np.arange(4)[:, None] - np.arange(4)[None, :])


def choose(Pm: np.ndarray, live_word: np.ndarray, lam: float, delta: float, same_side: bool = True) -> np.ndarray:
    """The word to show. Score of a word = its chance of being exactly right minus lam x its chance
    of being two or more steps wrong. The live word stays unless another word scores higher by
    delta or more. same_side: the other word must be on the live word's side of the 70% line
    (sunny or partly; breaks or cloudy), so the live rule's cloudy class is never changed."""
    U = (_STEP == 0).astype(float) - lam * (_STEP >= 2)       # U[said, true]
    S = Pm @ U.T                                              # [..., said]
    bad = np.isnan(S).any(-1) | (live_word < 0)
    lw = np.where(live_word >= 0, live_word, 0)
    S = np.where(np.isnan(S), -np.inf, S)
    if same_side:
        side = (np.arange(4) >= 2)[(None,) * lw.ndim] == (lw >= 2)[..., None]
        S = np.where(side, S, -np.inf)
    best = np.argmax(S, -1)
    s_live = np.take_along_axis(S, lw[..., None], -1)[..., 0]
    s_best = np.take_along_axis(S, best[..., None], -1)[..., 0]
    with np.errstate(invalid="ignore"):
        out = np.where(s_best - s_live >= max(delta, 1e-12), best, lw)
    return np.where(bad, live_word, out)


# ----------------------------------------------------------------------------- the rule
CFG = {
    "block": 7,           # target days per refit
    "offset": 0,          # weekday of the refit (0 Monday)
    "min_rows": 1000,     # past place-days with truth needed before the rule departs from the live word
    "l2": 1e-3,           # ridge on the standardised slopes
    "lam": 2.0,           # weight of "two or more steps wrong" against "exactly right"
    "delta": 0.0,         # margin a word needs over the live word
    "same_side": True,    # never move a word across the live rule's 70% line
    "leads": (1,),        # leads where the rule may depart from the live word (days 2 and 3 keep it)
}


def run(prep: dict, cfg: dict | None = None) -> dict:
    """Words [p, L, d] (index into WORDS, -1 none) for every day, walk-forward: the block of target
    days starting at day s uses, at lead L, only days up to s - L - 1 (truth and forecasts)."""
    cfg = {**CFG, **(cfg or {})}
    live = live_rule(prep)
    P, D = len(prep["places"]), prep["n_days"]
    words = live["words"].copy()
    W = prep["W"]
    fits = []
    for L in range(3):
        if (L + 1) not in cfg["leads"]:
            continue
        X = features(prep, live, L)
        for s0 in range(cfg["offset"] - cfg["block"] if cfg["offset"] else 0, D, cfg["block"]):
            s, e = max(s0, 0), min(D, s0 + cfg["block"])
            cutoff = s - (L + 1) - 1                      # newest target day whose truth was in by the issue day
            if cutoff < 0:
                continue
            Xc, wc = X[:, :cutoff + 1], W[:, :cutoff + 1]
            ok = ~np.isnan(Xc).any(-1) & (wc >= 0)
            if ok.sum() < cfg["min_rows"] or len(np.unique(wc[ok])) < 4:
                continue
            rw = None if cfg.get("row_weight") is None else cfg["row_weight"][:, :cutoff + 1][ok]
            model = fit_chances(Xc[ok], wc[ok], cfg["l2"], sw=rw)
            words[:, L, s:e] = choose(chances(model, X[:, s:e]), live["words"][:, L, s:e], cfg["lam"], cfg["delta"],
                                       cfg["same_side"])
            fits.append((L + 1, s, cutoff, int(ok.sum())))
    return {"words": words, "live": live["words"], "fits": fits}


def _frame(prep: dict, words: np.ndarray) -> pd.DataFrame:
    rows = []
    dates = [prep["epoch"] + dt.timedelta(days=int(i)) for i in range(prep["n_days"])]
    for p, name in enumerate(prep["places"]):
        for L in range(3):
            for d in np.nonzero(words[p, L] >= 0)[0]:
                rows.append((name, dates[d].isoformat(), L + 1, WORDS[words[p, L, d]]))
    return pd.DataFrame(rows, columns=["place", "date", "lead", "word"])


def predict(cloud_hourly, sky_truth, airport_cloud, coordinates) -> pd.DataFrame:
    """The sky word for every place, PST date and lead (1 to 3) that has a forecast.
    Columns place, date (YYYY-MM-DD), lead, word (sunny, partly, breaks, cloudy: sky_truth's tokens)."""
    prep = prepare(cloud_hourly, sky_truth, None, coordinates)      # the frozen rule does not use the airports
    return _frame(prep, run(prep)["words"])


def predict_live(cloud_hourly, sky_truth, airport_cloud=None, coordinates=None) -> pd.DataFrame:
    """The live rule (live/sky_habit.py) in the same format, for the comparison."""
    prep = prepare(cloud_hourly, sky_truth, None, coordinates)
    return _frame(prep, live_rule(prep)["words"])
