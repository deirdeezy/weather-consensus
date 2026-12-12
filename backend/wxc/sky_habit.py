"""The better sky word for days 1 to 3: equal weights after the pooled habit fix.

Pure functions (no reading or writing). The rules are fixed in docs/ALGORITHM.md,
"Sky word: equal weights after the pooled habit fix (live trial, pre-registered
12 Dec 2026, before it was built)"; the reference implementation is
backend/scripts/thin_history.py (habit_and_error_ref, weighted_words with
equal=True), settings from docs/research/thin_history/frozen.json (m 10).

- C(j): model j's mean cloud over the day's daylit hours (sun 5 degrees or more,
  sky.local_day_times), from the run that made the forecast; needs at least
  half of the daylit hours.
- Habit fix b(j, lead) = (n x local + m x others) / (n + m): local is the mean
  of (model minus GOES-18 day cloud) over the place's last 30 days at that lead
  (n days), others the same mean over the other places together (10 days or
  more). A place with no record of its own (a searched place) uses others,
  meaning all four starting places. One part alone when the other is missing,
  as in the reference.
- Cloud = plain mean over models of (C(j) minus b(j)), clipped to 0 to 100;
  class from the shipped cut-offs (nowcast.sky_class). Models without a habit
  fix are left out; fewer than 5 models left: None (the caller keeps the
  shipped word).
- Cloudy with sunny breaks: the shipped count and k per lead (sky.sunny_breaks),
  over the models that have a habit fix: models whose raw C is 70% or less.
"""
from __future__ import annotations

import datetime as dt
import math

import numpy as np

from . import sky
from .nowcast import hour_key, sky_class

METHOD = "equal-habit-v1"
SHIPPED = "shipped"
FOUR = ("kitimat", "terrace", "lakelse-lake", "mk-bay-marina")
LEADS = (1, 2, 3)
BIAS_DAYS = 30
BIAS_MIN_OTH = 10
M = 10.0
MIN_MODELS = 5
MIN_ELEV = 5.0
BREAKS_MAX = 70.0
DRY_CLASSES = ("clear", "partly", "cloudy")
BOOT_N = 1000
SEED = 0


def daylit_cloud(cloud: dict, lat: float, lon: float, day: dt.date) -> float | None:
    """Mean of one model's hourly cloud (UTC hour key -> %) over the daylit hours of a
    local (PST) day; None without daylit hours or with fewer than half of them present."""
    keys = [hour_key(t) for t in sky.local_day_times(lat, lon, day, MIN_ELEV)]
    if not keys:
        return None
    vals = [cloud[k] for k in keys if cloud.get(k) is not None]
    if not vals or len(vals) * 2 < len(keys):
        return None
    return sum(vals) / len(vals)


def errors(models_rows: list[dict], truth_rows: list[dict], lead: int) -> dict[str, dict[dt.date, float]]:
    """Model minus GOES-18 day cloud, per model and target date, at one lead.

    models_rows: {"date", "lead": {"1": {model: C}, ...}} (sky/models.jsonl);
    truth_rows: {"date", "source", "cloud"} (sky/truth.jsonl, GOES-18 rows only)."""
    truth = {r["date"]: r["cloud"] for r in truth_rows
             if r.get("source", "goes") == "goes" and r.get("cloud") is not None}
    out: dict[str, dict[dt.date, float]] = {}
    for r in models_rows:
        t = truth.get(r["date"])
        if t is None:
            continue
        day = dt.date.fromisoformat(r["date"])
        for mdl, c in ((r.get("lead") or {}).get(str(lead)) or {}).items():
            if c is not None and not (isinstance(c, float) and math.isnan(c)):
                out.setdefault(mdl, {})[day] = float(c) - float(t)
    return out


def _window(series: dict[dt.date, float], lo: dt.date, hi: dt.date) -> list[float]:
    out = []
    d = lo
    while d <= hi:
        v = series.get(d)
        if v is not None:
            out.append(v)
        d += dt.timedelta(days=1)
    return out


def habit_fix(local: dict[str, dict[dt.date, float]], others: list[dict[str, dict[dt.date, float]]],
              issue: dt.date, m: float = M) -> dict[str, dict]:
    """Habit fix per model for forecasts issued on `issue` (one lead).

    Windows are the 30 target dates before the issue date (issue - 30 to issue - 1),
    for the place and for the others alike. Returns model -> {"b", "n_local",
    "n_others"}; b is None when neither part is usable."""
    lo, hi = issue - dt.timedelta(days=BIAS_DAYS), issue - dt.timedelta(days=1)
    out = {}
    for mdl in sorted(set(local) | {k for o in others for k in o}):
        lv = _window(local.get(mdl, {}), lo, hi)
        ov = [v for o in others for v in _window(o.get(mdl, {}), lo, hi)]
        n = len(lv)
        b_loc = sum(lv) / n if n else None
        b_oth = sum(ov) / len(ov) if len(ov) >= BIAS_MIN_OTH else None
        if b_loc is not None and b_oth is not None:
            b = b_oth if math.isinf(m) else (n * b_loc + m * b_oth) / (n + m)
        else:
            b = b_loc if b_loc is not None else b_oth
        out[mdl] = {"b": b, "n_local": n, "n_others": len(ov)}
    return out


def day_word(C: dict[str, float | None], b: dict[str, float | None], k) -> dict | None:
    """The day's sky from each model's daylit cloud C and habit fix b (both model -> value).

    Returns {"class", "sky_breaks", "cloud", "models", "breaks_count"} or None when
    fewer than 5 models have both (the caller keeps the shipped word)."""
    used = sorted(j for j, c in C.items() if c is not None and b.get(j) is not None)
    if len(used) < MIN_MODELS:
        return None
    cloud = min(100.0, max(0.0, sum(C[j] - b[j] for j in used) / len(used)))
    cls = sky_class(cloud)
    n_brk = sum(1 for j in used if C[j] <= BREAKS_MAX)
    return {"class": cls, "sky_breaks": sky.sunny_breaks(cls, n_brk, len(used), k),
            "cloud": cloud, "models": len(used), "breaks_count": n_brk}


def word4(cls: str | None, breaks: bool) -> str | None:
    """The four sky words scored against GOES-18: sunny, partly, breaks, cloudy."""
    if cls not in DRY_CLASSES:
        return None
    return "sunny" if cls == "clear" else "partly" if cls == "partly" else ("breaks" if breaks else "cloudy")


def week_bootstrap(diff, dates, n: int = BOOT_N, seed: int = SEED) -> tuple[float, float]:
    """95% interval of the mean difference, resampling ISO weeks (every row in a week
    moves together). Same as thin_history.week_bootstrap."""
    keys = [f"{d.isocalendar()[0]}-{d.isocalendar()[1]}" for d in dates]
    uniq = {k: i for i, k in enumerate(dict.fromkeys(keys))}
    codes = np.array([uniq[k] for k in keys], int)
    diff = np.asarray(diff, float)
    sums, cnts = np.bincount(codes, weights=diff), np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n, len(sums)))
    stat = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return float(np.percentile(stat, 2.5)), float(np.percentile(stat, 97.5))
