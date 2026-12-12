"""History check of the live sky word (backend/wxc/sky_habit.py) before it ships.

Project rule: test any algorithm change on history. This runs the production
functions (sky_habit.daylit_cloud, errors, habit_fix, day_word) over the same
data backend/scripts/thin_history.py uses (the git-ignored cache only, no
network) and compares them with the post hoc "Equal weights + habit fix"
numbers in docs/research/thin_history/posthoc.md. The rows go through the same
format the nightly job stores (cloud rounded to 0.1%), so this is the rule as it
will run. The shipped word, the truth and the test days are thin_history's.

  uv run python backend/scripts/sky_habit_history.py   # writes docs/research/thin_history/live_rule_check.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import thin_history as th  # noqa: E402
from wxc import sky_habit as sh  # noqa: E402
from wxc import sky_truth as st  # noqa: E402

OUT = ROOT / "docs" / "research" / "thin_history" / "live_rule_check.md"
YEARS = (("2026", th.TEST_START, th.TEST_END), ("2025", th.INNER_START, th.FIT_END))
# posthoc.md, "B. Equal weights after the pooled habit fix against the shipped rule"
POSTHOC = {("2026", "terrace"): (59.2, 60.5), ("2026", "kitimat"): (62.5, 64.0),
           ("2026", "mk-bay-marina"): (63.9, 66.4), ("2026", "lakelse-lake"): (57.6, 59.0),
           ("2026", "pooled"): (60.8, 62.5),
           ("2025", "terrace"): (56.1, 58.5), ("2025", "kitimat"): (60.1, 61.5),
           ("2025", "mk-bay-marina"): (59.5, 61.1), ("2025", "lakelse-lake"): (56.9, 62.0),
           ("2025", "pooled"): (58.2, 60.8)}
TOL = 0.1


def _rd(x: float, digits: int | None) -> float:
    return x if digits is None else round(x, digits)


def store_rows(acm: dict, days: list, digits: int | None = 1) -> dict:
    """Per place: models.jsonl-style and truth.jsonl-style rows built with the production code
    (cloud rounded to `digits` as the nightly store keeps it; None: not rounded)."""
    import sky_backtest as sb
    import sky_experiments as se

    pool = sb.sources_cfg()["deterministic_pool"]
    cfg = {p["id"]: p for p in json.loads((ROOT / "config" / "places.json").read_text())["places"]}
    out = {}
    for pid in sh.FOUR:
        lat, lon = cfg[pid]["lat"], cfg[pid]["lon"]
        series = {mdl: se.load_series(sb.CACHE / "om" / f"{pid}__{mdl}.json", ["cloud_cover"], list(sh.LEADS))
                  for mdl in pool}
        models, truth = [], []
        for day in days:
            g = st.goes_day(acm.get(pid, {}), lat, lon, day)
            if g is not None:
                truth.append({"date": day.isoformat(), "source": "goes", "cloud": _rd(g["cloud"], digits)})
            lead = {}
            for L in sh.LEADS:
                vals = {}
                for mdl in pool:
                    c = sh.daylit_cloud(series[mdl].get(("cloud_cover", L), {}), lat, lon, day)
                    if c is not None:
                        vals[mdl] = _rd(c, digits)
                if vals:
                    lead[str(L)] = vals
            if lead:
                models.append({"date": day.isoformat(), "lead": lead})
        out[pid] = {"models": models, "truth": truth, "k": cfg[pid]["sky_breaks_k"]}
    return out


def evaluate(days: list, data: dict, rows: dict) -> list[dict]:
    """One row per (place, lead, test day): the shipped word, the new word, the truth."""
    E = {(pid, L): sh.errors(rows[pid]["models"], rows[pid]["truth"], L) for pid in sh.FOUR for L in sh.LEADS}
    C = {}
    for pid in sh.FOUR:
        for r in rows[pid]["models"]:
            for L, vals in r["lead"].items():
                C[(pid, int(L), r["date"])] = vals
    out = []
    for pid in sh.FOUR:
        v = data[pid]
        for L in sh.LEADS:
            lv = v["leads"][L]
            others = [E[(q, L)] for q in sh.FOUR if q != pid]
            for di, day in enumerate(days):
                if v["truth_word"][di] is None or lv["S_word"][di] is None:
                    continue
                fix = sh.habit_fix(E[(pid, L)], others, day - dt.timedelta(days=L))
                w = sh.day_word(C.get((pid, L, day.isoformat()), {}), {j: f["b"] for j, f in fix.items()},
                                rows[pid]["k"][str(L)])
                new = lv["S_word"][di] if w is None else sh.word4(w["class"], w["sky_breaks"])
                out.append({"place": pid, "lead": L, "date": day, "truth": v["truth_word"][di],
                            "shipped": lv["S_word"][di], "new": new, "fallback": w is None})
    return out


def summary(recs: list[dict]) -> list[dict]:
    res = []
    for year, s, e in YEARS:
        yr = [r for r in recs if s <= r["date"] <= e]
        for scope in list(sh.FOUR) + ["pooled"]:
            sel = yr if scope == "pooled" else [r for r in yr if r["place"] == scope]
            sr = np.array([r["shipped"] == r["truth"] for r in sel], float)
            nr = np.array([r["new"] == r["truth"] for r in sel], float)
            lo, hi = sh.week_bootstrap(nr - sr, [r["date"] for r in sel])
            ps, pn = POSTHOC[(year, scope)]
            res.append({"year": year, "scope": scope, "days": len(sel), "shipped": 100 * sr.mean(),
                        "new": 100 * nr.mean(), "gain": 100 * (nr - sr).mean(), "lo": 100 * lo, "hi": 100 * hi,
                        "posthoc_shipped": ps, "posthoc_new": pn,
                        "fallback": sum(r["fallback"] for r in sel)})
    return res


def check(res: list[dict]) -> list[str]:
    """Rows whose numbers differ from posthoc.md by more than 0.1 point (after rounding to 0.1)."""
    bad = []
    for r in res:
        for a, b in (("shipped", "posthoc_shipped"), ("new", "posthoc_new")):
            if abs(round(r[a], 1) - r[b]) > TOL + 1e-9:
                bad.append(f"{r['year']} {r['scope']} {a}: {r[a]:.2f} against {r[b]:.1f}")
    return bad


def render(res: list[dict], bad: list[str], exact: list[dict], bad_exact: list[str]) -> str:
    L = ["# Live sky word: history check of the production code", "",
         "Run by `backend/scripts/sky_habit_history.py`: the production functions in `backend/wxc/sky_habit.py` "
         "over the cached history `backend/scripts/thin_history.py` uses (no network), with the rows in the "
         "nightly store's format (cloud rounded to 0.1%). Same test days, truth (GOES-18 day word) and shipped "
         "word as the post hoc table in `posthoc.md`, section B; week-block bootstrap, 1,000 draws, seed 0. "
         "Post hoc numbers, not a pre-registered test: the live trial is the test (docs/ALGORITHM.md).", "",
         "| Year | Place | Test days | Shipped | Live rule | Gain (points) | 95% interval | posthoc.md shipped | "
         "posthoc.md new | Fell back to shipped |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        L.append(f"| {r['year']} | {r['scope']} | {r['days']} | {r['shipped']:.1f}% | {r['new']:.1f}% | "
                 f"{r['gain']:+.1f} | {r['lo']:+.1f} to {r['hi']:+.1f} | {r['posthoc_shipped']:.1f}% | "
                 f"{r['posthoc_new']:.1f}% | {r['fallback']} |")
    L += ["", "Match within 0.1 point: " + ("yes, every row." if not bad else "NO: " + "; ".join(bad)), "",
          "Without the rounding (the research arrays' full precision), live rule and shipped by row: "
          + ", ".join(f"{r['year']} {r['scope']} {r['new']:.1f}% / {r['shipped']:.1f}%" for r in exact)
          + ". Match within 0.1 point: " + ("yes, every row." if not bad_exact else "NO: " + "; ".join(bad_exact)),
          ""]
    return "\n".join(L)


def run(digits: int | None = 1) -> tuple[list[dict], list[str]]:
    import sky_experiments as se
    acm, _ = se.goes_samples()
    days, data = th.sky_data(acm)
    rows = store_rows(acm, days, digits)
    res = summary(evaluate(days, data, rows))
    return res, check(res)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    res, bad = run()
    exact, bad_exact = run(None)
    text = render(res, bad, exact, bad_exact)
    args.out.write_text(text)
    print(text)
    return 1 if bad or bad_exact else 0


if __name__ == "__main__":
    sys.exit(main())
