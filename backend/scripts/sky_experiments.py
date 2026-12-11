"""Sky phase 2 experiments, as pre-registered in docs/ALGORITHM.md ("Phase 2").

Run through backend/scripts/sky_models.py:
  uv run --with scikit-learn python backend/scripts/sky_models.py run
Fits on 2024 and 2025 (settings chosen by fitting 2024 and scoring 2025),
reports 2026 only. Writes docs/research/sky_scoring/phase2_results.{md,json}.
Research only.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import time
import warnings

import numpy as np
import pandas as pd

import sky_backtest as sb
import sky_models as sm
from wxc import consensus as cs
from wxc import sky
from wxc.nowcast import sky_class

CLS = ("clear", "partly", "cloudy")
WORDS = ("sunny", "partly", "breaks", "cloudy")  # Sunny, Partly cloudy, Cloudy with sunny breaks, Cloudy
TRAIN_END = dt.date(2025, 12, 31)
VAL_START = dt.date(2025, 1, 1)
TEST_START = dt.date(2026, 1, 1)
SYNOPTIC = range(0, 24, 3)
SEED = 0

# place, truth kind, truth point, fields point, cloud point
PLACES = [("terrace", "observer", "terrace-airport", "terrace-airport", "terrace-airport"),
          ("kitimat", "goes", "kitimat", "kitimat", "kitimat"),
          ("mk-bay-marina", "goes", "mk-bay-marina", "kitimat", "mk-bay-marina"),
          ("lakelse-lake", "goes", "lakelse-lake", "terrace-airport", "lakelse-lake")]
PRIMARY = ("terrace", "kitimat")


def key(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:00")


def days_range():
    d = sb.START
    while d <= sb.end_date() - dt.timedelta(days=1):
        yield d
        d += dt.timedelta(days=1)


# --- truth ---------------------------------------------------------------------------

def goes_samples():
    """point -> UTC key -> (cloud %, None); DSR point -> key -> W/m2."""
    acm, dsr = {}, {}

    def take(pid, k, v):
        if v and v.get("pct") is not None and v["n"] >= max(sb.MIN_PIXELS, v["of"] // 2):
            acm.setdefault(pid, {})[k] = v["pct"]

    for line in (sb.CACHE / "goes" / "acm.jsonl").read_text().splitlines():
        rec = json.loads(line)
        for pid, v in (rec.get("points") or {}).items():
            take(pid, rec["time"], v[str(sb.RADIUS_KM)])
    path = sb.CACHE / "goes" / "hours.jsonl"
    for line in path.read_text().splitlines() if path.exists() else []:
        rec = json.loads(line)
        for pid, v in (rec.get("ACM") or {}).items():
            take(pid, rec["time"], v)
        for pid, v in (rec.get("DSR") or {}).items():
            if v.get("wm2") is not None and v["n"] >= 3:
                dsr.setdefault(pid, {})[rec["time"]] = v["wm2"]
    return acm, dsr


def truth_days(kind, point, terms, acm, dsr, lat, lon, phase1=False):
    """local day -> {cloud, sun, word, sun_dsr}."""
    out = {}
    for day in days_range():
        if phase1:
            times = [dt.datetime.combine(day, dt.time(h)) for h in sky.DAY_HOURS_UTC]
        elif kind == "observer":
            times = sky.local_day_times(lat, lon, day, sm.MIN_ELEV, SYNOPTIC)
        else:
            times = sky.local_day_times(lat, lon, day, sm.MIN_ELEV)
        samples = []
        for t in times:
            if kind == "observer":
                term = terms.get(key(t))
                c = sky.term_cloud(term)
                if c is not None:
                    samples.append((c, sky.term_sun(term)))
            else:
                c = acm.get(point, {}).get(key(t))
                if c is not None:
                    samples.append((c, c <= sb.SUN_PCT))
        need = len(times) if phase1 else (2 if kind == "observer" else 3)
        if len(samples) < need:
            continue
        cloud = sum(c for c, _ in samples) / len(samples)
        sun = any(s for _, s in samples)
        cls = sky_class(cloud)
        word = "sunny" if cls == "clear" else "partly" if cls == "partly" else ("breaks" if sun else "cloudy")
        # radiation check: any scan with the sun 15 deg or higher at 0.6 of clear sky or more
        ks = []
        for t in sky.local_day_times(lat, lon, day, 15.0):
            w = dsr.get(point, {}).get(key(t))
            if w is not None:
                ks.append(w / sky.clear_sky_ghi(sky.solar_elevation(lat, lon, t + dt.timedelta(minutes=5))))
        out[day] = {"cloud": cloud, "cls": cls, "sun": sun, "word": word,
                    "sun_dsr": (max(ks) >= 0.6) if ks else None}
    return out


# --- forecast fields ---------------------------------------------------------------------

def load_series(path, prefix_vars, leads):
    if not path.exists():
        return {}
    h = json.loads(path.read_text())["hourly"]
    t = h["time"]
    out = {}
    for v in prefix_vars:
        for L in leads:
            col = h.get(f"{v}_previous_day{L}")
            if col is not None:
                out[(v, L)] = dict(zip(t, col))
    return out


def features(place, lead, models, lat, lon, cloud_point, fields_point):
    """local day -> feature dict, per-model cloud dict."""
    cloud = {m: load_series(sb.CACHE / "om" / f"{cloud_point}__{m}.json", ["cloud_cover"], [lead]) for m in models}
    fld = {m: load_series(sb.CACHE / "fields" / f"{fields_point}__{m}.json", sm.FIELDS, [lead]) for m in models}
    inter = {m: load_series(sb.CACHE / "fields" / f"{sm.INTERIOR['id']}__{m}.json", ["pressure_msl"], [lead])
             for m in sm.INTERIOR_MODELS}
    rows = {}
    for day in days_range():
        times = sky.local_day_times(lat, lon, day, sm.MIN_ELEV)
        if not times:
            continue
        ks = [key(t) for t in times]
        clear = [sky.clear_sky_ghi(sky.solar_elevation(lat, lon, t - dt.timedelta(minutes=30))) for t in times]
        per = {}
        for m in models:
            cs_ = [cloud[m].get(("cloud_cover", lead), {}).get(k) for k in ks]
            cs_ = [c for c in cs_ if c is not None]
            if len(cs_) * 2 < len(ks):
                continue
            f = {"cloud": sum(cs_) / len(cs_), "cloud_min": min(cs_)}

            def vals(v):
                s = fld[m].get((v, lead), {})
                return [s.get(k) for k in ks]
            sd = vals("sunshine_duration")
            if all(x is not None for x in sd):
                f["sun_frac"] = sum(sd) / (3600 * len(ks))
            sw = vals("shortwave_radiation")
            if all(x is not None for x in sw) and sum(clear) > 0:
                f["sw_ratio"] = sum(sw) / sum(clear)
                dr = vals("direct_radiation")
                if all(x is not None for x in dr) and sum(sw) > 0:
                    f["direct_ratio"] = sum(dr) / sum(sw)
            for v, name in (("precipitation", "precip"), ("relative_humidity_2m", "rh"),
                            ("wind_speed_10m", "wspd"), ("pressure_msl", "pmsl")):
                xs = [x for x in vals(v) if x is not None]
                if len(xs) * 2 >= len(ks):
                    f[name] = sum(xs) if name == "precip" else sum(xs) / len(xs)
            wd, ws = vals("wind_direction_10m"), vals("wind_speed_10m")
            uv = [(s_ * math.sin(math.radians(d_)), s_ * math.cos(math.radians(d_)))
                  for d_, s_ in zip(wd, ws) if d_ is not None and s_ is not None]
            if len(uv) * 2 >= len(ks):
                f["u"] = sum(a for a, _ in uv) / len(uv)
                f["v"] = sum(b for _, b in uv) / len(uv)
            per[m] = f
        if len(per) < 5:
            continue
        cl = np.array([per[m]["cloud"] for m in per])
        row = {"median": float(np.median(cl)), "mean": float(cl.mean()), "min": float(cl.min()),
               "max": float(cl.max()), "spread": float(cl.std()), "n_breaks": int((cl <= 70).sum()),
               "n_models": len(per), "min_hour_median": float(np.median([per[m]["cloud_min"] for m in per])),
               "doy_s": math.sin(2 * math.pi * day.timetuple().tm_yday / 365.25),
               "doy_c": math.cos(2 * math.pi * day.timetuple().tm_yday / 365.25)}
        for name in ("sun_frac", "sw_ratio", "direct_ratio", "precip", "rh", "wspd"):
            xs = [per[m][name] for m in per if name in per[m]]
            row[name] = float(np.median(xs)) if xs else np.nan
        us = [per[m]["u"] for m in per if "u" in per[m]]
        vs = [per[m]["v"] for m in per if "v" in per[m]]
        if us:
            ang = math.atan2(float(np.mean(us)), float(np.mean(vs)))
            row["wdir_s"], row["wdir_c"] = math.sin(ang), math.cos(ang)
        else:
            row["wdir_s"] = row["wdir_c"] = np.nan
        dps = []
        for m in sm.INTERIOR_MODELS:
            pi = [inter[m].get(("pressure_msl", lead), {}).get(k) for k in ks]
            pi = [x for x in pi if x is not None]
            if pi and m in per and "pmsl" in per[m]:
                dps.append(sum(pi) / len(pi) - per[m]["pmsl"])
        row["dp_interior"] = float(np.mean(dps)) if dps else np.nan
        for m in models:  # per-model cloud: imputed (for linear and analog) and raw (for boosting)
            raw = per.get(m, {}).get("cloud", np.nan)
            row[f"c_{m}"] = raw if raw == raw else row["median"]
            row[f"raw_c_{m}"] = raw
            row[f"raw_s_{m}"] = per.get(m, {}).get("sun_frac", np.nan)
        rows[day] = row
    return rows


# --- methods ----------------------------------------------------------------------------

def lin_cols(models):
    return (["median", "mean", "min", "max", "spread", "n_breaks", "min_hour_median", "sun_frac", "sw_ratio",
             "direct_ratio", "precip", "rh", "wspd", "wdir_s", "wdir_c", "dp_interior", "doy_s", "doy_c",
             "n_models"] + [f"c_{m}" for m in models])


def hgb_cols(models):
    return lin_cols(models) + [f"raw_c_{m}" for m in models] + [f"raw_s_{m}" for m in models]


def analog_cols(models):
    return ["median", "min", "max", "sun_frac", "doy_s", "doy_c"] + [f"c_{m}" for m in models]


def make(method, setting, n_classes):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if method == "logistic":
        return make_pipeline(SimpleImputer(strategy="mean"), StandardScaler(),
                             LogisticRegression(C=setting, max_iter=5000))
    if method == "boosting":
        return HistGradientBoostingClassifier(learning_rate=0.05, max_depth=3, l2_regularization=1.0,
                                              max_iter=setting, random_state=SEED)
    raise ValueError(method)


class Analog:
    def __init__(self, k):
        self.k = k

    def fit(self, X, y):
        from sklearn.impute import SimpleImputer
        from sklearn.neighbors import NearestNeighbors
        from sklearn.preprocessing import StandardScaler
        self.imp = SimpleImputer(strategy="mean").fit(X)
        self.sc = StandardScaler().fit(self.imp.transform(X))
        self.nn = NearestNeighbors(n_neighbors=min(self.k, len(X))).fit(self.sc.transform(self.imp.transform(X)))
        self.y = np.asarray(y)
        self.classes_ = np.unique(self.y)
        return self

    def predict_proba(self, X):
        _, idx = self.nn.kneighbors(self.sc.transform(self.imp.transform(X)))
        return np.array([[np.mean(self.y[i] == c) for c in self.classes_] for i in idx])


SETTINGS = {"logistic": (0.01, 0.1, 1.0), "boosting": (100, 200, 400), "analog": (15, 30, 60)}


def build(method, setting, n):
    return Analog(setting) if method == "analog" else make(method, setting, n)


def cols_for(method, models):
    return {"logistic": lin_cols, "boosting": hgb_cols, "analog": analog_cols}[method](models)


def proba(model, X, labels):
    p = model.predict_proba(X)
    out = np.zeros((len(X), len(labels)))
    for j, c in enumerate(model.classes_):
        out[:, list(labels).index(c)] = p[:, j]
    return out


def log_loss(P, y, labels):
    idx = [list(labels).index(v) for v in y]
    return float(-np.mean(np.log(np.clip(P[np.arange(len(y)), idx], 1e-6, 1))))


def fit_select(method, df, ytr, labels, models):
    """Choose the setting by fitting 2024 and scoring 2025, then refit on 2024 and 2025."""
    cols = cols_for(method, models)
    tr = df.index <= TRAIN_END
    fit_mask = df.index < VAL_START
    val_mask = (df.index >= VAL_START) & tr
    best = None
    for s in SETTINGS[method]:
        m = build(method, s, len(labels)).fit(df.loc[fit_mask, cols].values, ytr[fit_mask])
        ll = log_loss(proba(m, df.loc[val_mask, cols].values, labels), ytr[val_mask], labels)
        if best is None or ll < best[0]:
            best = (ll, s, m)
    val_pred = proba(best[2], df.loc[val_mask, cols].values, labels)
    final = build(method, best[1], len(labels)).fit(df.loc[tr, cols].values, ytr[tr])
    return final, best[1], best[0], val_pred


# --- metrics -----------------------------------------------------------------------------

def confusion(y, pred, labels=CLS):
    return {t: {p: int(sum(1 for a, b in zip(y, pred) if a == t and b == p)) for p in labels} for t in labels}


def brier_multi(P, y, labels=CLS):
    Y = np.array([[1.0 if v == c else 0.0 for c in labels] for v in y])
    return float(np.mean(np.sum((P - Y) ** 2, axis=1)))


def reliability(p, o, bins=10):
    p, o = np.asarray(p, float), np.asarray(o, float)
    out = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        m = (p >= lo) & ((p < hi) if b < bins - 1 else (p <= hi))
        if m.any():
            out.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": int(m.sum()), "mean_p": round(float(p[m].mean()), 3),
                        "observed": round(float(o[m].mean()), 3)})
    return out


def boot_diff(a_right, b_right, n=1000):
    rng = np.random.default_rng(SEED)
    a, b = np.asarray(a_right, float), np.asarray(b_right, float)
    idx = rng.integers(0, len(a), size=(n, len(a)))
    d = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    return [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)]


def class_report(y, pred, P=None, base_right=None):
    right = [a == b for a, b in zip(y, pred)]
    r = {"n": len(y), "hit3": float(np.mean(right)), "confusion": confusion(y, pred),
         "recall": {c: [int(sum(1 for a, b in zip(y, pred) if a == c and b == c)), int(sum(1 for a in y if a == c))]
                    for c in CLS}}
    if P is not None:
        r["brier"] = brier_multi(P, y)
        r["reliability_cloudy"] = reliability(P[:, 2], [v == "cloudy" for v in y])
    if base_right is not None:
        r["diff_vs_median_ci"] = boot_diff(right, base_right)
    return r, right


# --- one place, one lead ---------------------------------------------------------------------

def run_one(place, kind, point, fpoint, cpoint, lead, models, terms, acm, dsr, pts, timings):
    lat, lon = pts[point]["lat"], pts[point]["lon"]
    t0 = time.perf_counter()
    truth = truth_days(kind, point, terms, acm, dsr, lat, lon)
    feats = features(place, lead, models, lat, lon, cpoint, fpoint)
    timings["features_s"] += time.perf_counter() - t0
    days = sorted(d for d in truth if d in feats)
    df = pd.DataFrame([feats[d] for d in days], index=days)
    y = np.array([truth[d]["cls"] for d in days])
    ysun = np.array([truth[d]["sun"] for d in days])
    yword = np.array([truth[d]["word"] for d in days])
    test = df.index >= TEST_START
    tr = df.index <= TRAIN_END
    if test.sum() < 30 or tr.sum() < 200:
        return {"skipped": f"too few days: train {int(tr.sum())}, test {int(test.sum())}"}
    yt = y[test]
    res = {"days_train": int(tr.sum()), "days_test": int(test.sum()),
           "test_classes": {c: int((yt == c).sum()) for c in CLS},
           "test_sun_share": float(ysun[test].mean()) if test.any() else None, "class": {}, "sun": {}, "words": {}}

    # baselines
    med_pred = [sky_class(v) for v in df.loc[test, "median"]]
    base, base_right = class_report(yt, med_pred)
    res["class"]["median"] = base
    res["class"]["always_cloudy"], _ = class_report(yt, ["cloudy"] * len(yt), base_right=base_right)
    clim = {}
    for mo in range(1, 13):
        ym = y[tr & (np.array([d.month for d in days]) == mo)]
        clim[mo] = np.array([(ym == c).mean() if len(ym) else 1 / 3 for c in CLS])
    Pc = np.array([clim[d.month] for d in df.index[test]])
    res["class"]["climatology"], _ = class_report(yt, [CLS[int(np.argmax(p))] for p in Pc], Pc, base_right)

    # (a) weights with habit fix, trailing windows (as the daily method)
    F = df[[f"raw_c_{m}" for m in models]].rename(columns=lambda c: c[6:])
    full = pd.date_range(min(days), max(days), freq="D")
    Fi = F.copy()
    Fi.index = pd.to_datetime(Fi.index)
    obs = pd.Series([truth[d]["cloud"] for d in days], index=pd.to_datetime(days))
    con = cs.temperature_consensus(Fi.reindex(full), obs.reindex(full), lead)["consensus"].clip(0, 100)
    con = con.reindex(pd.to_datetime(df.index[test]))
    ok = con.notna().values
    wpred = [sky_class(v) if v == v else p for v, p in zip(con.values, med_pred)]
    res["class"]["weights_habit_fix"], _ = class_report(yt, wpred, base_right=base_right)
    res["class"]["weights_habit_fix"]["filled_from_median"] = int((~ok).sum())

    # (b1), (b2), (c)
    sel = {}
    for method in ("logistic", "boosting", "analog"):
        t1 = time.perf_counter()
        model, setting, val_ll, val_P = fit_select(method, df, y, CLS, models)
        timings["fit_s"] += time.perf_counter() - t1
        cols = cols_for(method, models)
        t2 = time.perf_counter()
        P = proba(model, df.loc[test, cols].values, CLS)
        timings["predict_s"] += time.perf_counter() - t2
        timings["predict_days"] += int(test.sum())
        pred = [CLS[int(np.argmax(p))] for p in P]
        rep, _ = class_report(yt, pred, P, base_right)
        rep.update(setting=setting, val_logloss=round(val_ll, 4))
        res["class"][method] = rep
        sel[method] = (val_ll, model, P, val_P)

        # sun seen, same method
        ms, ss, sll, sval = fit_select(method, df, ysun, (False, True), models)
        Ps = proba(ms, df.loc[test, cols].values, (False, True))[:, 1]
        yst = ysun[test].astype(float)
        res["sun"][method] = {"setting": ss, "accuracy": float(np.mean((Ps >= 0.5) == yst)),
                              "brier": float(np.mean((Ps - yst) ** 2)), "reliability": reliability(Ps, yst)}
        sel[method] += (ms, Ps, sval)
        dsr_t = [truth[d]["sun_dsr"] for d in df.index[test]]
        has = [v is not None for v in dsr_t]
        if any(has):
            ps_ = Ps[np.array(has)]
            od = np.array([v for v in dsr_t if v is not None], float)
            res["sun"][method]["vs_radiation"] = {"n": int(sum(has)), "brier": float(np.mean((ps_ - od) ** 2)),
                                                  "accuracy": float(np.mean((ps_ >= 0.5) == od))}
    # sun baselines
    yst = ysun[test].astype(float)
    med_sun = (df.loc[test, "median"].values <= 70).astype(float)
    res["sun"]["median_70"] = {"accuracy": float(np.mean(med_sun == yst)), "brier": float(np.mean((med_sun - yst) ** 2))}
    ytr_sun = ysun[tr]
    k_best = max(range(1, 10), key=lambda k: np.mean((df.loc[tr, "n_breaks"].values >= k) == ytr_sun))
    cnt = (df.loc[test, "n_breaks"].values >= k_best).astype(float)
    res["sun"]["count_rule"] = {"k": k_best, "accuracy": float(np.mean(cnt == yst)),
                                "brier": float(np.mean((cnt - yst) ** 2))}
    # sun truth agreement: observer or satellite vs radiation (2026)
    pairs = [(truth[d]["sun"], truth[d]["sun_dsr"]) for d in df.index[test] if truth[d]["sun_dsr"] is not None]
    res["sun_truth_vs_radiation"] = {"n": len(pairs),
                                     "agree": float(np.mean([a == b for a, b in pairs])) if pairs else None,
                                     "sun_share_truth": float(np.mean([a for a, _ in pairs])) if pairs else None,
                                     "sun_share_radiation": float(np.mean([b for _, b in pairs])) if pairs else None}

    # words
    best = min(("logistic", "boosting", "analog"), key=lambda k: sel[k][0])
    res["best_method"] = best
    ywt = yword[test]

    def words_from(cls_pred, breaks):
        return ["sunny" if c == "clear" else "partly" if c == "partly" else ("breaks" if b else "cloudy")
                for c, b in zip(cls_pred, breaks)]

    def wrep(w):
        said = [a == "breaks" for a in w]
        return {"accuracy": float(np.mean([a == b for a, b in zip(w, ywt)])), "breaks_said": int(sum(said)),
                "breaks_sun_seen": int(sum(1 for a, s in zip(said, yst) if a and s)),
                "confusion": {t: {p: int(sum(1 for a, b in zip(ywt, w) if a == t and b == p)) for p in WORDS}
                              for t in WORDS}}
    res["words"]["median_cloudy"] = wrep(words_from(med_pred, [False] * len(med_pred)))
    trw = yword[tr]
    med_tr = [sky_class(v) for v in df.loc[tr, "median"]]
    k_w = max(range(1, 10), key=lambda k: np.mean(np.array(words_from(med_tr, df.loc[tr, "n_breaks"].values >= k)) == trw))
    res["words"]["median_count"] = wrep(words_from(med_pred, df.loc[test, "n_breaks"].values >= k_w))
    res["words"]["median_count"]["k"] = k_w
    # theta on the 2025 validation predictions of models fitted on 2024
    val_mask = (df.index >= VAL_START) & tr
    vP, vPs = sel[best][3], sel[best][6]
    vcls = [CLS[int(np.argmax(p))] for p in vP]
    yv = yword[val_mask]
    thetas = [round(x, 2) for x in np.arange(0.05, 0.96, 0.05)]
    th = max(thetas, key=lambda t: np.mean(np.array(words_from(vcls, vPs[:, 1] >= t)) == yv))
    bcls = [CLS[int(np.argmax(p))] for p in sel[best][2]]
    res["words"]["model_theta"] = wrep(words_from(bcls, sel[best][5] >= th))
    res["words"]["model_theta"].update(theta=th, method=best)

    # continuity: phase 1 target (18 and 21 UTC) for the median and the best method
    t1truth = truth_days(kind, point, terms, acm, dsr, lat, lon, phase1=True)
    d1 = [d for d in days if d in t1truth]
    df1 = df.loc[d1]
    y1 = np.array([t1truth[d]["cls"] for d in d1])
    te1 = df1.index >= TEST_START
    m1, _, _, _ = fit_select(best, df1, y1, CLS, models)
    P1 = proba(m1, df1.loc[te1, cols_for(best, models)].values, CLS)
    mp1 = [sky_class(v) for v in df1.loc[te1, "median"]]
    b1, br1 = class_report(y1[te1], mp1)
    res["phase1_target"] = {"median": b1, best: class_report(y1[te1], [CLS[int(np.argmax(p))] for p in P1], P1, br1)[0]}
    return res


def main():
    warnings.filterwarnings("ignore")  # sklearn notes on all-missing columns and deprecations
    cfg = sb.sources_cfg()
    models = cfg["deterministic_pool"]
    pts = {p["id"]: p for p in sb.places()}
    terms = sb.eccc_terms()
    acm, dsr = goes_samples()
    timings = {"features_s": 0.0, "fit_s": 0.0, "predict_s": 0.0, "predict_days": 0}
    t0 = time.perf_counter()
    out = {"generated": dt.date.today().isoformat(), "split": {"fit": "2024-01-01 to 2025-12-31",
                                                                "test": f"2026-01-01 to {sb.end_date() - dt.timedelta(days=1)}"},
           "places": {}}
    for place, kind, point, fpoint, cpoint in PLACES:
        out["places"][place] = {"truth": kind, "leads": {}}
        for lead in sb.LEADS:
            out["places"][place]["leads"][str(lead)] = run_one(place, kind, point, fpoint, cpoint, lead, models,
                                                               terms, acm, dsr, pts, timings)
            r = out["places"][place]["leads"][str(lead)]
            if "skipped" in r:
                print(place, lead, r["skipped"], flush=True)
                continue
            print(place, lead, "test days", r["days_test"], "median", round(r["class"]["median"]["hit3"], 3),
                  {k: round(v["hit3"], 3) for k, v in r["class"].items()}, flush=True)
    timings["total_s"] = time.perf_counter() - t0
    out["timings"] = {k: round(v, 2) if isinstance(v, float) else v for k, v in timings.items()}
    sb.OUT.mkdir(parents=True, exist_ok=True)
    (sb.OUT / "phase2_results.json").write_text(json.dumps(out, indent=1, default=str))
    (sb.OUT / "phase2_results.md").write_text(render(out, cfg))
    print("timings", out["timings"])


NAMES = {"median": "Our median", "always_cloudy": "Always cloudy", "climatology": "Monthly climatology",
         "weights_habit_fix": "(a) Weights + habit fix", "logistic": "(b1) Logistic regression",
         "boosting": "(b2) Gradient boosting", "analog": "(c) Analogs"}


def _p(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def render(out, cfg):
    L = ["# Sky phase 2 results (generated by backend/scripts/sky_experiments.py)\n",
         f"Generated {out['generated']}. Fit on {out['split']['fit']}; every number below is the test period "
         f"{out['split']['test']} only. Pre-registration: docs/ALGORITHM.md, \"Phase 2\". Truth: Terrace = airport "
         "observer (daylit synoptic hours); the others = GOES-18 cloud mask within 10 km (daylit hours).\n"]
    for place, pr in out["places"].items():
        L.append(f"## {place} ({pr['truth']})\n")
        for lead, r in pr["leads"].items():
            if "skipped" in r:
                L.append(f"Lead day {lead}: {r['skipped']}\n")
                continue
            tc = r["test_classes"]
            L.append(f"### Lead day {lead}: {r['days_test']} test days (train {r['days_train']}); truth clear "
                     f"{tc['clear']}, partly {tc['partly']}, cloudy {tc['cloudy']}; sun seen {_p(r['test_sun_share'])}\n")
            L.append("| Method | 3 classes right | Hit minus median, 95% interval | Partly right | Clear right | "
                     "Cloudy right | Brier (3 classes) | Setting |")
            L.append("|---|---:|---|---:|---:|---:|---:|---|")
            for k, v in r["class"].items():
                rc = v["recall"]
                ci = v.get("diff_vs_median_ci")
                L.append(f"| {NAMES.get(k, k)} | {_p(v['hit3'])} | "
                         f"{'' if ci is None else f'{100 * ci[0]:+.1f} to {100 * ci[1]:+.1f}'} | "
                         f"{rc['partly'][0]}/{rc['partly'][1]} | {rc['clear'][0]}/{rc['clear'][1]} | "
                         f"{rc['cloudy'][0]}/{rc['cloudy'][1]} | {'' if 'brier' not in v else format(v['brier'], '.3f')} | "
                         f"{v.get('setting', '')} |")
            best = r["best_method"]
            cm = r["class"][best]["confusion"]
            L.append(f"\nConfusion, {NAMES[best]} (rows truth, columns forecast): " + "; ".join(
                f"{t}: " + ", ".join(f"{p} {n}" for p, n in row.items()) for t, row in cm.items()))
            cm = r["class"]["median"]["confusion"]
            L.append("Confusion, our median: " + "; ".join(
                f"{t}: " + ", ".join(f"{p} {n}" for p, n in row.items()) for t, row in cm.items()) + "\n")
            L.append("| Sun seen (yes/no) | Accuracy | Brier | Against radiation (n, accuracy) |")
            L.append("|---|---:|---:|---|")
            for k, v in r["sun"].items():
                vr = v.get("vs_radiation")
                extra = f" (k {v['k']})" if "k" in v else ""
                L.append(f"| {NAMES.get(k, k.replace('_', ' '))}{extra} | {_p(v['accuracy'])} | {v['brier']:.3f} | "
                         f"{'' if not vr else str(vr['n']) + ', ' + _p(vr['accuracy'])} |")
            st = r["sun_truth_vs_radiation"]
            L.append(f"\nSun-seen truth vs the radiation check (2026 days with the sun 15 degrees or higher): "
                     f"n {st['n']}, agree {_p(st['agree'])}, sun share {_p(st['sun_share_truth'])} vs "
                     f"{_p(st['sun_share_radiation'])}.\n")
            rel = r["class"][best].get("reliability_cloudy", [])
            L.append(f"Reliability of P(cloudy), {NAMES[best]}: " + "; ".join(
                f"{b['bin']} n {b['n']} said {b['mean_p']:.2f} saw {b['observed']:.2f}" for b in rel))
            rel = r["sun"][best]["reliability"]
            L.append(f"Reliability of P(sun seen), {NAMES[best]}: " + "; ".join(
                f"{b['bin']} n {b['n']} said {b['mean_p']:.2f} saw {b['observed']:.2f}" for b in rel) + "\n")
            L.append("| Words rule | Four words right | \"Sunny breaks\" said | Sun seen on those days |")
            L.append("|---|---:|---:|---:|")
            for k, v in r["words"].items():
                name = {"median_cloudy": "Median class, cloudy = Cloudy",
                        "median_count": f"Median class, breaks when {v.get('k')}+ models at 70% or less",
                        "model_theta": f"{NAMES.get(v.get('method'), '')}, breaks when P(sun) >= {v.get('theta')}"}[k]
                L.append(f"| {name} | {_p(v['accuracy'])} | {v['breaks_said']} | "
                         f"{v['breaks_sun_seen']} ({_p(v['breaks_sun_seen'] / v['breaks_said'] if v['breaks_said'] else None)}) |")
            p1 = r["phase1_target"]
            L.append("\nPhase 1 target (18 and 21 UTC only), 2026: " + "; ".join(
                f"{NAMES.get(k, k)} {_p(v['hit3'])} (n {v['n']})" for k, v in p1.items()) + "\n")
    t = out["timings"]
    L.append(f"## Compute\n\nOn a development Mac: building features {t['features_s']} s, fitting every "
             f"method and setting {t['fit_s']} s, predicting {t['predict_days']} place-lead-days {t['predict_s']} s; "
             f"total {t['total_s']} s.\n")
    L.append("Weather data by Open-Meteo.com (CC BY 4.0). Satellite data: NOAA GOES-18. Observations: "
             "Environment and Climate Change Canada.\n")
    return "\n".join(L)
