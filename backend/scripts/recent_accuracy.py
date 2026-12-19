"""Recent live accuracy report (SCORE1, report only).

Reads the local snapshot under data/store/<place>/ and writes:
- docs/research/recent_accuracy/results.md (under 120 lines)
- docs/research/recent_accuracy/summary.csv

No network calls. Deterministic output: a second run with the same inputs and
--snapshot writes identical files.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import certainty as cert  # noqa: E402
from wxc import sky_habit as sh  # noqa: E402
from wxc import sky_store  # noqa: E402

HEADLINE_LEADS = (1, 3, 5, 7)
ALL_SHORT_LEADS = (1, 2, 3, 4, 5, 6, 7)
SLOTS = ("morning", "evening")
MIN_DAYS = 10
WET_MM = 0.2
WET_CALL_PCT = 50.0
WARM_SPLIT_C = 2.0
EXCLUDE_COLD_DATE = dt.date(2026, 12, 16)
BOOT_DRAWS = 1000
BOOT_SEED = 0
BOOT_BLOCK_DAYS = 3
WARM_PLACES = ("kitimat", "terrace")
STARTING_FOUR = tuple(sh.FOUR)


# --- formatting helpers -----------------------------------------------------

def c_to_f_abs(c: float) -> float:
    return c * 9.0 / 5.0 + 32.0


def c_to_f_delta(c: float) -> float:
    return c * 9.0 / 5.0


def mm_to_in(mm: float) -> float:
    return mm / 25.4


def fmt_delta_cf(c: float, signed: bool = False) -> str:
    f = c_to_f_delta(c)
    if signed:
        return f"{c:+.2f} C ({f:+.2f} F)"
    return f"{c:.2f} C ({f:.2f} F)"


def fmt_abs_cf(c: float) -> str:
    return f"{c:.1f} C ({c_to_f_abs(c):.1f} F)"


def fmt_mm_in(mm: float) -> str:
    return f"{mm:.1f} mm ({mm_to_in(mm):.2f} in)"


def fmt_pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100.0 * x:.1f}%"


def _round(x: float | None, digits: int = 4) -> float | None:
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), digits)


# --- bootstrap and windowing ------------------------------------------------

def block_bootstrap_ci(
    diffs,
    dates,
    *,
    block_days: int = BOOT_BLOCK_DAYS,
    n_draws: int = BOOT_DRAWS,
    seed: int = BOOT_SEED,
) -> tuple[float | None, float | None]:
    """95% interval of the mean of `diffs` using non-overlapping calendar-day
    blocks of `block_days` consecutive days over `dates`."""
    arr = np.asarray(diffs, dtype=float)
    if len(arr) == 0:
        return None, None
    date_list = [
        dt.date.fromisoformat(d) if isinstance(d, str) else d
        for d in dates
    ]
    d0 = min(date_list)
    keys = [(d - d0).days // block_days for d in date_list]
    uniq = {k: i for i, k in enumerate(dict.fromkeys(keys))}
    codes = np.array([uniq[k] for k in keys], dtype=int)
    sums = np.bincount(codes, weights=arr)
    cnts = np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n_draws, len(sums)))
    stat = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return float(np.percentile(stat, 2.5)), float(np.percentile(stat, 97.5))


def filter_last_n_dates(
    df: pd.DataFrame,
    date_col: str,
    n_days: int | None,
    truth_cols: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    """Keep rows whose `date_col` is in the last `n_days` distinct dates that
    have at least one non-null truth column. If `n_days` is None, keep all
    dates with truth."""
    if df is None or df.empty:
        return pd.DataFrame() if df is None else df.copy()
    sub = df
    if truth_cols:
        mask = pd.Series(False, index=sub.index)
        for col in truth_cols:
            if col in sub.columns:
                mask = mask | sub[col].notna()
        valid_dates = sorted(sub.loc[mask, date_col].dropna().unique())
    else:
        valid_dates = sorted(sub[date_col].dropna().unique())
    if not valid_dates:
        return sub.iloc[0:0].copy()
    keep = set(valid_dates[-n_days:] if n_days is not None else valid_dates)
    return sub[sub[date_col].isin(keep)].copy()


# --- data loading -----------------------------------------------------------

def _parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.date


def load_live_issues(
    store: Path,
    place_id: str,
    has_truth_cfg: bool = True,
) -> tuple[pd.DataFrame | None, str]:
    """Load data/store/<place_id>/live_issues.csv.

    Returns (df_or_none, status) where status is one of:
    - "no_station_truth": live_issues.csv does not exist (and place has no truth station)
    - "empty": file has 0 rows or 0 rows with any station observation
    - "ok": usable rows present
    """
    path = store / place_id / "live_issues.csv"
    if not path.exists():
        return None, ("no_station_truth" if not has_truth_cfg else "empty")
    df = pd.read_csv(path)
    if df.empty:
        return df, "empty"
    df = df.copy()
    df["issue_date"] = _parse_dates(df["issue_date"])
    df["target_date"] = _parse_dates(df["target_date"])
    df["lead"] = pd.to_numeric(df["lead"], errors="coerce")
    for col in ("high", "obs_high", "low", "obs_low", "precip_mm", "precip_chance", "obs_precip", "certainty"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["slot", "lead", "target_date"])
    df["lead"] = df["lead"].astype(int)
    if "issued_at" in df.columns:
        df = df.sort_values("issued_at")
    df = df.drop_duplicates(subset=["slot", "lead", "target_date"], keep="last")
    has_any_obs = (
        df["obs_high"].notna() | df["obs_low"].notna() | df["obs_precip"].notna()
    ).any()
    if not has_any_obs:
        return df, "empty"
    return df, "ok"


def load_live_scores(store: Path, place_id: str) -> pd.DataFrame:
    """Load deterministic rows from live_scores.csv, keeping the last fetched
    pull per (source, lead, var, issue_date, target_date) as in wxc.score.live_summary."""
    path = store / place_id / "live_scores.csv"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if df.empty:
        return df
    df = df[df["kind"] == "deterministic"].copy()
    if df.empty:
        return df
    df["issue_date"] = _parse_dates(df["issue_date"])
    df["target_date"] = _parse_dates(df["target_date"])
    df["lead"] = pd.to_numeric(df["lead"], errors="coerce")
    for col in ("forecast", "obs", "error"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["source", "lead", "var", "issue_date", "target_date", "forecast", "obs"])
    df["lead"] = df["lead"].astype(int)
    # Recompute forecast - obs directly to ensure consistent sign (ours minus seen).
    df["error"] = df["forecast"] - df["obs"]
    df = df.sort_values("fetched_at").groupby(
        ["source", "lead", "var", "issue_date", "target_date"], as_index=False
    ).last()
    return df


# --- metric 1: high and low per place ---------------------------------------

def temp_metrics(
    issues_df: pd.DataFrame | None,
    slot: str,
    leads: tuple[int, ...] = HEADLINE_LEADS,
) -> list[dict]:
    """MAE and signed bias (ours minus seen) for high and low at each lead."""
    out = []
    sub = issues_df[issues_df["slot"] == slot] if (issues_df is not None and not issues_df.empty) else pd.DataFrame()
    for var, fc_col, ob_col in (("high", "high", "obs_high"), ("low", "low", "obs_low")):
        for lead in leads:
            g = sub[sub["lead"] == lead][[fc_col, ob_col, "target_date"]].dropna() if not sub.empty else pd.DataFrame()
            n = int(g["target_date"].nunique()) if not g.empty else 0
            if n:
                err = g[fc_col] - g[ob_col]
                mae = float(err.abs().mean())
                bias = float(err.mean())
            else:
                mae, bias = None, None
            out.append({
                "var": var,
                "lead": lead,
                "n": n,
                "mae": _round(mae),
                "bias": _round(bias),
                "too_few": n < MIN_DAYS,
            })
    return out


# --- metric 2: paired comparison vs deterministic sources and plain mean ----

def build_paired_rows(
    issues_df: pd.DataFrame | None,
    scores_df: pd.DataFrame,
    slot: str,
    place_id: str,
    var: str = "tmax",
    leads: tuple[int, ...] = ALL_SHORT_LEADS,
) -> pd.DataFrame:
    """Pair our forecast with each deterministic source and their plain mean on
    EXACTLY the same (place, lead, target_date)."""
    cols = ["place", "lead", "target_date", "comparator", "ours_abs_err", "other_abs_err", "diff"]
    if issues_df is None or issues_df.empty or scores_df.empty:
        return pd.DataFrame(columns=cols)
    fc_col, ob_col = ("high", "obs_high") if var == "tmax" else ("low", "obs_low")
    ours = issues_df[(issues_df["slot"] == slot) & (issues_df["lead"].isin(leads))][
        ["lead", "target_date", fc_col, ob_col]
    ].dropna()
    if ours.empty:
        return pd.DataFrame(columns=cols)
    ours = ours.copy()
    ours["ours_abs_err"] = (ours[fc_col] - ours[ob_col]).abs()

    sc = scores_df[(scores_df["var"] == var) & (scores_df["lead"].isin(leads))].copy()
    if sc.empty:
        return pd.DataFrame(columns=cols)
    sc["other_abs_err"] = (sc["forecast"] - sc["obs"]).abs()

    # Plain mean of all available deterministic sources on each (lead, target_date).
    pm = sc.groupby(["lead", "target_date"], as_index=False).agg(
        forecast=("forecast", "mean"),
        obs=("obs", "first"),
    )
    pm["comparator"] = "plain_mean"
    pm["other_abs_err"] = (pm["forecast"] - pm["obs"]).abs()

    sc_comp = sc[["lead", "target_date", "source", "other_abs_err"]].rename(columns={"source": "comparator"})
    both = pd.concat([sc_comp, pm[["lead", "target_date", "comparator", "other_abs_err"]]], ignore_index=True)

    merged = ours[["lead", "target_date", "ours_abs_err"]].merge(
        both, on=["lead", "target_date"], how="inner"
    )
    if merged.empty:
        return pd.DataFrame(columns=cols)
    merged["place"] = place_id
    merged["diff"] = merged["ours_abs_err"] - merged["other_abs_err"]
    return merged[cols]


def summarize_paired(
    paired_df: pd.DataFrame,
    group_cols: tuple[str, ...],
) -> list[dict]:
    """Summarize paired differences with 3-day block bootstrap 95% CIs."""
    if paired_df.empty:
        return []
    out = []
    for keys, g in paired_df.groupby(list(group_cols), sort=True):
        if not isinstance(keys, tuple):
            keys = (keys,)
        rec = dict(zip(group_cols, keys))
        n_days = int(g["target_date"].nunique())
        n_rows = int(len(g))
        ours_mae = float(g["ours_abs_err"].mean())
        other_mae = float(g["other_abs_err"].mean())
        diff = float(g["diff"].mean())
        lo, hi = block_bootstrap_ci(g["diff"].to_numpy(), g["target_date"].tolist())
        rec.update({
            "n_days": n_days,
            "n_rows": n_rows,
            "ours_mae": _round(ours_mae),
            "other_mae": _round(other_mae),
            "diff": _round(diff),
            "ci_lo": _round(lo),
            "ci_hi": _round(hi),
            "too_few": n_days < MIN_DAYS,
        })
        out.append(rec)
    return out


# --- metric 3: warm bias check ----------------------------------------------

def warm_bias_check(
    issues_df: pd.DataFrame | None,
    slot: str,
    *,
    threshold_c: float = WARM_SPLIT_C,
    exclude_date: dt.date | None = None,
) -> list[dict]:
    """Signed high error split by observed high <= threshold_c vs > threshold_c,
    pooled over leads 1 to 3 and leads 4 to 7."""
    out = []
    sub = issues_df[issues_df["slot"] == slot][["lead", "target_date", "high", "obs_high"]].dropna() \
        if (issues_df is not None and not issues_df.empty) else pd.DataFrame()
    if exclude_date is not None and not sub.empty:
        sub = sub[sub["target_date"] != exclude_date]
    for pool_name, pool_leads in (("1-3", (1, 2, 3)), ("4-7", (4, 5, 6, 7))):
        p = sub[sub["lead"].isin(pool_leads)] if not sub.empty else pd.DataFrame()
        for bucket, cond in (
            ("le_2c", lambda d: d["obs_high"] <= threshold_c),
            ("gt_2c", lambda d: d["obs_high"] > threshold_c),
        ):
            g = p[cond(p)] if not p.empty else pd.DataFrame()
            days = int(g["target_date"].nunique()) if not g.empty else 0
            rows = int(len(g))
            if rows:
                err = g["high"] - g["obs_high"]
                bias = float(err.mean())
                mae = float(err.abs().mean())
            else:
                bias, mae = None, None
            out.append({
                "lead_pool": pool_name,
                "bucket": bucket,
                "days": days,
                "rows": rows,
                "bias": _round(bias),
                "mae": _round(mae),
                "too_few": days < MIN_DAYS,
            })
    return out


# --- metric 4: rain or dry --------------------------------------------------

def rain_metrics(
    issues_df: pd.DataFrame | None,
    slot: str,
    leads: tuple[int, ...] = HEADLINE_LEADS,
    *,
    wet_mm: float = WET_MM,
    call_pct: float = WET_CALL_PCT,
) -> list[dict]:
    """Hit rate, false alarm ratio, and Brier score next to always-wet and
    always-dry baselines."""
    out = []
    sub = issues_df[issues_df["slot"] == slot] if (issues_df is not None and not issues_df.empty) else pd.DataFrame()
    for lead in leads:
        g = sub[sub["lead"] == lead][["target_date", "precip_chance", "obs_precip"]].dropna() \
            if not sub.empty else pd.DataFrame()
        n = int(g["target_date"].nunique()) if not g.empty else 0
        if n == 0:
            out.append({
                "lead": lead, "n": 0, "wet_days": 0,
                "hit_rate": None, "far": None, "brier": None,
                "always_wet_hit": None, "always_wet_far": None, "always_wet_brier": None,
                "always_dry_hit": None, "always_dry_far": None, "always_dry_brier": None,
                "too_few": True,
            })
            continue
        wet_truth = (g["obs_precip"] >= wet_mm).to_numpy(dtype=bool)
        wet_call = (g["precip_chance"] >= call_pct).to_numpy(dtype=bool)
        prob = (g["precip_chance"].to_numpy(dtype=float)) / 100.0
        y = wet_truth.astype(float)

        tp = int(np.sum(wet_call & wet_truth))
        fp = int(np.sum(wet_call & ~wet_truth))
        fn = int(np.sum(~wet_call & wet_truth))
        wet_days = tp + fn
        dry_days = n - wet_days

        hit_rate = (tp / wet_days) if wet_days > 0 else None
        far = (fp / (tp + fp)) if (tp + fp) > 0 else None
        brier = float(np.mean((prob - y) ** 2))

        aw_hit = 1.0 if wet_days > 0 else None
        aw_far = dry_days / n
        aw_brier = float(np.mean((1.0 - y) ** 2))

        ad_hit = 0.0 if wet_days > 0 else None
        ad_far = None
        ad_brier = float(np.mean((0.0 - y) ** 2))

        out.append({
            "lead": lead, "n": n, "wet_days": wet_days,
            "hit_rate": _round(hit_rate), "far": _round(far), "brier": _round(brier),
            "always_wet_hit": _round(aw_hit), "always_wet_far": _round(aw_far),
            "always_wet_brier": _round(aw_brier),
            "always_dry_hit": _round(ad_hit), "always_dry_far": ad_far,
            "always_dry_brier": _round(ad_brier),
            "too_few": n < MIN_DAYS,
        })
    return out


# --- metric 5: certainty calibration ----------------------------------------

def certainty_band(pct: float) -> str:
    """Group certainty % into 10-point bands: 0 to 9%, ..., 80 to 89%, 90 to 100%."""
    lo = min(90, max(0, int(math.floor(pct / 10.0)) * 10))
    hi = 100 if lo == 90 else lo + 9
    return f"{lo} to {hi}%"


def certainty_calibration(
    issues_by_place: dict[str, pd.DataFrame | None],
    slot: str,
    place_ids: tuple[str, ...] | list[str],
    *,
    tolerance_c: float = cert.TOLERANCE_C,
) -> list[dict]:
    """Share of highs within tolerance_c by 10-point certainty band."""
    frames = []
    for pid in place_ids:
        df = issues_by_place.get(pid)
        if df is None or df.empty:
            continue
        sub = df[df["slot"] == slot][["target_date", "high", "obs_high", "certainty"]].dropna()
        if not sub.empty:
            frames.append(sub)
    if not frames:
        return []
    all_df = pd.concat(frames, ignore_index=True)
    all_df["band"] = all_df["certainty"].map(certainty_band)
    all_df["hit"] = (all_df["high"] - all_df["obs_high"]).abs() <= tolerance_c

    band_order = [f"{lo} to {100 if lo == 90 else lo + 9}%" for lo in range(0, 100, 10)]
    out = []
    for band in band_order:
        g = all_df[all_df["band"] == band]
        if g.empty:
            continue
        days = int(g["target_date"].nunique())
        rows = int(len(g))
        out.append({
            "band": band,
            "days": days,
            "rows": rows,
            "mean_certainty": _round(float(g["certainty"].mean()), 2),
            "within_2c": _round(float(g["hit"].mean())),
            "too_few": days < MIN_DAYS,
        })
    return out


# --- metric 6: sky word (reusing wxc.sky_habit and wxc.sky_store) -----------

def sky_word_metrics(
    store: Path,
    place_id: str,
    window_days: int | None = None,
) -> list[dict]:
    """Score sky/issued.jsonl against GOES-18 sky/truth.jsonl for leads 1 to 3,
    reusing wxc.sky_habit.word4 and wxc.sky_store.read_jsonl."""
    sdir = sky_store.sky_dir(store, place_id)
    issued = sky_store.read_jsonl(sdir / "issued.jsonl")
    truth_rows = sky_store.read_jsonl(sdir / "truth.jsonl")
    truth = {
        r["date"]: r.get("word")
        for r in truth_rows
        if r.get("source") == "goes" and r.get("word") is not None
    }
    matched_by_key: dict[tuple[str, int], dict] = {}
    for r in issued:
        lead = r.get("lead")
        if lead not in sh.LEADS:
            continue
        if r.get("dry") is False:
            continue
        pub = sh.word4(r.get("condition"), bool(r.get("sky_breaks")))
        t = truth.get(r.get("date"))
        if pub is None or t is None:
            continue
        key = (r["date"], int(lead))
        matched_by_key[key] = {"date": r["date"], "lead": int(lead), "pub": pub, "truth": t}

    rows = [matched_by_key[k] for k in sorted(matched_by_key)]
    if window_days is not None and rows:
        valid_dates = sorted({r["date"] for r in rows})
        keep = set(valid_dates[-window_days:])
        rows = [r for r in rows if r["date"] in keep]

    out = []
    for label, lead_filter in (
        ("1", (1,)),
        ("2", (2,)),
        ("3", (3,)),
        ("1-3", (1, 2, 3)),
    ):
        g = [r for r in rows if r["lead"] in lead_filter]
        n = len(g)
        days = len({r["date"] for r in g})
        if n == 0:
            out.append({
                "lead": label, "n": 0, "days": 0,
                "share_right": None, "most_common_word": None, "baseline_share": None,
                "too_few": True,
            })
            continue
        right = sum(1 for r in g if r["pub"] == r["truth"])
        counts = Counter(r["truth"] for r in g)
        # Tie-break alphabetically for determinism.
        mc_word, mc_cnt = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
        out.append({
            "lead": label,
            "n": n,
            "days": days,
            "share_right": _round(right / n),
            "most_common_word": mc_word,
            "baseline_share": _round(mc_cnt / n),
            "too_few": days < MIN_DAYS,
        })
    return out


# --- full analysis ----------------------------------------------------------

def analyze(
    store: Path,
    places: list[dict],
    sources_cfg: dict,
    *,
    window_days: int = 30,
) -> dict:
    """Run all six accuracy sections for both last_30 and all windows."""
    raw_issues: dict[str, pd.DataFrame | None] = {}
    place_status: dict[str, str] = {}
    raw_scores: dict[str, pd.DataFrame] = {}

    for p in places:
        pid = p["id"]
        has_truth = p.get("truth") is not None
        df, status = load_live_issues(store, pid, has_truth_cfg=has_truth)
        raw_issues[pid] = df
        place_status[pid] = status
        raw_scores[pid] = load_live_scores(store, pid)

    windows_out: dict[str, dict] = {}
    for wname, wdays in (("last_30", window_days), ("all", None)):
        win: dict = {
            "temp": {},
            "paired_by_place": {},
            "paired_pooled": {},
            "warm_bias": {},
            "rain": {},
            "certainty": {},
            "sky": {},
        }
        for slot in SLOTS:
            win_issues: dict[str, pd.DataFrame | None] = {}
            for p in places:
                pid = p["id"]
                df = raw_issues[pid]
                if df is None or df.empty:
                    win_issues[pid] = df
                else:
                    slot_df = df[df["slot"] == slot]
                    win_issues[pid] = filter_last_n_dates(
                        slot_df, "target_date", wdays,
                        truth_cols=("obs_high", "obs_low", "obs_precip"),
                    )

            win["temp"][slot] = {
                p["id"]: temp_metrics(win_issues[p["id"]], slot)
                for p in places
            }

            paired_frames_tmax = []
            paired_frames_tmin = []
            win["paired_by_place"][slot] = {"tmax": {}, "tmin": {}}
            for p in places:
                pid = p["id"]
                for var, bucket in (("tmax", paired_frames_tmax), ("tmin", paired_frames_tmin)):
                    pf = build_paired_rows(win_issues[pid], raw_scores[pid], slot, pid, var=var)
                    if not pf.empty:
                        bucket.append(pf)
                        per_lead = summarize_paired(pf[pf["lead"].isin(HEADLINE_LEADS)], ("lead", "comparator"))
                        pooled_place = summarize_paired(pf, ("comparator",))
                        for r in pooled_place:
                            r["lead"] = "1-7"
                        win["paired_by_place"][slot][var][pid] = per_lead + pooled_place
                    else:
                        win["paired_by_place"][slot][var][pid] = []

            win["paired_pooled"][slot] = {}
            for var, frames in (("tmax", paired_frames_tmax), ("tmin", paired_frames_tmin)):
                if frames:
                    all_p = pd.concat(frames, ignore_index=True)
                    per_lead = summarize_paired(all_p[all_p["lead"].isin(HEADLINE_LEADS)], ("lead", "comparator"))
                    pooled_all = summarize_paired(all_p, ("comparator",))
                    for r in pooled_all:
                        r["lead"] = "1-7"
                    win["paired_pooled"][slot][var] = per_lead + pooled_all
                else:
                    win["paired_pooled"][slot][var] = []

            win["warm_bias"][slot] = {}
            for pid in WARM_PLACES:
                if pid in win_issues:
                    win["warm_bias"][slot][pid] = {
                        "with_dec16": warm_bias_check(win_issues[pid], slot),
                        "without_dec16": warm_bias_check(
                            win_issues[pid], slot, exclude_date=EXCLUDE_COLD_DATE
                        ),
                    }

            win["rain"][slot] = {
                p["id"]: rain_metrics(win_issues[p["id"]], slot)
                for p in places
            }

            all_pids = [p["id"] for p in places]
            four_pids = [pid for pid in STARTING_FOUR if pid in win_issues]
            win["certainty"][slot] = {
                "all_places": certainty_calibration(win_issues, slot, all_pids),
                "starting_four": certainty_calibration(win_issues, slot, four_pids),
            }

        win["sky"] = {p["id"]: sky_word_metrics(store, p["id"], window_days=wdays) for p in places}
        windows_out[wname] = win

    # Date span summary per place (morning slot, all dates with truth).
    date_spans: dict[str, tuple[str | None, str | None, int]] = {}
    for p in places:
        pid = p["id"]
        df = raw_issues[pid]
        if df is None or df.empty:
            date_spans[pid] = (None, None, 0)
        else:
            m = filter_last_n_dates(
                df[df["slot"] == "morning"], "target_date", None,
                truth_cols=("obs_high", "obs_low", "obs_precip"),
            )
            dates = sorted(m["target_date"].dropna().unique())
            if dates:
                date_spans[pid] = (dates[0].isoformat(), dates[-1].isoformat(), len(dates))
            else:
                date_spans[pid] = (None, None, 0)

    return {
        "places": places,
        "source_labels": sources_cfg.get("labels", {}),
        "place_status": place_status,
        "date_spans": date_spans,
        "windows": windows_out,
    }


# --- CSV output -------------------------------------------------------------

CSV_FIELDS = [
    "snapshot", "section", "window", "slot", "place", "var", "lead",
    "comparator", "bucket", "n_days", "n_rows", "status",
    "metric_a", "metric_b", "metric_c", "ci_lo", "ci_hi", "note",
]


def _fmt_csv(v) -> str:
    if v is None:
        return ""
    return str(v)


def build_summary_rows(results: dict, snapshot: str) -> list[dict]:
    rows: list[dict] = []
    status_map = results["place_status"]

    def add(**kw):
        rec = {k: "" for k in CSV_FIELDS}
        rec["snapshot"] = snapshot
        for k, v in kw.items():
            rec[k] = _fmt_csv(v)
        rows.append(rec)

    for wname in ("last_30", "all"):
        win = results["windows"][wname]
        for slot in SLOTS:
            for p in results["places"]:
                pid = p["id"]
                st = status_map[pid]
                for r in win["temp"][slot][pid]:
                    row_status = st if st != "ok" else ("too_few" if r["too_few"] else "ok")
                    add(
                        section="temp", window=wname, slot=slot, place=pid,
                        var=r["var"], lead=r["lead"],
                        n_days=r["n"], n_rows=r["n"], status=row_status,
                        metric_a=r["mae"], metric_b=r["bias"],
                        note="metric_a=mae_c;metric_b=bias_c",
                    )

            for var in ("tmax", "tmin"):
                for p in results["places"]:
                    pid = p["id"]
                    for r in win["paired_by_place"][slot][var].get(pid, []):
                        add(
                            section="paired_place", window=wname, slot=slot, place=pid,
                            var=var, lead=r["lead"], comparator=r["comparator"],
                            n_days=r["n_days"], n_rows=r["n_rows"],
                            status="too_few" if r["too_few"] else "ok",
                            metric_a=r["ours_mae"], metric_b=r["other_mae"], metric_c=r["diff"],
                            ci_lo=r["ci_lo"], ci_hi=r["ci_hi"],
                            note="metric_a=ours_mae_c;metric_b=other_mae_c;metric_c=diff_c",
                        )
                for r in win["paired_pooled"][slot].get(var, []):
                    add(
                        section="paired_pooled", window=wname, slot=slot, place="pooled",
                        var=var, lead=r["lead"], comparator=r["comparator"],
                        n_days=r["n_days"], n_rows=r["n_rows"],
                        status="too_few" if r["too_few"] else "ok",
                        metric_a=r["ours_mae"], metric_b=r["other_mae"], metric_c=r["diff"],
                        ci_lo=r["ci_lo"], ci_hi=r["ci_hi"],
                        note="pooled_not_independent;metric_c=ours_minus_other_mae_c",
                    )

            for pid, splits in win["warm_bias"][slot].items():
                for tag, items in splits.items():
                    for r in items:
                        add(
                            section="warm_bias", window=wname, slot=slot, place=pid,
                            var="high", lead=r["lead_pool"], comparator=tag, bucket=r["bucket"],
                            n_days=r["days"], n_rows=r["rows"],
                            status="too_few" if r["too_few"] else "ok",
                            metric_a=r["bias"], metric_b=r["mae"],
                            note="pooled_leads_not_independent;metric_a=bias_c;metric_b=mae_c",
                        )

            for p in results["places"]:
                pid = p["id"]
                st = status_map[pid]
                for r in win["rain"][slot][pid]:
                    row_status = st if st != "ok" else ("too_few" if r["too_few"] else "ok")
                    add(
                        section="rain", window=wname, slot=slot, place=pid,
                        var="precip", lead=r["lead"],
                        n_days=r["n"], n_rows=r["n"], status=row_status,
                        metric_a=r["hit_rate"], metric_b=r["far"], metric_c=r["brier"],
                        note=(
                            f"wet_days={r['wet_days']};aw_hit={r['always_wet_hit']};"
                            f"aw_far={r['always_wet_far']};aw_brier={r['always_wet_brier']};"
                            f"ad_brier={r['always_dry_brier']}"
                        ),
                    )

            for scope, items in win["certainty"][slot].items():
                for r in items:
                    add(
                        section="certainty", window=wname, slot=slot, place=scope,
                        var="high", bucket=r["band"],
                        n_days=r["days"], n_rows=r["rows"],
                        status="too_few" if r["too_few"] else "ok",
                        metric_a=r["mean_certainty"], metric_b=r["within_2c"],
                        note="pooled_not_independent;metric_a=mean_cert_pct;metric_b=within_2c_share",
                    )

        for p in results["places"]:
            pid = p["id"]
            for r in win["sky"][pid]:
                add(
                    section="sky", window=wname, slot="published", place=pid,
                    var="sky_word", lead=r["lead"], comparator=r["most_common_word"] or "",
                    n_days=r["days"], n_rows=r["n"],
                    status="too_few" if r["too_few"] else "ok",
                    metric_a=r["share_right"], metric_b=r["baseline_share"],
                    note="metric_a=share_right;metric_b=most_common_baseline",
                )
    return rows


def write_summary_csv(results: dict, path: Path, snapshot: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = build_summary_rows(results, snapshot)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


# --- Markdown report (under 120 lines) --------------------------------------

def _cell_temp(r: dict, status: str) -> str:
    if status == "no_station_truth":
        return "no station truth"
    if status == "empty":
        return "empty"
    if r["too_few"]:
        return f"too few (n={r['n']})"
    return f"{r['mae']:.2f} / {r['bias']:+.2f} (n={r['n']})"


def _cell_rain(r: dict, status: str) -> str:
    if status == "no_station_truth":
        return "no station truth"
    if status == "empty":
        return "empty"
    if r["too_few"]:
        return f"too few (n={r['n']})"
    return f"{fmt_pct(r['hit_rate'])} / {fmt_pct(r['far'])} / {r['brier']:.3f} (n={r['n']})"


def _build_findings_and_followups(results: dict) -> tuple[list[str], list[str]]:
    """Build 5 plain-language bullets (worst problem first) and up to 3
    evidence-backed follow-ups using only numbers computed by the script."""
    win = results["windows"]["last_30"]
    status_map = results["place_status"]
    scored: list[tuple[float, str]] = []
    followups: list[str] = []

    # 1. Warm bias on cold days at Kitimat / Terrace
    warm_notes = []
    worst_warm = 0.0
    for pid in WARM_PLACES:
        wb = win["warm_bias"]["morning"].get(pid, {})
        w_all = {r["lead_pool"]: r for r in wb.get("with_dec16", []) if r["bucket"] == "le_2c"}
        w_no = {r["lead_pool"]: r for r in wb.get("without_dec16", []) if r["bucket"] == "le_2c"}
        r13 = w_all.get("1-3")
        r13_no = w_no.get("1-3")
        if r13 and r13["bias"] is not None:
            worst_warm = max(worst_warm, abs(r13["bias"]))
            no_str = (
                f"without 16 Dec: {fmt_delta_cf(r13_no['bias'], signed=True)} ({r13_no['days']}d)"
                if (r13_no and r13_no["bias"] is not None)
                else "without 16 Dec: 0d"
            )
            warm_notes.append(
                f"{pid} leads 1 to 3 at {fmt_abs_cf(WARM_SPLIT_C)} or lower: "
                f"{fmt_delta_cf(r13['bias'], signed=True)} ({r13['days']}d, {r13['rows']} rows; {no_str})"
            )
    if warm_notes:
        fewest = min(
            r["days"] for pid in WARM_PLACES
            for r in win["warm_bias"]["morning"].get(pid, {}).get("with_dec16", [])
            if r["bucket"] == "le_2c" and r["lead_pool"] == "1-3" and r["days"]
        )
        few = fewest < 10
        scored.append((
            3.0 if few else 10.0 + worst_warm,
            ("Too few cold days to say whether highs run warm on cold days: " if few
             else "Cold-day high bias (pooled leads, not independent): ") + "; ".join(warm_notes) + ".",
        ))
        if worst_warm >= 0.8:
            followups.append(
                "Inspect cold-day high errors at Kitimat and Terrace once 10 or more cold days accrue "
                "(evidence: " + "; ".join(warm_notes) + ")."
            )
    else:
        scored.append((
            1.0,
            f"Cold-day warm bias check at {fmt_abs_cf(WARM_SPLIT_C)} or lower has no scored cold days yet.",
        ))

    # 2. Temperature headline across places with n >= 10
    for var in ("low", "high"):
        temp_ok = []
        for p in results["places"]:
            pid = p["id"]
            for r in win["temp"]["morning"][pid]:
                if not (r["var"] == var and r["lead"] == 1 and not r["too_few"] and r["mae"] is not None):
                    continue
                temp_ok.append((r["mae"], pid, r))
        if not temp_ok:
            scored.append((2.0, f"No place has 10 or more scored {var}s at lead 1 yet."))
            continue
        temp_ok.sort(key=lambda t: t[:2], reverse=True)
        parts = [
            f"{pid} {fmt_delta_cf(r['mae'])} miss, bias {fmt_delta_cf(r['bias'], signed=True)} (n={r['n']})"
            for _, pid, r in temp_ok
        ]
        scored.append((
            8.0 + temp_ok[0][0],
            f"Next-day {var}s, places with 10+ days: " + "; ".join(parts) + ".",
        ))

    # 3. Paired comparison vs plain mean (pooled tmax leads 1 to 7)
    pm_rows = [
        r for r in win["paired_pooled"]["morning"].get("tmax", [])
        if r["lead"] == "1-7" and r["comparator"] == "plain_mean"
    ]
    if pm_rows:
        pm = pm_rows[0]
        clear = pm["ci_lo"] is not None and (pm["ci_lo"] > 0 or pm["ci_hi"] < 0)
        side = "behind" if (pm["diff"] or 0.0) > 0 else "ahead of"
        sev = 9.0 + max(0.0, pm["diff"] or 0.0) if (pm["diff"] or 0.0) > 0 else 4.0
        scored.append((
            sev,
            f"Paired highs (leads 1 to 7 pooled, not independent): our weighted consensus is {side} "
            f"the plain mean{'' if clear else ', but not clearly'}: {fmt_delta_cf(pm['diff'], signed=True)} "
            f"(95% CI {fmt_delta_cf(pm['ci_lo'], signed=True)} to {fmt_delta_cf(pm['ci_hi'], signed=True)}, "
            f"{pm['n_days']}d, {pm['n_rows']} rows).",
        ))
        if (pm["diff"] or 0.0) > 0:
            followups.append(
                f"Review weighting vs plain mean once more days accumulate "
                f"(evidence: pooled tmax diff {fmt_delta_cf(pm['diff'], signed=True)}, "
                f"95% CI {fmt_delta_cf(pm['ci_lo'], signed=True)} to {fmt_delta_cf(pm['ci_hi'], signed=True)})."
            )
    else:
        scored.append((1.5, "No paired deterministic source rows available yet for morning highs."))

    # 4. Rain or dry (lead 1 across places with n >= 10)
    rain_ok = []
    for p in results["places"]:
        pid = p["id"]
        for r in win["rain"]["morning"][pid]:
            if r["lead"] == 1 and not r["too_few"] and r["brier"] is not None:
                rain_ok.append((r["brier"] - (r["always_wet_brier"] or 0.0), pid, r))
    if rain_ok:
        rain_ok.sort(reverse=True)
        parts = [
            f"{pid} hit {fmt_pct(r['hit_rate'])}, FAR {fmt_pct(r['far'])}, "
            f"Brier {r['brier']:.3f} vs wet {r['always_wet_brier']:.3f} / dry {r['always_dry_brier']:.3f} (n={r['n']})"
            for _, pid, r in rain_ok
        ]
        scored.append((
            6.0 + max(0.0, rain_ok[0][0] * 10.0),
            f"Lead-1 rain/dry (wet >= {fmt_mm_in(WET_MM)}, call >= 50%): " + "; ".join(parts) + ".",
        ))
    else:
        scored.append((
            2.5,
            f"Rain/dry (wet >= {fmt_mm_in(WET_MM)}, call >= 50%) has fewer than 10 days at every place at lead 1.",
        ))

    # 5. Certainty and sky words
    cert_rows = [r for r in win["certainty"]["morning"]["all_places"] if not r["too_few"]]
    worst_cal = 0.0
    cert_text = "Certainty bands all have fewer than 10 distinct days."
    if cert_rows:
        gaps = [((r["mean_certainty"] / 100.0) - r["within_2c"], r) for r in cert_rows]
        gaps.sort(key=lambda x: abs(x[0]), reverse=True)
        worst_cal = abs(gaps[0][0])
        top = gaps[0][1]
        cert_text = (
            f"Certainty (pooled, not independent): widest band gap is {top['band']} "
            f"(said {top['mean_certainty']:.1f}%, saw {fmt_pct(top['within_2c'])} within {fmt_delta_cf(cert.TOLERANCE_C)}, "
            f"{top['days']}d, {top['rows']} rows)."
        )
        if worst_cal >= 0.10:
            followups.append(
                f"Check Certainty calibration in {top['band']} once 30+ days exist "
                f"(evidence: said {top['mean_certainty']:.1f}% vs saw {fmt_pct(top['within_2c'])}, {top['days']}d)."
            )
    sky_n = sum(r["n"] for p in results["places"] for r in win["sky"][p["id"]] if r["lead"] == "1-3")
    scored.append((
        5.0 + worst_cal * 10.0,
        f"{cert_text} Sky words (GOES-18, leads 1 to 3): {sky_n} dry-day rows matched across all places.",
    ))

    if len(followups) < 3:
        followups.append(
            "Re-run this report after 30 full target dates accrue for the 8 newer places and Yuma "
            "(evidence: most newer places have fewer than 10 scored days and Yuma is empty)."
        )

    scored.sort(key=lambda x: -x[0])
    bullets = [text for _, text in scored[:6]]
    return bullets, followups[:3]


def render_report_md(results: dict, snapshot: str) -> str:
    win = results["windows"]["last_30"]
    status_map = results["place_status"]
    labels = results["source_labels"]
    bullets, followups = _build_findings_and_followups(results)

    lines: list[str] = [
        f"# Recent live accuracy (snapshot `{snapshot}`)",
        "",
        "Morning issue (`slot=morning`), last 30 target dates with truth (evening slot and all-dates window are in `summary.csv`). Units: C (1.0 C = 1.8 F), mm (25.4 mm = 1.00 in). Signed error = ours minus seen (positive = too warm).",
        "",
        "## Key findings (worst problem first)",
    ]
    for b in bullets:
        lines.append(f"- {b}")

    # Table 1: High and low per place
    lines += [
        "",
        "## 1. High and low accuracy (morning, last 30 truth dates; MAE / bias C (n))",
        "| Place | High L1 | High L3 | High L5 | High L7 | Low L1 | Low L3 | Low L5 | Low L7 |",
        "|-|-|-|-|-|-|-|-|-|",
    ]
    for p in results["places"]:
        pid = p["id"]
        st = status_map[pid]
        tmap = {(r["var"], r["lead"]): r for r in win["temp"]["morning"][pid]}
        if st in ("no_station_truth", "empty"):
            lbl = "no station truth" if st == "no_station_truth" else "empty"
            lines.append(f"| {p['name']} | {lbl} | {lbl} | {lbl} | {lbl} | {lbl} | {lbl} | {lbl} | {lbl} |")
        else:
            lines.append(
                f"| {p['name']} | {_cell_temp(tmap[('high', 1)], st)} | {_cell_temp(tmap[('high', 3)], st)} "
                f"| {_cell_temp(tmap[('high', 5)], st)} | {_cell_temp(tmap[('high', 7)], st)} "
                f"| {_cell_temp(tmap[('low', 1)], st)} | {_cell_temp(tmap[('low', 3)], st)} "
                f"| {_cell_temp(tmap[('low', 5)], st)} | {_cell_temp(tmap[('low', 7)], st)} |"
            )

    # Table 2: Paired vs deterministic sources and plain mean (pooled leads 1-7, tmax)
    lines += [
        "",
        "## 2. Paired highs vs sources (leads 1 to 7 pooled, not independent; diff = ours minus other MAE, C)",
        "| Comparator | Ours MAE | Other MAE | Diff (95% block CI, 3d) | Days (rows) |",
        "|-| -:| -:| -:| -:|",
    ]
    pooled_tmax = [
        r for r in win["paired_pooled"]["morning"].get("tmax", []) if r["lead"] == "1-7"
    ]
    pooled_tmax.sort(key=lambda r: (0 if r["comparator"] == "plain_mean" else 1, r["comparator"]))
    if pooled_tmax:
        for r in pooled_tmax:
            cname = "Plain mean" if r["comparator"] == "plain_mean" else labels.get(r["comparator"], r["comparator"])
            if r["too_few"]:
                lines.append(f"| {cname} | too few | too few | too few | {r['n_days']} ({r['n_rows']}) |")
            else:
                lines.append(
                    f"| {cname} | {r['ours_mae']:.2f} | {r['other_mae']:.2f} "
                    f"| {r['diff']:+.2f} ({r['ci_lo']:+.2f} to {r['ci_hi']:+.2f}) | {r['n_days']} ({r['n_rows']}) |"
                )
    else:
        lines.append("| none | n/a | n/a | n/a | 0 (0) |")

    # Table 3: Warm bias check
    lines += [
        "",
        f"## 3. Warm bias check at Kitimat and Terrace (obs high <= {fmt_abs_cf(WARM_SPLIT_C)} vs above; pooled leads, not independent)",
        "| Place | Leads | Obs high | Signed err C (days, rows) | Without 16 Dec 2026 |",
        "|-|-|-|-|-|",
    ]
    for pid in WARM_PLACES:
        wb = win["warm_bias"]["morning"].get(pid)
        if not wb:
            continue
        w_no = {(r["lead_pool"], r["bucket"]): r for r in wb["without_dec16"]}
        for r in wb["with_dec16"]:
            rn = w_no[(r["lead_pool"], r["bucket"])]
            b_lbl = "<= 2 C" if r["bucket"] == "le_2c" else "> 2 C"
            cur = f"too few ({r['days']}d, {r['rows']}r)" if r["too_few"] else f"{r['bias']:+.2f} ({r['days']}d, {r['rows']}r)"
            wo = f"too few ({rn['days']}d, {rn['rows']}r)" if rn["too_few"] else f"{rn['bias']:+.2f} ({rn['days']}d, {rn['rows']}r)"
            if r["bias"] is not None and r["too_few"]:
                cur = f"too few (n={r['days']}d, {r['rows']}r; raw {r['bias']:+.2f})"
            if rn["bias"] is not None and rn["too_few"]:
                wo = f"too few (n={rn['days']}d, {rn['rows']}r; raw {rn['bias']:+.2f})"
            lines.append(f"| {pid} | {r['lead_pool']} | {b_lbl} | {cur} | {wo} |")

    # Table 4: Rain or dry
    lines += [
        "",
        f"## 4. Rain or dry (morning; wet >= {fmt_mm_in(WET_MM)}, call >= 50%; Hit / FAR / Brier (n))",
        "| Place | Lead 1 | Lead 3 | Lead 5 | Lead 7 | L1 wet / dry Brier |",
        "|-|-|-|-|-|-|",
    ]
    for p in results["places"]:
        pid = p["id"]
        st = status_map[pid]
        rmap = {r["lead"]: r for r in win["rain"]["morning"][pid]}
        if st in ("no_station_truth", "empty"):
            lbl = "no station truth" if st == "no_station_truth" else "empty"
            lines.append(f"| {p['name']} | {lbl} | {lbl} | {lbl} | {lbl} | {lbl} |")
        else:
            r1 = rmap[1]
            base = (
                f"too few (n={r1['n']})"
                if r1["too_few"]
                else f"{r1['always_wet_brier']:.3f} / {r1['always_dry_brier']:.3f}"
            )
            lines.append(
                f"| {p['name']} | {_cell_rain(rmap[1], st)} | {_cell_rain(rmap[3], st)} "
                f"| {_cell_rain(rmap[5], st)} | {_cell_rain(rmap[7], st)} | {base} |"
            )

    # Table 5: Certainty calibration
    lines += [
        "",
        f"## 5. Certainty calibration (morning, within {fmt_delta_cf(cert.TOLERANCE_C)}; pooled, not independent)",
        "| Band | All places: within 2 C (days, rows) | Starting four: within 2 C (days, rows) |",
        "|-|-|-|",
    ]
    all_c = {r["band"]: r for r in win["certainty"]["morning"]["all_places"]}
    four_c = {r["band"]: r for r in win["certainty"]["morning"]["starting_four"]}
    bands = sorted(set(all_c) | set(four_c), key=lambda b: int(b.split()[0]))
    if bands:
        for b in bands:
            ra, rf = all_c.get(b), four_c.get(b)
            sa = "n/a" if not ra else (f"too few ({ra['days']}d, {ra['rows']}r)" if ra["too_few"] else f"{fmt_pct(ra['within_2c'])} ({ra['days']}d, {ra['rows']}r)")
            sf = "n/a" if not rf else (f"too few ({rf['days']}d, {rf['rows']}r)" if rf["too_few"] else f"{fmt_pct(rf['within_2c'])} ({rf['days']}d, {rf['rows']}r)")
            lines.append(f"| {b} | {sa} | {sf} |")
    else:
        lines.append("| none | n/a | n/a |")

    # Table 6: Sky words
    lines += [
        "",
        "## 6. Sky word (leads 1 to 3 vs GOES-18; dry days only; pooled is not independent)",
        "| Place | L1 | L2 | L3 | Pooled 1 to 3 | Most common baseline (1 to 3) |",
        "|-|-|-|-|-|-|",
    ]
    for p in results["places"]:
        pid = p["id"]
        smap = {r["lead"]: r for r in win["sky"][pid]}
        cells = []
        for ld in ("1", "2", "3", "1-3"):
            sr = smap[ld]
            if sr["too_few"]:
                cells.append(f"too few (n={sr['n']})")
            else:
                cells.append(f"{fmt_pct(sr['share_right'])} (n={sr['n']})")
        r13 = smap["1-3"]
        base = "too few" if r13["too_few"] else f"{fmt_pct(r13['baseline_share'])} ({r13['most_common_word']})"
        lines.append(f"| {p['name']} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {base} |")

    # Limits & Follow-ups
    lines += [
        "",
        "## Limits and follow-ups",
        "- Sample length: live record starts late Nov 2026 for the starting places and about 12 Dec 2026 for the 8 newer places. Yuma is empty; Lakelse Lake, MK Bay Marina and Tsawwassen have no station truth (sky word scored only).",
        "- Dependence and pull timing: pooling across leads or nearby places reuses the same weather days. Individual sources in `live_scores.csv` keep the last pull of each issue date (`wxc.score.live_summary`), while morning `live_issues.csv` is issued near 13:00 UTC.",
    ]
    for fup in followups:
        lines.append(f"- Follow-up: {fup}")

    return "\n".join(lines) + "\n"


def write_report_md(results: dict, path: Path, snapshot: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = render_report_md(results, snapshot)
    path.write_text(text, encoding="utf-8")
    return text


def run(
    store: Path,
    places_path: Path,
    sources_path: Path,
    out_dir: Path,
    *,
    snapshot: str = "72c7e33b6",
    window_days: int = 30,
) -> dict:
    places = json.loads(places_path.read_text(encoding="utf-8"))["places"]
    sources_cfg = json.loads(sources_path.read_text(encoding="utf-8"))
    results = analyze(store, places, sources_cfg, window_days=window_days)
    write_summary_csv(results, out_dir / "summary.csv", snapshot)
    write_report_md(results, out_dir / "results.md", snapshot)
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", type=Path, default=ROOT / "data" / "store")
    ap.add_argument("--places", type=Path, default=ROOT / "config" / "places.json")
    ap.add_argument("--sources", type=Path, default=ROOT / "config" / "sources.json")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "research" / "recent_accuracy")
    ap.add_argument("--snapshot", type=str, default="72c7e33b6")
    ap.add_argument("--window-days", type=int, default=30)
    args = ap.parse_args(argv)
    run(
        args.store,
        args.places,
        args.sources,
        args.out_dir,
        snapshot=args.snapshot,
        window_days=args.window_days,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
