"""Rule W1, "Risk of thunderstorms" from NOAA's NBM, against the hourly weather at BC airports, as written in docs/ALGORITHM.md
("More weather words"). Research only.

  WXC_HISTORY=<history folder> uv run python backend/scripts/storm_word.py <NBM 12 UTC folder> [first last]
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

import day_certainty as dc

SAY = 20
WINDOWS = {"tomorrow (12 to 36 h)": (12, 36), "day after (36 to 60 h)": (36, 60)}
MARKS = {"caught": 70, "right": 14, "said": 9}
SKIP = "1064324"  # Kitimat's station does not report weather
OUT = dc.ROOT / "docs" / "research" / "weather_words"
NAMES = {r["nbm_station"]: r["eccc_id"] for r in csv.DictReader((dc.ROOT / "config" / "nbm_stations.csv").open()) if r["eccc_id"] != SKIP}


def chances(path: Path) -> list[tuple]:
    data, out = gzip.decompress(path.read_bytes()), []
    issued = dt.datetime.strptime(path.name[:8], "%Y%m%d") + dt.timedelta(hours=12)
    for m in re.finditer(rb"(?m)^ (CY\w\w) .*GUIDANCE", data):
        if (name := m[1].decode()) not in NAMES:
            continue
        rows = {}
        for line in data[m.start():m.start() + 6000].decode("ascii", "replace").splitlines()[1:]:
            if re.match(r" [A-Z]{4} ", line) and "GUIDANCE" in line:
                break
            rows.setdefault(line[1:4], line)
        for x in re.finditer(r"\d+", rows["FHR"][4:]):
            text = rows.get("T12", "")[4:][max(0, x.end() - 3):x.end()].strip(" |")
            if text.isdigit():
                out.append((NAMES[name], issued, issued + dt.timedelta(hours=int(x[0])), int(text)))
    return out


def thunder(cid: str) -> pd.DataFrame:
    out = {}
    for f in (dc.HISTORY / "eccc").glob(f"hourly_{cid}_*.json.gz"):
        for x in json.loads(gzip.decompress(f.read_bytes()))["features"]:
            p = x["properties"]
            out[p["UTC_DATE"]] = "Thunder" in (p.get("WEATHER_ENG_DESC") or "")
    s = pd.Series(out)
    end = pd.to_datetime(s.index).tz_localize(None).ceil("12h")
    return s.groupby(end).max().rename("storm").rename_axis("end").reset_index().assign(station=cid)


def main() -> None:
    first, last = sys.argv[2:4] if len(sys.argv) > 3 else ("2026-04-01", "2026-10-31")
    files = [f for f in sorted(Path(sys.argv[1]).glob("*.txt.gz")) if first.replace("-", "") <= f.name[:8] <= last.replace("-", "")]
    with ProcessPoolExecutor(5) as ex:
        d = pd.DataFrame([r for x in ex.map(chances, files, chunksize=8) for r in x], columns=["station", "issued", "end", "chance"])
    d = d.merge(pd.concat([thunder(c) for c in NAMES.values()]), on=["station", "end"])
    d["ahead"] = (d.end - d.issued).dt.total_seconds() / 3600
    md = ["# Risk of thunderstorms, rule W1 (run by `backend/scripts/storm_word.py`)", "",
          f"{first} to {last}, {d.station.nunique()} BC airports, said at {SAY}% or more.", "",
          "| Window | Windows | Stormy | Said | Said, share | Right when said | Caught | Verdict |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    for name, (a, b) in WINDOWS.items():
        x = d[(d.ahead > a) & (d.ahead <= b)]
        say = x.chance >= SAY
        r = {"caught": 100 * (say & x.storm).sum() / x.storm.sum(), "right": 100 * x.storm[say].mean(), "said": 100 * say.mean()}
        ok = r["caught"] >= MARKS["caught"] and r["right"] >= MARKS["right"] and r["said"] <= MARKS["said"]
        md.append(f"| {name} | {len(x):,} | {x.storm.sum()} | {say.sum()} | {r['said']:.1f}% | {r['right']:.0f}% | {r['caught']:.0f}% | **{'PASS' if ok else 'FAIL'}** |")
    md += ["", "Airports report on the hour: storms between reports count as no storm. NBM: NOAA, public domain. Weather reports: "
           "Environment and Climate Change Canada.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"storms_{first[:4]}.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
