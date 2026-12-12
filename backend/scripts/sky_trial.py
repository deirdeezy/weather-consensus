"""Nightly score of the live sky word's trial, and the switch-back rule.

Pre-registered in docs/ALGORITHM.md, "Sky word: equal weights after the pooled
habit fix (live trial, pre-registered 12 Dec 2026, before it was built)". Run
by backend/ci/nightly.sh after sky_nightly.py; reads only data/store.

- Words: data/store/<place>/sky/issued.jsonl at Kitimat, Terrace, Lakelse Lake
  and MK Bay Marina, leads 1 to 3, issued under the live rule (sky_method
  equal-habit-v1) on dry days, from the first live day (the first issue date on
  which the live rule made a word). Each row holds the published word and the
  shipped word of the same publish.
- Truth: the GOES-18 day word in data/store/<place>/sky/truth.jsonl (sunny,
  partly cloudy, cloudy with sunny breaks, cloudy). A day without it is left
  out, never filled.
- A scored day is a target date with at least one scored word; the trial ends
  at 60 scored days (only the first 60 count).
- Measure: share of words right, pooled over places and leads, published minus
  shipped; 95% week-block bootstrap interval (1,000 draws, seed 0) once 30
  scored days exist.
- State: "running"; "switched_back" if the interval over the first 30 scored
  days is wholly below 0 (one look, at 30 days), or if the difference over the
  first 60 is below 0; "kept" at 60 days with a difference of 0 or more. A
  verdict is final. publish.py reads the state (backend/wxc/sky_store.py).

Writes data/store/sky/trial.json and prints one line (the job summary).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import sky_habit as sh  # noqa: E402
from wxc import sky_store  # noqa: E402
from wxc.refresh import _write_json, iso  # noqa: E402

EARLY_DAYS = 30
FINAL_DAYS = 60
FINAL = ("switched_back", "kept")


def scored_words(store: Path) -> tuple[list[dict], str | None]:
    """Every scored word pair (place, lead, issue date, date, published, shipped, truth)
    from the first live day, and that day."""
    rows = {pid: sky_store.read_jsonl(sky_store.sky_dir(store, pid) / "issued.jsonl") for pid in sh.FOUR}
    live = [r["issue_date"] for rs in rows.values() for r in rs
            if r.get("sky_method") == sh.METHOD and r.get("habit_word")]
    first = min(live) if live else None
    if first is None:
        return [], None
    out = []
    for pid in sh.FOUR:
        truth = {r["date"]: r.get("word") for r in sky_store.read_jsonl(sky_store.sky_dir(store, pid) / "truth.jsonl")
                 if r.get("source") == "goes"}
        for r in rows[pid]:
            if (r.get("sky_method") != sh.METHOD or not r.get("dry") or r.get("lead") not in sh.LEADS
                    or r["issue_date"] < first or "shipped_condition" not in r):
                continue
            t = truth.get(r["date"])
            pub = sh.word4(r.get("condition"), bool(r.get("sky_breaks")))
            shp = sh.word4(r.get("shipped_condition"), bool(r.get("shipped_sky_breaks")))
            if t is None or pub is None or shp is None:
                continue
            out.append({"place": pid, "lead": r["lead"], "issue_date": r["issue_date"], "date": r["date"],
                        "published": pub, "shipped": shp, "truth": t})
    out.sort(key=lambda x: (x["date"], x["place"], x["lead"]))
    return out, first


def first_days(words: list[dict], n: int) -> list[dict]:
    keep = sorted({w["date"] for w in words})[:n]
    return [w for w in words if w["date"] in set(keep)]


def measure(words: list[dict], interval: bool) -> dict:
    pub = [float(w["published"] == w["truth"]) for w in words]
    shp = [float(w["shipped"] == w["truth"]) for w in words]
    n = len(words)
    out = {"days": len({w["date"] for w in words}), "words": n,
           "published": sum(pub) / n if n else None, "shipped": sum(shp) / n if n else None}
    out["difference"] = None if not n else out["published"] - out["shipped"]
    out["interval95"] = None
    if interval and n:
        lo, hi = sh.week_bootstrap([a - b for a, b in zip(pub, shp)],
                                   [dt.date.fromisoformat(w["date"]) for w in words])
        out["interval95"] = [lo, hi]
    return out


def evaluate(words: list[dict], prior: dict) -> dict:
    """The trial's numbers and state; a verdict already reached stays."""
    if prior.get("state") in FINAL:
        return prior
    used = first_days(words, FINAL_DAYS)
    m = measure(used, interval=len({w["date"] for w in used}) >= EARLY_DAYS)
    state, early, verdict = "running", prior.get("early_check"), None
    if m["days"] >= EARLY_DAYS and early is None:
        e = measure(first_days(used, EARLY_DAYS), interval=True)
        early = {"days": e["days"], "words": e["words"], "difference": e["difference"],
                 "interval95": e["interval95"], "switched_back": e["interval95"][1] < 0}
    if early and early["switched_back"]:
        state, verdict = "switched_back", "the whole 95% interval at 30 scored days was below 0"
    elif m["days"] >= FINAL_DAYS:
        if m["difference"] < 0:
            state, verdict = "switched_back", "the difference at 60 scored days was below 0"
        else:
            state, verdict = "kept", "the difference at 60 scored days was 0 or more"
    return {**m, "early_check": early, "state": state, "verdict": verdict}


def _p(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def summary_line(t: dict) -> str:
    iv = t.get("interval95")
    diff = t.get("difference")
    return (f"Sky trial ({sh.METHOD}): {t.get('days', 0)} of {FINAL_DAYS} days scored ({t.get('words', 0)} words), "
            f"live {_p(t.get('published'))} vs shipped {_p(t.get('shipped'))}"
            + ("" if diff is None else f" ({100 * diff:+.1f} points)")
            + (f", 95% interval {100 * iv[0]:+.1f} to {100 * iv[1]:+.1f}" if iv else "")
            + f", state {t['state']}" + (f" ({t['verdict']})" if t.get("verdict") else ""))


def run(store: Path, now: int | None = None, echo=print) -> dict:
    now = int(time.time() if now is None else now)
    prior = sky_store.trial(store)
    words, first = scored_words(store)
    res = evaluate(words, prior)
    if res is not prior:
        res = {"method": sh.METHOD, "first_live_day": first, **res, "updated_at": iso(now),
               "bootstrap": {"draws": sh.BOOT_N, "seed": sh.SEED, "block": "ISO week", "from_days": EARLY_DAYS},
               "rule": ("Switch back to the shipped rule if the whole 95% interval is below 0 at 30 scored days, "
                        "or the difference is below 0 at 60; keep it at 60 with a difference of 0 or more "
                        "(docs/ALGORITHM.md).")}
        if res["state"] in FINAL:
            res["verdict_at"] = iso(now)
        _write_json(store / sky_store.TRIAL, res)
    echo(summary_line(res))
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", type=Path, default=ROOT / "data" / "store")
    args = ap.parse_args()
    run(args.store)
    return 0


if __name__ == "__main__":
    sys.exit(main())
