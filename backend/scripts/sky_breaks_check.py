"""Compare the experiment's sky-breaks rule against the shipped 24-hour rule on 2026 history.

Run from the repo root (requires data/cache/sky/):
  uv run python backend/scripts/sky_breaks_check.py
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import sky_backtest as sb  # noqa: E402
import sky_experiments as se  # noqa: E402
import sky_models as sm  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import sky  # noqa: E402
from wxc.nowcast import sky_class  # noqa: E402


# sky_backtest.places() keeps only the location keys, so read k from the config here.
K_BY_PLACE = {p["id"]: p.get("sky_breaks_k") or {}
              for p in __import__("json").loads((ROOT / "config" / "places.json").read_text())["places"]}


def word_of(cls: str, breaks: bool) -> str:
    if cls == "clear":
        return "sunny"
    if cls == "partly":
        return "partly"
    return "breaks" if breaks else "cloudy"


def _summarize(rows: list[tuple[str, str, bool]]) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0, "acc": None, "said": 0, "sun_seen": 0, "sun_pct": None}
    acc = sum(1 for pred, truth_w, _ in rows if pred == truth_w) / n
    said_rows = [(pred, sun) for pred, _, sun in rows if pred == "breaks"]
    said = len(said_rows)
    sun_seen = sum(1 for _, sun in said_rows if sun)
    return {
        "n": n,
        "acc": acc,
        "said": said,
        "sun_seen": sun_seen,
        "sun_pct": (sun_seen / said) if said else None,
    }


def eval_place_lead(place_id: str, kind: str, point: str, cpoint: str, lead: int,
                    models: list[str], terms: dict, acm: dict, dsr: dict, pts: dict) -> dict:
    """Evaluate (a) daylit median + count vs (b) 24-hour climate-day median + sunny_breaks."""
    lat, lon = pts[place_id]["lat"], pts[place_id]["lon"]
    k = K_BY_PLACE[place_id][str(lead)]
    truth = se.truth_days(kind, point, terms, acm, dsr, lat, lon)
    cloud = {m: se.load_series(sb.CACHE / "om" / f"{cpoint}__{m}.json", ["cloud_cover"], [lead]) for m in models}

    exp_rows, ship_rows, before_rows = [], [], []
    for day in se.days_range():
        if day < se.TEST_START or day not in truth:
            continue
        times = sky.local_day_times(lat, lon, day, sm.MIN_ELEV)
        if not times:
            continue
        ks = [se.key(t) for t in times]
        sources = {
            m: {
                "cloud": {kh: v for kh, v in cloud[m].get(("cloud_cover", lead), {}).items() if v is not None},
                "precip": {},
                "snowfall": {},
            }
            for m in models
        }
        means = []
        for m in models:
            cs_ = [sources[m]["cloud"].get(kh) for kh in ks]
            cs_ = [c for c in cs_ if c is not None]
            if len(cs_) * 2 >= len(ks):
                means.append(sum(cs_) / len(cs_))
        if len(means) < sky.BREAKS_MIN_MODELS:
            continue

        cls_a = sky_class(statistics.median(means))
        brk_a = sum(1 for v in means if v <= sky.BREAKS_MAX_CLOUD) >= k
        word_a = word_of(cls_a, brk_a)

        cls_b = hr.day_condition(sources, day, 0, None, None)["class"]
        if cls_b is None:
            continue
        n_b, used_b = sky.breaks_count(sources, day, lat, lon, models)
        brk_b = sky.sunny_breaks(cls_b, n_b, used_b, k)
        word_b = word_of(cls_b, brk_b)

        tw, tsun = truth[day]["word"], bool(truth[day]["sun"])
        exp_rows.append((word_a, tw, tsun))
        ship_rows.append((word_b, tw, tsun))
        before_rows.append((word_of(cls_b, False), tw, tsun))

    return {"experiment": _summarize(exp_rows), "shipped": _summarize(ship_rows),
            "before": _summarize(before_rows)}


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def main() -> None:
    cfg = sb.sources_cfg()
    models = cfg["deterministic_pool"]
    pts = {p["id"]: p for p in sb.places()}
    terms = sb.eccc_terms()
    acm, dsr = se.goes_samples()

    print("| Place | Lead | Rule | Days | Four words right | \"Sunny breaks\" said | Sun seen on those days |")
    print("|---|---:|---|---:|---:|---:|---|")
    for place_id, kind, point, _, cpoint in se.PLACES:
        for lead in (1, 2, 3):
            res = eval_place_lead(place_id, kind, point, cpoint, lead, models, terms, acm, dsr, pts)
            for label, key in (("App before (24h, no breaks)", "before"), ("Experiment (daylit)", "experiment"),
                               ("Shipped (24h dry)", "shipped")):
                s = res[key]
                seen = f"{s['sun_seen']} ({_pct(s['sun_pct'])})"
                print(f"| {place_id} | {lead} | {label} | {s['n']} | {_pct(s['acc'])} | {s['said']} | {seen} |")


if __name__ == "__main__":
    main()
