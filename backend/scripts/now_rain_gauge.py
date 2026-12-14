"""Shadow scoring only. Rule G registered 14 Dec 2026 in docs/ALGORITHM.md."""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import now_snow as ns  # noqa: E402
import snow_depth as sd  # noqa: E402
from now_rain_switch import amount, mark, table  # noqa: E402
from wxc import eccc, nowcast, obs, phase, swob_archive  # noqa: E402

CACHE = ROOT / "data/cache/now_rain_gauge"
OUT = ROOT / "docs/research/now_rain_gauge"
START = datetime(2026, 12, 15, tzinfo=UTC)
LOOKS = (date(2027, 2, 15), date(2027, 4, 1))
HOUR = timedelta(hours=1)
PAIRS = {"ottawa": "6106001", "victoria": "1018621", "vancouver": "1108395",
         "powell-river": "1046395"}
CONTEXT = {"kitimat": sd.TERRACE_A, "squamish": None}
DEPTH = "avg_snw_dpth_pst5mts"
SPECIAL = ("freezing rain", "freezing drizzle", "ice pellets")
EXPECTED = dict.fromkeys("12T23 13T00 13T01 14T05 14T06 14T07 14T08".split(), "Snow")
EXPECTED.update(dict.fromkeys("14T13 14T14 14T15".split(), "Rain"))


@dataclass(frozen=True)
class Decision:
    baseline: bool  # Wet and P1 Snow, before the switch
    switch: bool
    missing: bool
    gauges: tuple
    depths: tuple


def gauge_rain(current, previous, start, has_depth):
    """Expanded SWOB rows at t, t minus one hour and t minus two hours."""
    air = obs._num_flagged(current, "air_temp")
    rh = obs._num_flagged(current, "rel_hum")
    gauges = tuple((obs._num_flagged(p, "pcpn_amt_pst1hr"),
                    obs._num_flagged(p, "rnfl_amt_pst1hr")) for p in (previous, current))
    depths = tuple(obs._num_flagged(p, DEPTH) for p in (start, current)) if has_depth else ()
    mm = gauges[1][0]
    baseline = (mm is not None and mm >= nowcast.WET_MM and air is not None and rh is not None
                and phase.hour_share(phase.wet_bulb(air, rh)) == 1)
    missing = (None in (air, rh, *depths) or any(None in pair for pair in gauges))
    switch = (not missing and baseline and air >= 0
              and all(weight >= .5 and bucket >= weight / 2 for weight, bucket in gauges)
              and (not has_depth or depths[1] - depths[0] < 1))
    return Decision(baseline, switch, missing, gauges, depths)


def archive(source, place, first, stop):
    def read(name):
        path = f"{place}/swob/{name}"
        if isinstance(source, Path):
            return (source / path).read_text()
        return subprocess.check_output(["git", "show", f"{source}:{path}"], cwd=ROOT, text=True)

    fields = json.loads(read("fields.json"))
    has_depth = any(DEPTH + suffix in fields["const"] for suffix in ("-qa", "-uom"))
    rows = {}
    month = first.replace(day=1, hour=0)
    while month < stop:
        for line in read(f"hourly-{month:%Y-%m}.jsonl").splitlines():
            rec = json.loads(line)
            t = datetime.fromisoformat(rec["t"])
            if first <= t < stop:
                rows[t], _ = swob_archive.expand(rec, fields)
        month = (month + timedelta(days=32)).replace(day=1)

    def decide(t):
        return gauge_rain(rows.get(t, {}), rows.get(t - HOUR, {}),
                          rows.get(t - 2 * HOUR, {}), has_depth)
    return decide


def depth_text(result):
    return " to ".join(amount(d, 2.54) for d in result.depths) or "No sensor"


def regression(source):
    targets = {datetime.fromisoformat(f"2026-12-{key}:00Z"): word
               for key, word in EXPECTED.items()}
    decide = archive(source, "kitimat", min(targets) - 2 * HOUR, max(targets) + HOUR)
    rows = []
    hits = 0
    for t, expected in targets.items():
        result = decide(t)
        actual = "Rain" if result.switch else "Snow" if result.baseline else "No baseline Snow"
        hits += actual == expected
        gauges = [" / ".join(map(amount, pair)) for pair in result.gauges]
        rows.append([f"{t:%Y-%m-%d %H}", expected, actual, *gauges, depth_text(result)])
    passed = hits == len(rows)
    report = [f"# {mark(passed)} Gd, Forest Ave, {hits} of {len(rows)}",
              "Regression only. Each gauge column shows weighing / bucket in mm [in]. "
              "Depth spans both completed hours in cm [in]. A question mark means missing or untrusted.",
              table(["UTC", "Expected", "Rule G", "Previous hour", "Current hour", "Depth"], rows)]
    return passed, report


def weather(cid, look):
    path = CACHE / f"{cid}_{look}.json"

    def fetch():
        records = ns.climate(cid, START.date(), look - timedelta(days=1))
        if not records:
            raise ValueError(f"No climate hours for {cid}")
        return records

    return {datetime.fromisoformat(p["UTC_DATE"]).replace(tzinfo=UTC): p.get("WEATHER_ENG_DESC")
            for p in sd.cached(path, fetch)}


def score(decide, truth, stop, place):
    counts = Counter()
    details = []
    t = START
    while t < stop:
        result = decide(t)
        counts["missing"] += result.missing
        term = truth.get(t) or ""
        kind = ns.description(term)
        counts["base"] += result.baseline and kind == "snow"
        if result.switch:
            counts["switch"] += 1
            if place in PAIRS:
                counts["unknown"] += kind is None
                counts["snow"] += kind == "snow"
                counts["rain"] += bool(re.search(r"\b(rain|drizzle)\b", term, re.I))
                for label in SPECIAL:
                    counts[label] += label in term.lower()
            else:
                details.append([place, f"{t:%Y-%m-%d %H}", depth_text(result),
                                (term or "Unknown") if place == "kitimat" else "n/a"])
        t += HOUR
    return counts, details


def marks(c):
    return (c["rain"] >= 2 * c["snow"], c["base"] > 0 and 100 * c["snow"] <= 3 * c["base"],
            c["rain"] >= 15)


def look_report(source, look, gd):
    stop = datetime.combine(look, datetime.min.time(), UTC)
    pooled = Counter()
    rows, details = [], []
    for place, cid in (PAIRS | CONTEXT).items():
        decide = archive(source, place, START - 2 * HOUR, stop)
        truth = weather(cid, look) if cid else {}
        c, switches = score(decide, truth, stop, place)
        details.extend(switches)
        if place in PAIRS:
            pooled.update(c)
        stats = [c[k] for k in ("rain", "snow", "base", "unknown", *SPECIAL)]
        rows.append([place, cid or "n/a", c["switch"], c["missing"],
                     *(stats if place in PAIRS else ["n/a"] * len(stats))])

    ga, gb, gc = marks(pooled)
    verdict = "PASS" if ga and gb and gc and gd else "not yet" if look == LOOKS[0] else "FAIL"
    rain, snow, base = (pooled[k] for k in ("rain", "snow", "base"))
    rate = f"{snow / base:.2%}" if base else "undefined"
    return [
        f"# {verdict} | Rule G, {look}",
        f"Pooled across the four airport pairs from {START:%Y-%m-%d %H} through "
        f"{stop - HOUR:%Y-%m-%d %H} UTC.",
        f"* Ga {mark(ga)}. {rain} rain or drizzle switches vs {snow} snow only. Need at least twice as many.\n"
        f"* Gb {mark(gb)}. {snow} of {base} baseline Snow hours with snow only ({rate}). Limit 3%.\n"
        f"* Gc {mark(gc)}. {rain} rain or drizzle switches. Need at least 15.\n"
        f"* Gd {mark(gd)}. [Forest Ave regression](regression.md).",
        "## Report only",
        table(["Station", "Airport ID", "Switches", "Missing", "Rain", "Snow only", "Base",
               "Unknown", *SPECIAL], rows),
        "Missing counts hours lost to missing gauge data, including gaps and any required input "
        "without passing QA. Base counts wet P1 Snow hours with snow-only truth, even if a switch "
        "input is missing. Other weather counts cover switches only. Rain includes drizzle and "
        "mixed descriptions naming rain or drizzle. Snow only includes flurries and ice pellets "
        "without rain or drizzle. Unknown means no usable description.",
        "## Kitimat and Squamish switches",
        "Depth covers both hours. Terrace A is context for Kitimat only.",
        table(["Station", "UTC", "Depth cm [in]", "Terrace A"], details) if details else "None.",
    ]


def main(argv=None, today=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--test", choices=["regression"])
    mode.add_argument("--look", type=date.fromisoformat, choices=LOOKS)
    parser.add_argument("--data-dir", type=Path)
    args = parser.parse_args(argv)
    if args.look and (today or datetime.now(UTC).date()) < args.look:
        parser.error(f"too early for the {args.look} UTC look")

    source = args.data_dir or subprocess.check_output(
        ["git", "rev-parse", "origin/data"], cwd=ROOT, text=True).strip()
    gd, report = regression(source)
    filename = "regression.md"
    if args.look:
        report = look_report(source, args.look, gd)
        filename = f"look-{args.look}.md"
    provenance = "local data worktree" if args.data_dir else f"origin/data at `{source}`"
    report.extend([f"SWOB archive from {provenance}.", eccc.CREDIT])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / filename).write_text("\n\n".join(report) + "\n")
    print(report[0])


if __name__ == "__main__":
    main()
