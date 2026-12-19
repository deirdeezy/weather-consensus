"""Offline cold-nights test registered in docs/research/cold_lows/PREREGISTRATION.md."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import rain_amount_v2 as v2
from wxc.consensus import temperature_consensus

ROOT = v2.v1.bt.ROOT
OUT = ROOT / "docs/research/cold_lows"
REG = OUT / "PREREGISTRATION.md"
RESULT = OUT / "results.md"
STATE = OUT / "verdict.json"
CACHE = ROOT / "data/cache/cold_lows"

SEEN_V1 = ["kitimat", "squamish", "powell-river", "victoria", "vancouver", "ottawa", "yuma"]
ROW_COLS = ["place", "winter", "date", "lead", "low", "raw", "shipped", "eased"]


def ease(raw, shipped):
    """Ease habit-fix cooling on freezing raw lows. NaN in, NaN out."""
    scalar = np.ndim(raw) == 0 and np.ndim(shipped) == 0
    r = raw.astype(float) if isinstance(raw, pd.Series) else pd.Series(raw, dtype=float)
    s = shipped.astype(float) if isinstance(shipped, pd.Series) else pd.Series(shipped, dtype=float)
    b = r - s
    k = ((r + 5.0) / 5.0).clip(0.0, 1.0)
    out = s.where(~(b > 0), r - k * b)
    out = out.where(r.notna() & s.notna())
    if scalar:
        return float(out.iloc[0])
    return out


def rows(place, obs, models, dates, start, winter=""):
    """Compute lead 1 to 5 lows (station, raw R, shipped S, eased) for one place."""
    obs = obs.reindex(dates.date)
    parts = []
    for lead in v2.sd.LEADS:
        F = v2.v1.bt.frame(models, lead, "tmin", obs.index)
        tc = temperature_consensus(F, obs.tmin, lead)
        w_cols = [c for c in tc.columns if c.startswith("w_")]
        w = tc[w_cols].copy()
        w.columns = [c[2:] for c in w_cols]
        has = w.notna().any(axis=1)
        raw = (F.reindex(columns=w.columns) * w).sum(axis=1).where(has)
        shipped = tc["consensus"]
        eased = ease(raw, shipped)
        df = pd.DataFrame({
            "place": place,
            "winter": winter,
            "date": dates,
            "lead": lead,
            "low": obs.tmin.to_numpy(dtype=float),
            "raw": raw.to_numpy(dtype=float),
            "shipped": shipped.to_numpy(dtype=float),
            "eased": eased.to_numpy(dtype=float),
        })
        valid = df[df["date"] >= pd.Timestamp(start)].dropna(subset=["low", "raw", "shipped"])
        parts.append(valid)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=ROW_COLS)


def winter_rows(place, obs, models):
    """Compute both pre-registered winters for one snow_depth-cached station."""
    parts = []
    for w, (start, end) in v2.sd.WINTERS.items():
        dates = pd.date_range(v2.sd.fetch_spans()[w][0], end)
        parts.append(rows(place, obs, models, dates, pd.Timestamp(start), winter=w))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=ROW_COLS)


def seen():
    """Collect the eight seen places (seven via rain_amount inputs, Terrace A via snow_depth cache)."""
    parts = []
    for place in SEEN_V1:
        obs, models = v2.v1.inputs(place, False)
        frames = [d for m in models.values() for d in m.values()]
        first = max(obs.index.min(), min(d.index.min() for d in frames))
        last = min(obs.index.max(), max(d.index.max() for d in frames))
        if place == "kitimat":
            first = max(first, pd.Timestamp("2025-11-01").date())
            last = min(last, pd.Timestamp("2026-10-31").date())
        dates = pd.date_range(first, last)
        start = dates[0] + pd.Timedelta(days=60)
        if place not in v2.v1.DEV:
            start = max(start, v2.v1.START)
        parts.append(rows(place, obs, models, dates, start, winter=""))
    cid = v2.sd.TERRACE_A
    if not v2.sd.cached_complete(cid):
        raise ValueError(f"Incomplete model cache at {cid}")
    obs = v2.sd.parse_station(json.loads((v2.sd.CACHE / "eccc" / f"daily_{cid}.json").read_text()))
    parts.append(winter_rows("Terrace A", obs, v2.sd.load_models(cid)))
    return pd.concat(parts, ignore_index=True)


def fresh():
    """Collect the 11 unseen BC stations over both winters."""
    parts = []
    for cid, name in v2.stations().items():
        if not v2.sd.cached_complete(cid):
            raise ValueError(f"Incomplete model cache at {cid}")
        obs = v2.sd.parse_station(json.loads((v2.sd.CACHE / "eccc" / f"daily_{cid}.json").read_text()))
        parts.append(winter_rows(name, obs, v2.sd.load_models(cid)))
    return pd.concat(parts, ignore_index=True)


def mae(a, col):
    return float((a[col] - a["low"]).abs().mean()) if len(a) else float("nan")


def rms(a, col):
    return float(np.sqrt(((a[col] - a["low"]) ** 2).mean())) if len(a) else float("nan")


def bias(a, col):
    return float((a[col] - a["low"]).mean()) if len(a) else float("nan")


def pct_change(a):
    s = mae(a, "shipped")
    e = mae(a, "eased")
    if not np.isfinite(s) or s == 0:
        return float("nan")
    return float(100.0 * (e / s - 1.0))


def interval(a):
    """95% block bootstrap interval for eased minus shipped MAE on 7-day winter blocks."""
    if a.empty:
        return np.array([np.nan, np.nan])
    frame = a if pd.api.types.is_datetime64_any_dtype(a["date"]) else a.assign(date=pd.to_datetime(a["date"]))
    delta = (frame["eased"] - frame["low"]).abs() - (frame["shipped"] - frame["low"]).abs()
    stats = delta.groupby(v2.blocks(frame)).agg(["sum", "size"])
    draws = np.random.default_rng(0).integers(len(stats), size=(1000, len(stats)))
    means = stats["sum"].to_numpy()[draws].sum(1) / stats["size"].to_numpy()[draws].sum(1)
    return np.percentile(means, [2.5, 97.5])


def temp_cf(c, nd=1):
    if c is None or not np.isfinite(c):
        return "n/a"
    return f"{c:.{nd}f} C ({c * 1.8 + 32.0:.{nd}f} F)"


def diff_cf(c, nd=3, signed=False):
    if c is None or not np.isfinite(c):
        return "n/a"
    fmt = f"+.{nd}f" if signed else f".{nd}f"
    return f"{c:{fmt}} C ({c * 1.8:{fmt}} F)"


def marks(frame):
    """Evaluate pass marks 0 to 7 and return verdict (PASS, FAIL or TOO LITTLE DATA)."""
    a = frame.copy()
    if not a.empty:
        a["date"] = pd.to_datetime(a["date"])

    freezing = a[a["raw"] < 0]
    acted = freezing[freezing["raw"] > freezing["shipped"]]

    # Mark 0: Enough data
    n_acted = int(len(acted))
    n_dates = int(acted["date"].nunique()) if len(acted) else 0
    n_stations = int(acted["place"].nunique()) if len(acted) else 0
    m0_ok = n_acted >= 300 and n_dates >= 40 and n_stations >= 6

    # Mark 1: Closer
    s_mae = mae(freezing, "shipped")
    e_mae = mae(freezing, "eased")
    chg = pct_change(freezing)
    lo, hi = interval(freezing)
    m1_ok = bool(len(freezing) and np.isfinite(s_mae) and e_mae <= 0.98 * s_mae and hi < 0)

    # Mark 2: Both winters
    winters_info = {}
    for w in v2.sd.WINTERS:
        g = freezing[freezing["winter"] == w]
        ws, we = mae(g, "shipped"), mae(g, "eased")
        winters_info[w] = {
            "rows": int(len(g)),
            "shipped_mae": ws,
            "eased_mae": we,
            "change_pct": pct_change(g),
            "lower": bool(len(g) and we < ws),
        }
    m2_ok = all(v["lower"] for v in winters_info.values())

    # Mark 3: Less lopsided
    cold_fc = a[a["shipped"] <= -2.0]
    s_bias = bias(cold_fc, "shipped")
    e_bias = bias(cold_fc, "eased")
    m3_ok = bool(len(cold_fc) and abs(e_bias) < abs(s_bias))

    # Mark 4: Truly cold nights
    truly_cold = a[a["low"] <= -2.0]
    tc_s_mae = mae(truly_cold, "shipped")
    tc_e_mae = mae(truly_cold, "eased")
    m4_ok = bool(len(truly_cold) and tc_e_mae <= tc_s_mae)

    # Mark 5: Frost still called
    frost = a[a["low"] <= 0.0]
    s_frost = float((frost["shipped"] <= 0.0).mean()) if len(frost) else float("nan")
    e_frost = float((frost["eased"] <= 0.0).mean()) if len(frost) else float("nan")
    frost_pts = float(100.0 * (e_frost - s_frost)) if len(frost) else float("nan")
    m5_ok = bool(len(frost) and e_frost >= s_frost - 0.02)

    # Mark 6: No station hurt
    eligible = {s: g for s, g in freezing.groupby("place") if len(g) >= 30}
    station_changes = {s: pct_change(g) for s, g in eligible.items()}
    worst_station = max(station_changes, key=station_changes.get) if station_changes else None
    worst_change = station_changes[worst_station] if worst_station is not None else float("nan")
    m6_ok = all(mae(g, "eased") <= 1.03 * mae(g, "shipped") for g in eligible.values())

    # Mark 7: Root mean square
    s_rms = rms(freezing, "shipped")
    e_rms = rms(freezing, "eased")
    m7_ok = bool(len(freezing) and e_rms <= s_rms)

    def item(number, name, needed, got, passed, numbers):
        return {
            "number": number,
            "name": name,
            "needed": needed,
            "got": got,
            "pass": bool(passed),
            "numbers": numbers,
        }

    ci_text = (
        f"[{lo:.4f}, {hi:.4f}] C ([{lo * 1.8:.4f}, {hi * 1.8:.4f}] F)"
        if np.isfinite(lo) and np.isfinite(hi) else "n/a"
    )
    winters_text = ", ".join(
        f"{w}: {diff_cf(v['shipped_mae'])} to {diff_cf(v['eased_mae'])} ({v['change_pct']:+.2f}%)"
        if np.isfinite(v["change_pct"]) else f"{w}: n/a"
        for w, v in winters_info.items()
    )
    worst_text = (
        f"worst of {len(eligible)}: {worst_station} {worst_change:+.2f}%"
        if worst_station is not None else "0 stations with 30+ freezing rows"
    )
    frost_text = (
        f"{100 * s_frost:.2f}% to {100 * e_frost:.2f}% ({frost_pts:+.2f} points, {len(frost)} rows)"
        if len(frost) else "0 rows"
    )

    items = [
        item(0, "Enough data",
             "300+ freezing rows with B > 0, 40+ dates, 6+ stations",
             f"{n_acted} rows, {n_dates} dates, {n_stations} stations",
             m0_ok,
             {"rows": n_acted, "dates": n_dates, "stations": n_stations}),
        item(1, "Closer",
             "MAE at least 2% lower on freezing rows and 95% CI below 0",
             f"{diff_cf(s_mae)} to {diff_cf(e_mae)} ({chg:+.2f}%), 95% CI {ci_text}"
             if np.isfinite(chg) else "n/a",
             m1_ok,
             {"rows": int(len(freezing)), "shipped_mae": s_mae, "eased_mae": e_mae,
              "change_pct": chg, "ci95_low": float(lo), "ci95_high": float(hi)}),
        item(2, "Both winters",
             "lower MAE on freezing rows in each winter",
             winters_text,
             m2_ok,
             winters_info),
        item(3, "Less lopsided",
             "mean signed miss nearer to 0 on rows with S <= -2.0 C (28.4 F)",
             f"{diff_cf(s_bias, signed=True)} to {diff_cf(e_bias, signed=True)} ({len(cold_fc)} rows)",
             m3_ok,
             {"rows": int(len(cold_fc)), "shipped_bias": s_bias, "eased_bias": e_bias}),
        item(4, "Truly cold nights",
             "MAE no worse on station low <= -2.0 C (28.4 F)",
             f"{diff_cf(tc_s_mae)} to {diff_cf(tc_e_mae)} ({len(truly_cold)} rows)",
             m4_ok,
             {"rows": int(len(truly_cold)), "shipped_mae": tc_s_mae, "eased_mae": tc_e_mae}),
        item(5, "Frost still called",
             "share <= 0.0 C (32.0 F) falls by at most 2 points on station low <= 0.0 C",
             frost_text,
             m5_ok,
             {"rows": int(len(frost)), "shipped_share": s_frost, "eased_share": e_frost,
              "points": frost_pts}),
        item(6, "No station hurt",
             "no station with 30+ freezing rows more than 3% worse",
             worst_text,
             m6_ok,
             {"eligible_stations": len(eligible), "worst_station": worst_station,
              "worst_change_pct": worst_change, "stations": station_changes}),
        item(7, "Root mean square",
             "RMS no worse on freezing rows",
             f"{diff_cf(s_rms)} to {diff_cf(e_rms)}",
             m7_ok,
             {"shipped_rms": s_rms, "eased_rms": e_rms}),
    ]

    if not m0_ok:
        verdict = "TOO LITTLE DATA"
    elif all(m["pass"] for m in items[1:]):
        verdict = "PASS"
    else:
        verdict = "FAIL"
    return {"verdict": verdict, "marks": items}


def _summary_row(label, g):
    chg = pct_change(g)
    chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
    return (
        f"{label} | {len(g):,} | {diff_cf(mae(g, 'shipped'))} | {diff_cf(mae(g, 'eased'))} | "
        f"{chg_s} | {diff_cf(bias(g, 'shipped'), signed=True)} | {diff_cf(bias(g, 'eased'), signed=True)}"
    )


def report(result, a, seen_df=None):
    """Build docs/research/cold_lows/results.md from marks(), fresh rows, and optional seen rows."""
    lines = [
        f"# Verdict: {result['verdict']}",
        "",
        "Mark | Needed | Got | Verdict",
        ":---|:---|:---|:---",
    ]
    for m in result["marks"]:
        lines.append(
            f"{m['number']}. {m['name']} | {m['needed']} | {m['got']} | {'PASS' if m['pass'] else 'FAIL'}"
        )

    freezing = a[a["raw"] < 0]
    acted = a[(a["raw"] < 0) & (a["raw"] > a["shipped"])]
    shift_all = a["eased"] - a["shipped"]
    shift_frz = freezing["eased"] - freezing["shipped"]
    shift_act = acted["eased"] - acted["shipped"]

    lines += [
        "",
        "## Report only: pooled all rows",
        "",
        "Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped RMS | Eased RMS | Shipped bias | Eased bias",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for label, g in [("All rows", a), ("Freezing rows (R < 0 C / 32 F)", freezing)]:
        chg = pct_change(g)
        chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
        lines.append(
            f"{label} | {len(g):,} | {diff_cf(mae(g, 'shipped'))} | {diff_cf(mae(g, 'eased'))} | {chg_s} | "
            f"{diff_cf(rms(g, 'shipped'))} | {diff_cf(rms(g, 'eased'))} | "
            f"{diff_cf(bias(g, 'shipped'), signed=True)} | {diff_cf(bias(g, 'eased'), signed=True)}"
        )

    lines += [
        "",
        "## Report only: each station",
        "",
        "Station | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | "
        "Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for name, g in a.groupby("place"):
        fg = g[g["raw"] < 0]
        chg = pct_change(fg)
        chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
        lines.append(
            f"{name} | {len(fg):,} | {diff_cf(mae(fg, 'shipped'))} | {diff_cf(mae(fg, 'eased'))} | {chg_s} | "
            f"{diff_cf(bias(fg, 'shipped'), signed=True)} | {diff_cf(bias(fg, 'eased'), signed=True)} | "
            f"{len(g):,} | {diff_cf(mae(g, 'shipped'))} | {diff_cf(mae(g, 'eased'))}"
        )

    lines += [
        "",
        "## Report only: each lead",
        "",
        "Lead | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | "
        "Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for lead, g in a.groupby("lead"):
        fg = g[g["raw"] < 0]
        chg = pct_change(fg)
        chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
        lines.append(
            f"{int(lead)} | {len(fg):,} | {diff_cf(mae(fg, 'shipped'))} | {diff_cf(mae(fg, 'eased'))} | {chg_s} | "
            f"{diff_cf(bias(fg, 'shipped'), signed=True)} | {diff_cf(bias(fg, 'eased'), signed=True)} | "
            f"{len(g):,} | {diff_cf(mae(g, 'shipped'))} | {diff_cf(mae(g, 'eased'))}"
        )

    lines += [
        "",
        f"## Report only: nights of {temp_cf(-10.0)} or lower",
        "",
        "Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped bias | Eased bias",
        ":---|---:|---:|---:|---:|---:|---:",
        _summary_row(f"Station low <= {temp_cf(-10.0)}", a[a["low"] <= -10.0]),
        _summary_row(f"Shipped low <= {temp_cf(-10.0)}", a[a["shipped"] <= -10.0]),
    ]

    share_all = (len(acted) / len(a)) if len(a) else float("nan")
    share_frz = (len(acted) / len(freezing)) if len(freezing) else float("nan")
    lines += [
        "",
        "## Report only: rule activity",
        "",
        f"- Acted rows (R < 0 C and B > 0): {len(acted):,} of {len(a):,} all rows "
        f"({100 * share_all:.2f}%)" if np.isfinite(share_all) else "- Acted rows: 0 of 0 all rows",
        f"- Share of freezing rows acted on: {len(acted):,} of {len(freezing):,} "
        f"({100 * share_frz:.2f}%)" if np.isfinite(share_frz) else "- Share of freezing rows acted on: 0 of 0",
        f"- Mean adjustment on acted rows (eased minus shipped): "
        f"{diff_cf(float(shift_act.mean()), signed=True) if len(acted) else 'n/a'}",
        f"- Median adjustment on acted rows: "
        f"{diff_cf(float(shift_act.median()), signed=True) if len(acted) else 'n/a'}",
        f"- Max adjustment on acted rows: "
        f"{diff_cf(float(shift_act.max()), signed=True) if len(acted) else 'n/a'}",
        f"- Mean adjustment across freezing rows: "
        f"{diff_cf(float(shift_frz.mean()), signed=True) if len(freezing) else 'n/a'}",
        f"- Mean adjustment across all rows: "
        f"{diff_cf(float(shift_all.mean()), signed=True) if len(a) else 'n/a'}",
    ]

    lines += ["", "## Report only: seen places (seen, not evidence)", ""]
    if seen_df is None or seen_df.empty:
        lines.append("Seen rows file (`data/cache/cold_lows/seen.csv`) not present when this report was written.")
    else:
        lines += [
            "Subset (seen) | Rows | Shipped MAE | Eased MAE | Change | Shipped bias | Eased bias",
            ":---|---:|---:|---:|---:|---:|---:",
            _summary_row("All seen rows", seen_df),
            _summary_row("Seen freezing rows (R < 0 C / 32 F)", seen_df[seen_df["raw"] < 0]),
            _summary_row(f"Seen shipped <= {temp_cf(-2.0)}", seen_df[seen_df["shipped"] <= -2.0]),
            "",
            "Place (seen) | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | "
            f"Rows S <= {temp_cf(-2.0)} | Shipped MAE (S <= -2 C) | Eased MAE (S <= -2 C)",
            ":---|---:|---:|---:|---:|---:|---:|---:",
        ]
        for place, g in seen_df.groupby("place"):
            fg = g[g["raw"] < 0]
            cg = g[g["shipped"] <= -2.0]
            chg = pct_change(fg)
            chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
            lines.append(
                f"{place} | {len(fg):,} | {diff_cf(mae(fg, 'shipped'))} | {diff_cf(mae(fg, 'eased'))} | "
                f"{chg_s} | {len(cg):,} | {diff_cf(mae(cg, 'shipped'))} | {diff_cf(mae(cg, 'eased'))}"
            )

    lines += [
        "",
        "## Limits",
        "",
        "Fresh data covers winter only (1 Nov to 31 Mar, 2024-25 and 2025-26) and BC stations only "
        "(11 stations from the snow depth set, excluding Terrace A). Each winter starts with its own "
        "warm-up from 28 Aug. Seen places were used to select this rule from 12 variants and are not "
        "independent evidence. Block bootstrap samples 7-day blocks from 1 Nov of each winter with "
        "replacement (1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw), "
        "including short final blocks. Decisions use unrounded values. Temperature differences in F are "
        "C x 1.8 with no +32 offset.",
        "",
        "Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.",
    ]
    return "\n".join(lines) + "\n"


def _clean_json(obj):
    if isinstance(obj, float):
        return None if not np.isfinite(obj) else obj
    if isinstance(obj, np.floating):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, dict):
        return {k: _clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_json(v) for v in obj]
    return obj


def fingerprints():
    return {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in [("script_sha256", SCRIPT), ("registration_sha256", REG)]
        if path.exists()
    }


def run_seen():
    CACHE.mkdir(parents=True, exist_ok=True)
    s = seen()
    s.to_csv(CACHE / "seen.csv", index=False)
    frz = s[s["raw"] < 0]
    cold = s[s["shipped"] <= -2.0]
    print(f"Seen rows: {len(s):,} (freezing: {len(frz):,}, S <= -2.0 C: {len(cold):,})")
    print(f"Freezing MAE: {diff_cf(mae(frz, 'shipped'))} -> {diff_cf(mae(frz, 'eased'))} ({pct_change(frz):+.2f}%)")
    print(f"S <= -2.0 C MAE: {diff_cf(mae(cold, 'shipped'))} -> {diff_cf(mae(cold, 'eased'))} ({pct_change(cold):+.2f}%)")
    return s


def run_fresh(again=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    marker = CACHE / "opened"
    if marker.exists() and not again:
        raise SystemExit("Fresh already opened; pass --again to rerun")
    a = fresh()
    a.to_csv(CACHE / "fresh.csv", index=False)
    result = marks(a)
    state = dict(
        **fingerprints(),
        verdict=result["verdict"],
        rows=int(len(a)),
        freezing_rows=int((a["raw"] < 0).sum()),
        marks=result["marks"],
    )
    STATE.write_text(json.dumps(_clean_json(state), indent=2, allow_nan=False) + "\n")
    seen_path = CACHE / "seen.csv"
    seen_df = pd.read_csv(seen_path, parse_dates=["date"]) if seen_path.exists() else None
    RESULT.write_text(report(result, a, seen_df))
    marker.touch()
    print(result["verdict"], f"({len(a):,} rows)")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seen", action="store_true")
    mode.add_argument("--fresh", action="store_true")
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args(argv)
    if args.seen:
        run_seen()
    else:
        run_fresh(again=args.again)


if __name__ == "__main__":
    main()
