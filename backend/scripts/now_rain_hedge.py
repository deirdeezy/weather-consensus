"""Registered rule H. Run offline without arguments to write the complete report."""
import argparse
import json
import math
import subprocess

import pandas as pd

import now_rain_switch as r
import now_rain_warm as w
from now_rain_switch import POOL, WINTERS, mark, table
from wxc import nowcast, obs

CACHE = r.ROOT / "data/cache/now_rain_hedge"
OUT = r.ROOT / "docs/research/now_rain_hedge/results.md"
STATIONS = w.STATIONS + r.UNSEEN_STATIONS
DEC12 = ("12T22:55", "12T23:16", "12T23:22", "12T23:55")
DEC14 = ("14T15:09", "14T15:58")
OVERNIGHT = tuple(t for t in r.SNOW.split() if t.startswith("14T"))
HEDGE = "Rain or snow"


def votes(models):
    """Count only pairs of valid amounts. Any wet freezing code is a separate live veto."""
    usable = wet = no_snow = 0
    freezing = False
    for mm, snow, code in models:
        if mm is None or not math.isfinite(mm) or mm < 0:
            continue
        if mm >= nowcast.WET_MM and code in (56, 57, 66, 67):
            freezing = True
        if snow is None or not math.isfinite(snow) or snow < 0:
            continue
        usable += 1
        if mm >= nowcast.WET_MM:
            wet += 1
            if snow == 0:
                no_snow += 1
    return usable, wet, no_snow, freezing


def rain_or_snow(*, falling, baseline, air, models, issued=None, observed=None,
                 depth_delta=None, airport=False):
    """H. Live air is QA-passed minute air, times UTC seconds, depth change in cm."""
    if not falling or baseline != "snow" or air is None or not math.isfinite(air) or air < 0:
        return False
    usable, wet, no_snow, freezing = votes(models)
    if not airport:
        if issued is None or observed is None or not 0 <= issued - observed <= obs.MINUTE_FRESH_MIN * 60:
            return False
        if freezing or (depth_delta is not None and depth_delta >= 1):
            return False
    return usable >= 5 and 2 * wet > usable and 2 * no_snow > wet


def winter_gates(rain, shown, lost, baseline):
    return shown > 0 and 2 * rain >= shown, baseline > 0 and 10 * lost <= baseline, rain >= 20


def airport_winter(cid, winter):
    cache = r.UNSEEN_CACHE if cid in dict(r.UNSEEN_STATIONS) else CACHE

    def path(station, season, model):
        return cache / "om" / station / f"{season}_{model}.json"

    meta = json.loads((cache / "stations.json").read_text())[cid]
    if meta["CLIMATE_IDENTIFIER"] != cid:
        raise ValueError(f"Station mismatch for {cid}")
    rows, mm, snow = r.airport_inputs(cid, winter, path, require_full_grid=True)
    if rows.truth.isna().all():
        raise ValueError(f"No usable weather descriptions for {cid} {winter}")
    # Unlike R, mixed descriptions containing rain or drizzle count for Ha and Hc.
    rows["rain"] = rows.WEATHER_ENG_DESC.str.contains(r"\b(?:rain|drizzle)\b", case=False, na=False)
    rows["hedge"] = [
        rain_or_snow(falling=falling, baseline="snow" if baseline else None, air=air,
                     models=zip(p, s, [None] * len(POOL)), airport=True)
        for falling, baseline, air, p, s in zip(rows.falling, rows.baseline, rows.TEMP,
                                               mm.to_numpy(), snow.to_numpy(), strict=True)]
    rows["usable"] = (mm.ge(0) & snow.ge(0) & mm.lt(math.inf) & snow.lt(math.inf)).sum(axis=1)
    gaps = [[winter, cid, r.LABELS[m], mm[m].isna().sum(), snow[m].isna().sum(),
             (mm[m].ge(nowcast.WET_MM) & snow[m].isna()).sum()]
            for m in POOL if mm[m].isna().any() or snow[m].isna().any()]
    return rows, gaps


def score(rows):
    return (int((rows.hedge & rows.rain).sum()), int(rows.hedge.sum()),
            int((rows.hedge & rows.snow).sum()), int((rows.baseline & rows.snow).sum()))


def kitimat():
    checks = r.kitimat()["checks"]
    results = []
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=r.ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        for stamp in DEC12 + DEC14 + OVERNIGHT:
            row = checks[stamp]
            issued = r.seconds(row["issue"])
            delta = w.latest_hour_obs(git, row["rev"], issued)[3]
            if row["models"].keys() != set(POOL):
                raise ValueError(f"Unexpected model pool at {stamp}: {set(POOL) ^ row['models'].keys()}")
            models = row["models"].values()
            change = rain_or_snow(falling=True, baseline=row["baseline"], air=row["air"],
                                  models=models, issued=issued, observed=r.seconds(row["observed"]),
                                  depth_delta=delta)
            result = HEDGE if change else row["baseline"].title()
            usable, wet, no_snow, freezing = votes(models)
            air = row["air"]
            results.append([stamp, row["issue"][11:19], row["forecast"][11:16],
                            f"{air:.1f} [{32 + air * 1.8:.1f}]", r.amount(delta, 2.54),
                            usable, wet, no_snow, "Yes" if freezing else "No", result])
        git.stdin.close()
    return results


def fraction(n, d):
    return f"{n}/{d} ({n / d:.2%})" if d else "0/0 (n/a)"


def unseen_report():
    gates, scores, stations, counts, exclusions, hazards, gaps = [], [], [], [], [], [], []
    events = []
    for winter in WINTERS:
        frames = {}
        for cid, name in STATIONS:
            rows, missing = airport_winter(cid, winter)
            frames[name] = rows
            gaps.extend(missing)
            rain, shown, lost, baseline = score(rows)
            stations.append([winter, cid, name, fraction(rain, shown), fraction(lost, baseline), rain])

        pooled = pd.concat(frames)
        rain, shown, lost, baseline = score(pooled)
        a, b, c = winter_gates(rain, shown, lost, baseline)
        gates.extend([a, b, c])
        scores.extend([
            ["Ha", winter, "Rain or drizzle in at least 50% of hedges", fraction(rain, shown), mark(a)],
            ["Hb", winter, "At most 10% of true Snow calls hedged", fraction(lost, baseline), mark(b)],
            ["Hc", winter, "At least 20 hedges with rain or drizzle", rain, mark(c)],
        ])
        for name, rows in [("Pooled", pooled), *frames.items()]:
            counts.append([winter, name, len(rows), rows.absent.sum(),
                           (rows.truth.isna() & ~rows.absent).sum(), rows.truth.eq("dry").sum(),
                           rows.falling.sum(), rows.snow.sum(), (rows.snow & rows.baseline).sum()])
            snow = rows.falling & rows.baseline
            candidate = snow & rows.TEMP.ge(0)
            enough = candidate & rows.usable.ge(5)
            exclusions.append([winter, name, (rows.falling & rows.tw.isna()).sum(), snow.sum(),
                               (snow & ~candidate).sum(), (candidate & ~enough).sum(),
                               (enough & ~rows.hedge).sum(), rows.hedge.sum()])
        for term in ("Freezing Rain", "Freezing Drizzle", "Ice Pellets"):
            mask = pooled.WEATHER_ENG_DESC.str.contains(term, case=False, na=False)
            hazards.append([winter, term, mask.sum(), (mask & pooled.baseline).sum(),
                            (mask & pooled.hedge).sum()])
            for (name, t), desc in pooled.loc[mask & pooled.hedge, "WEATHER_ENG_DESC"].items():
                events.append([name, t.strftime("%Y-%m-%d %H:%M"), desc])

    parts = [
        "## Airport counts and exclusions",
        "The gates pool seven stations in each winter, 1 November through 31 March UTC. "
        "Absent records, missing descriptions and dry hours do not enter the phase test. "
        "The light-snow classes count snow, flurries or ice pellets without rain or drizzle as snow. "
        "Rain and drizzle count for Ha and Hc even with snow or a freezing qualifier.",
        table(["Winter", "Station", "Hours", "Absent", "Unknown", "Dry", "Precipitation",
               "True snow", "True snow called Snow"], counts),
        "Baseline Snow requires precipitation and an hourly wet-bulb at or below 0.5 °C [32.9 °F] "
        "from station air and relative humidity. The next three exclusions apply in order "
        "to baseline Snow. Air at 0 °C [32 °F] qualifies. A usable model has both amounts. "
        "A strict majority must be wet at 0.2 mm [0.008 in] or more, and a strict majority "
        "of wet models must have zero snowfall.",
        table(["Winter", "Station", "Precipitation without wet-bulb", "Baseline Snow", "Air below freezing",
               "Under 5 usable", "Failed majority", "Hedged"], exclusions),
        "## Individual stations and freezing precipitation (report only)",
        table(["Winter", "Climate ID", "Station", "Ha", "Hb", "Hc"], stations),
        "Descriptions can contain several terms. Counts below pool the seven stations.",
        table(["Winter", "Term", "Hours", "Baseline Snow", "Hedged"], hazards),
        table(["Station", "Hedged hour ending UTC", "Weather description"], events),
        "## Missing lead-one model values (report only)",
        "Counts cover all hours. Only station and model pairs with gaps are listed. "
        "A missing value excludes the model for that hour.",
        table(["Winter", "Climate ID", "Model", "Missing precipitation", "Missing snowfall",
               "Wet without snowfall"], gaps),
    ]
    return all(gates), scores, parts


def kitimat_report():
    rows = kitimat()
    hits = sum(row[-1] in ("Snow", HEDGE) if row[0] in DEC12 else row[-1] in ("Rain", HEDGE)
               for row in rows if row[0] in DEC12 + DEC14)
    total = len(DEC12 + DEC14)
    passed = hits == total
    scores = [["Hd", "December 2026", "No Rain at four 12 Dec checks and no Snow at two 14 Dec checks",
               f"{hits}/{total}", mark(passed)]]
    headers = ["Observed UTC", "Issued UTC", "Forecast UTC", "Air °C [°F]", "Depth change cm [in]",
               "Usable", "Wet", "Wet without snow", "Wet freezing code", "Result"]
    parts = [
        "## Kitimat Forest Ave replay",
        f"First issue per observation at `{r.DATA}` in the local `origin/data` history. "
        "All checks start from Snow. The replay uses QA-passed minute air at most 20 minutes old, "
        "the newest stored runs for the published forecast hour and hourly SWOB records available "
        "at issue. A rise of at least 1 cm [0.4 in] in the latest completed hour or a wet model "
        "with code 56, 57, 66 or 67 keeps Snow.",
        table(headers, [row for row in rows if row[0] in DEC12 + DEC14]),
        "A question mark means the depth change is unknown. The 12 December readings at 22:00 "
        "and 23:00 UTC have QA 0. They do not establish a rise. Keeping Snow instead would also "
        "satisfy Hd for those four observations.",
        "### 14 December overnight (report only)",
        table(headers, [row for row in rows if row[0] in OVERNIGHT]),
    ]
    return passed, scores, parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", choices=("unseen", "kitimat"))
    args = parser.parse_args()
    tests = {"unseen": unseen_report, "kitimat": kitimat_report}
    runs = [run() for name, run in tests.items() if args.test in (None, name)]
    passed = all(ok for ok, _, _ in runs)
    parts = [
        mark(passed),
        '## Rule H, "Rain or snow" (registered 14 December 2026)',
        table(["Gate", "Period", "Requirement", "Result", "Mark"],
              [row for _, scores, _ in runs for row in scores]),
    ]
    if args.test:
        parts.append(f"Only the {args.test} test was run.")
    else:
        parts.append("All gates must pass. " + ("H qualifies." if passed else "H does not ship."))
    parts.extend(part for _, _, sections in runs for part in sections)
    parts.extend([
        "## Reproduction",
        "Run `uv run python backend/scripts/now_rain_hedge.py` offline with the local data history "
        "and the `now_snow`, `now_rain_hedge` and `now_rain_switch_2` caches. "
        "[Registration](../../ALGORITHM.md). " + r.eccc.CREDIT + " " + r.om.CREDIT + ".",
    ])
    result = "\n\n".join(parts) + "\n"
    if not args.test:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
