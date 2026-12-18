"""Score two single days at Kitimat: 12 Dec 2026 (light snow that turned to
rain and back) and 16 Dec 2026 (the snow day another forecaster put at 1 to
3 cm). Report only: two days prove nothing about the method.

    uv run python backend/scripts/case_dec2026.py [--ref origin/data]

Reads the forecast the app published at 2026-12-12T04:56Z (docs/research/
case_dec2026/) and the data branch. No network. Station day: 06 to 06 UTC
(ECCC climatological day). Snow on the ground rising between the first and last
reading of the day is a floor for new snow, as snow settles.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAVED = ROOT / "docs/research/case_dec2026/forecast_20261212T0456Z.json"
DAYS = {"2026-12-12": "2026-12-13", "2026-12-16": "2026-12-17"}


def lines(ref: str, path: str) -> list[str]:
    return subprocess.check_output(["git", "show", f"{ref}:kitimat/{path}"], cwd=ROOT, text=True).splitlines()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="origin/data")
    ref = ap.parse_args().ref
    saved = json.loads(SAVED.read_text())
    live = list(csv.DictReader(lines(ref, "live_consensus.csv")))
    swob = {r["t"]: r["v"] for r in map(json.loads, lines(ref, "swob/hourly-2026-12.jsonl"))}
    now = [json.loads(x) for x in lines(ref, "now_log.jsonl")]
    for day, nxt in DAYS.items():
        a, b = f"{day}T06:00:00Z", f"{nxt}T06:00:00Z"
        hours = {t: v for t, v in sorted(swob.items()) if a < t <= b}
        depth = [swob[t]["avg_snw_dpth_pst5mts"] for t in (a, b)]
        print(f"\n## {day}, Kitimat Forest Ave ({len(hours)} of 24 hourly records)")
        print(f"snow on the ground {depth[0]} -> {depth[1]} cm ({depth[1] - depth[0]:+d})")
        f = next(d for d in saved["days"] if d["date"] == day)
        print(f"forecast published {saved['issued_at']}: high {f['high']}, low {f['low']}, {f['precip_mm']} mm, "
              f"{f['condition']}, Certainty {f['certainty']}, snow share {f.get('snow_share')}, "
              f"snow at 10 to 1 {f['precip_mm'] * (f.get('snow_share') or 0):.1f} cm")
        print("lead | high (seen) | low (seen) | mm (seen) | Certainty")
        rows = [r for r in live if r["target_date"] == day and int(r["lead"]) <= 7]
        for r in rows:
            print(f"{r['lead']} | {r['high']} ({r['obs_high']}) | {r['low']} ({r['obs_low']}) | "
                  f"{r['precip_mm']} ({r['obs_precip']}) | {r['certainty']}")
        miss = [float(r["high"]) - float(r["obs_high"]) for r in rows]
        print(f"high within 2 C: {sum(abs(m) <= 2 for m in miss)} of {len(miss)} leads; "
              f"mean error {sum(miss) / len(miss):+.1f} C")
        said: dict[str, list[str]] = {}
        for x in now:
            if a < x["issued_at"] <= b:
                h = x["issued_at"][:13]
                said.setdefault(h, []).append((x["now"].get("condition") or {}).get("class"))
        hr = saved["hourly"]
        fc = dict(zip([t[:13] for t in hr["time"]], hr["condition"]))
        print("hour start UTC | air C | gauge mm | bucket mm | snow cm | 'now' said | forecast hour")
        for t, v in hours.items():
            # Records are stamped at the end of their hour; the app's words are by hour start.
            start = f"{t[:11]}{int(t[11:13]) - 1:02d}" if t[11:13] != "00" else f"{day}T23"
            print(f"{start[5:]} | {v.get('air_temp')} | {v.get('pcpn_amt_pst1hr')} | {v.get('rnfl_amt_pst1hr')} | "
                  f"{v.get('avg_snw_dpth_pst5mts')} | {', '.join(map(str, said.get(start, ['-'])))} | {fc.get(start, '-')}")


if __name__ == "__main__":
    main()
