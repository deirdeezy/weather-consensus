"""Registered Rain switch and offline replay. Run from the project root."""
import json
import math
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import now_snow as ns  # noqa: E402
from now_rain_phase import LABELS  # noqa: E402
from snow_depth import WINTERS, TERRACE_A, POOL, model_span, prev_path  # noqa: E402
from wxc import hourly, nowcast, obs, phase, swob_archive  # noqa: E402
from wxc.refresh import iso  # noqa: E402

DATA = "1df0ba94c025ac38305ed3cc1bee6e6294e0907c"
LIQUID = {51, 53, 55, 61, 63, 65, 80, 81, 82}
VETO = {56, 57, 66, 67, *range(71, 78), 85, 86}
SNOW = "12T22:55 12T23:16 12T23:22 12T23:55 14T04:13 14T04:54 14T06:18 14T06:19 14T06:54 14T07:53"
EXPECTED = dict.fromkeys(SNOW.split(), "snow") | {
    "14T15:09": "rain", "14T15:58": "rain", "14T15:55": "snow"}


def rain_switch(*, falling, baseline, air, models, issued=None, observed=None, gauges=None,
                terrace=False):
    """R. Supply measured falling, QA-passed minute air, UTC epoch seconds,
    archived hour end -> (bucket, weighing) and (precip, snowfall, code) per model.
    Only the registered airport stress test omits age, gauges and codes.
    """
    if not falling or baseline != "snow" or air is None or not math.isfinite(air) or air <= 0:
        return False
    if not terrace:
        if issued is None or observed is None or not 0 <= issued - observed <= obs.MINUTE_FRESH_MIN * 60:
            return False
        end = issued - issued % 3600
        for hour in (end - 3600, end):
            pair = (gauges or {}).get(hour)
            if not pair or len(pair) != 2 or any(
                    v is None or not math.isfinite(v) or v < nowcast.WET_MM for v in pair):
                return False
    valid = wet = 0
    for mm, snow, code in models:
        if not terrace and code in VETO:
            return False
        if mm is None or not math.isfinite(mm) or mm < 0:
            continue
        valid += 1
        if mm >= nowcast.WET_MM:
            wet += 1
            if snow != 0 or (not terrace and code not in LIQUID):
                return False
    return valid >= 5 and 2 * wet > valid


def seconds(stamp):
    return int(datetime.fromisoformat(stamp).timestamp())


def blob(git, rev, path):
    """Read the exact issue tree without checking it out."""
    name = f"{rev}:kitimat/{path}"
    git.stdin.write((name + "\n").encode())
    git.stdin.flush()
    header = git.stdout.readline().split()
    if len(header) != 3:
        raise FileNotFoundError(name)
    raw = git.stdout.read(int(header[2]))
    git.stdout.read(1)
    return raw


def archive(git, rev, month, wanted=None):
    fields = json.loads(blob(git, rev, "swob/fields.json"))
    for line in blob(git, rev, f"swob/hourly-{month}.jsonl").splitlines():
        rec = json.loads(line)
        if wanted is None or rec["t"] in wanted:
            props, _ = swob_archive.expand(rec, fields)
            if props["msc_id-value"] != "1064324":
                raise ValueError(rec["t"])
            yield seconds(rec["t"]), props


def gauge_hours(git, rev, issued):
    end = issued - issued % 3600
    wanted = [iso(end - 3600), iso(end)]
    return {t: (obs._num_flagged(p, "rnfl_amt_pst1hr"), obs._num_flagged(p, "pcpn_amt_pst1hr"))
            for month in {s[:7] for s in wanted}
            for t, p in archive(git, rev, month, wanted)}


def model_hour(git, rev, entry):
    # The strip identifies the actual source pool, but starts at the next
    # whole hour. For an early issue the current condition uses an earlier hour.
    key = entry["now"]["condition"]["forecast_hour"][:16]
    state = json.loads(blob(git, rev, "state.json"))
    strip = entry["strip"][0]
    models = {}
    for model, logged in strip["by_source"].items():
        path = state[model]["file"].removeprefix("kitimat/")
        main, extra = (json.loads(blob(git, rev, prefix + path)) for prefix in ("", "hourly/"))
        if not main["fetched_at"] == extra["fetched_at"] <= entry["issued_at"]:
            raise ValueError((rev, path))
        h = main["response"]["hourly"]
        mm, snow = (nowcast._series(h, k) for k in ("precipitation", "snowfall"))
        if [mm.get(strip["valid"][:16]), snow.get(strip["valid"][:16])] != logged[1:3]:
            raise ValueError((rev, model, "strip mismatch"))
        extra_h = extra["response"]["hourly"]
        if "weather_code" not in extra_h:
            raise ValueError((rev, path, "weather_code"))
        models[model] = mm.get(key), snow.get(key), nowcast._series(extra_h, "weather_code").get(key)
    return models


def depth_rise(start, end):
    # No nonnegative snow depth can rise by 1 cm to an endpoint below 1 cm.
    if end is not None and end < 1:
        return False
    if start is None or end is None:
        raise ValueError(("missing depth for 1b", start, end))
    return end - start >= 1


def minute_air(block, stamp):
    # obs.build_now marks a minute temperature only if its QA flag passed.
    vf = block["values_from"]
    return block["temp"] if vf["temp"] == "minute" and vf["minute_at"] == stamp else None


def kitimat():
    commits = subprocess.check_output(
        ["git", "log", "--reverse", "--format=%H", DATA, "--", "kitimat/now_log.jsonl"],
        cwd=ROOT, text=True).splitlines()
    counts, seen, checks, switches = Counter(), set(), {}, []
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        logs = blob(git, DATA, "now_log.jsonl").splitlines()
        depths = {t: obs._num_flagged(p, "avg_snw_dpth_pst5mts")
                  for month in ("2026-11", "2026-12") for t, p in archive(git, DATA, month)}
        for rev, line in zip(commits, logs, strict=True):
            entry = json.loads(line)
            issue = entry["issued_at"]
            pn = entry["now"]["precip_now"]
            stamp = pn["observed_at"]
            repeat = issue.startswith("2026-12-14T15:55") and stamp.startswith("2026-12-14T15:09")
            if stamp in seen:
                counts["repeated"] += 1
                if not repeat:
                    continue
            seen.add(stamp)
            if not pn["falling"]:
                counts["dry"] += 1
                continue
            block = json.loads(blob(git, rev, "now.json"))
            if block["precip_now"] != pn:
                raise ValueError((rev, "observation mismatch"))
            vf = block["values_from"]
            air = minute_air(block, stamp)
            # Earlier issues lacked today's minute fallback. Reapply it before
            # calling the shipped condition, including 12 Dec at 22:55.
            if pn["wet_bulb_from"] != "minute" and air is not None and vf["humidity"] == "minute":
                tw = round(float(phase.wet_bulb(air, block["humidity"])), 1)
                block["precip_now"] = dict(pn, wet_bulb=tw, wet_bulb_from="minute")
                counts["recomputed"] += 1
            sources = entry["strip"][0]["by_source"]
            scores = json.loads(blob(git, rev, "scores.json"))
            if not hourly.phase_fixes(sources, scores, 1) or block["precip_now"]["wet_bulb_from"] != "minute":
                raise ValueError((rev, "cannot use the minute baseline"))
            baseline = nowcast.condition(block, None, station_values=entry["now"])[0]["class"]
            if baseline != "snow":
                counts["other_phase"] += 1
                continue
            key = "14T15:55" if repeat else stamp[8:16]
            issued, observed = seconds(issue), seconds(stamp)
            gauges = gauge_hours(git, rev, issued)
            models = model_hour(git, rev, entry)
            change = rain_switch(falling=pn["falling"], baseline=baseline, air=air, issued=issued,
                                 observed=observed, gauges=gauges, models=models.values())
            row = dict(observed=stamp, issue=issue, baseline=baseline, result="rain" if change else baseline,
                       air=air, gauges=gauges, models=models, forecast=entry["now"]["condition"]["forecast_hour"],
                       minute=(pn["rain_gauge_10min_mm"], pn["gauge_10min_mm"]))
            if key in EXPECTED and stamp.startswith("2026-12"):
                checks[key] = row
            if repeat:
                continue
            counts["snow"] += 1
            if change:
                start = observed - observed % 3600
                depth = [depths.get(start + k * 3600) for k in range(3)]
                row["depth"] = depth
                row["rise"] = any(depth_rise(a, b) for a, b in zip(depth, depth[1:]))
                switches.append(row)
        git.stdin.close()
    if EXPECTED.keys() != checks.keys():
        raise ValueError(("missing regression rows", EXPECTED.keys() - checks.keys()))
    return dict(counts=counts, checks=checks, switches=switches, unique=len(seen), issues=len(logs))


def truth_classes(term):
    words = term.lower()
    rain = bool(re.search(r"\b(rain|drizzle)\b", words) and
                not re.search(r"\b(snow|flurries|ice pellets)\b", words))
    return rain, ns.description(term) == "snow"


def terrace(winter):
    """One row per UTC hour ending in the registered winter, including gaps."""
    start, end = WINTERS[winter]
    hours = pd.date_range(start, periods=24 * ((end - start).days + 1), freq="h", tz="UTC")
    station = ns.station_frame(ns.CACHE / f"{TERRACE_A}_{winter}.json")
    rows = station.reindex(hours)
    rows["absent"] = ~hours.isin(station.index)
    mm, snow = pd.DataFrame(index=hours), pd.DataFrame(index=hours)
    for m in POOL:
        span = model_span(m, (start, end))
        if not span:
            mm[m] = snow[m] = float("nan")
            continue
        path = prev_path(TERRACE_A, winter, m)
        h = json.loads(path.read_text())["hourly"]
        index = pd.to_datetime(h["time"], utc=True)
        for field, frame in (("precipitation_previous_day1", mm), ("snowfall_previous_day1", snow)):
            frame[m] = pd.Series(h[field], index=index, dtype=float)
    rows["tw"] = phase.wet_bulb(rows.TEMP, rows.RELATIVE_HUMIDITY)
    rows["baseline"] = rows.tw.map(phase.hour_share).eq(1)
    rows["rain"], rows["snow"] = zip(*(truth_classes(t) if pd.notna(t) else (False, False)
                                       for t in rows.WEATHER_ENG_DESC))
    rows["falling"] = rows.truth.isin(["snow", "precip"])
    rows["switch"] = [
        rain_switch(falling=falling, baseline="snow" if baseline else None, air=air,
                    models=zip(p, s, [None] * len(POOL)), terrace=True)
        for falling, baseline, air, p, s in zip(rows.falling, rows.baseline, rows.TEMP,
                                               mm.to_numpy(), snow.to_numpy(), strict=True)]
    rows["valid"] = mm.ge(0).sum(axis=1)
    rows["wet_missing"] = (mm.ge(nowcast.WET_MM) & snow.isna()).any(axis=1)
    missing = {m: (mm[m].isna().sum(), snow[m].isna().sum(),
                   (mm[m].ge(nowcast.WET_MM) & snow[m].isna()).sum()) for m in POOL}
    return rows, missing


def winter_gates(rain, lost, baseline):
    return rain > lost, baseline > 0 and 100 * lost <= 3 * baseline


def table(headers, rows):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"

    return "\n".join([line(headers), line([":-:"] * len(headers)), *map(line, rows)])


def mark(passed):
    return "PASS" if passed else "FAIL"


def amount(value, scale=25.4):
    if value is None:
        return "?"
    return f"{value:g} [{value / scale:.3f}]"


def report(replay, winters):
    checks, switches, c = replay["checks"], replay["switches"], replay["counts"]
    hits = sum(checks[k]["baseline"] == "snow" and checks[k]["result"] == v for k, v in EXPECTED.items())
    rises = sum(r["rise"] for r in switches)
    switched_hours = len({r["observed"][:13] for r in switches})
    gates = [hits == len(EXPECTED), rises == 0]
    scores = [["1a", "Kitimat", f"{hits}/{len(EXPECTED)} regression checks", mark(gates[0])],
              ["1b", "Kitimat", f"{rises}/{len(switches)} switches with a depth rise at the limit or above "
               f"({switched_hours} distinct hours)", mark(gates[1])]]
    counts, exclusions, hazards, gaps, corrections = [], [], [], [], []
    for winter, (rows, missing) in winters.items():
        changed = rows.switch
        rain = (changed & rows.rain).sum()
        lost = (changed & rows.snow).sum()
        baseline = (rows.baseline & rows.snow).sum()
        a, b = winter_gates(rain, lost, baseline)
        gates.extend([a, b])
        scores.extend([["2a", winter, f"{rain} rain corrections vs {lost} snow losses", mark(a)],
                       ["2b", winter, f"{lost}/{baseline} snow calls lost ({lost / baseline:.2%})", mark(b)]])
        candidate = rows.falling & rows.baseline & rows.TEMP.gt(0)
        for t, row in rows[changed].iterrows():
            corrections.append([t.strftime("%Y-%m-%d %H:%M"), row.WEATHER_ENG_DESC, row.valid])
        counts.append([winter, len(rows), rows.absent.sum(), (rows.truth.isna() & ~rows.absent).sum(),
                       rows.truth.eq("dry").sum(), rows.falling.sum(), rows.snow.sum(), baseline])
        exclusions.append([winter, (rows.falling & rows.tw.isna()).sum(), (rows.falling & rows.baseline).sum(),
                           candidate.sum(), (candidate & rows.valid.lt(5)).sum(),
                           (candidate & rows.wet_missing).sum(), changed.sum()])
        for term in ("Freezing Rain", "Freezing Drizzle", "Ice Pellets"):
            mask = rows.WEATHER_ENG_DESC.str.contains(term, case=False, na=False)
            hazards.append([winter, term, mask.sum(), (mask & rows.baseline).sum(), (mask & changed).sum()])
        for m, values in missing.items():
            gaps.append([winter, LABELS[m], *values])

    parts = [
        mark(all(gates)),
        "## Registered Rain switch, 14 December 2026",
        table(["Gate", "Sample", "Result", "Mark"], scores),
        "Gate 2a requires a strict win in each winter. A tie fails. Gate 2b allows at most 3% loss per winter.",
        "## Counts and exclusions",
        f"Kitimat Forest Ave (1064324), UTC. From the 27 November archive start, the log covers "
        f"28 November 05:10 to 14 December 17:11. {replay['issues']} issues, {c['repeated']} repeats removed, "
        f"{replay['unique']} first observations. Of these, {c['dry']} were dry, {c['other_phase']} had another "
        f"falling phase and {c['snow']} had measured precipitation with baseline Snow. The 15:55 repeat "
        "counts only in 1a. The two December storms used to design R are regression checks.",
        f"The replay uses each publication's Git tree for minute provenance, completed hours and paired pulls. "
        f"It recalculates {c['recomputed']} older wet-bulbs from minute air and humidity using the shipped "
        "fallback, including 12 December 22:55. Snow depth is used only for scoring. The limit is a rise of "
        "1 cm [0.4 in] in either the observation hour or the following hour.",
        "Terrace A (1068134), 1 November to 31 March UTC. Absent hours, unknown descriptions and dry hours "
        "are excluded from phase scoring. The light-snow classes count snow, flurries or ice pellets without "
        "rain or drizzle as snow. Rain or drizzle without a snow term counts as rain. Mixed descriptions "
        "earn no correction. Hourly wet-bulb uses station air and humidity without rounding.",
        table(["Winter", "Hours", "Absent", "NA", "Dry", "Precipitation", "True snow", "True snow called Snow"],
              counts),
        table(["Winter", "Precipitation missing Tw", "Baseline Snow", "Air above freezing", "Under 5 valid",
               "Wet model missing snowfall", "Switched"], exclusions),
        "The last two model checks count hours with baseline Snow and air above 0 °C [32 °F]. "
        "A wet model needs an explicit zero for snowfall. The airport test omits gauges and codes. "
        "Every hour with positive air still needs a strict wet majority among at least five valid "
        "precipitation readings. Wet starts at 0.2 mm [0.008 in].",
        "## Kitimat switches, report only",
        "Times are December UTC. Gauge pairs show bucket / weighing in mm [in], first over ten minutes "
        "and then for the two completed hours, older first. Depth in cm [in] runs from the start of "
        "the observation hour through the next two hour ends.",
    ]
    details, forecasts = [], []
    for row in switches:
        stamp = row["observed"][8:16]
        gauges = [row["minute"], *(pair for _, pair in sorted(row["gauges"].items()))]
        details.append([stamp, row["issue"][11:19], f'{row["air"]:g} [{32 + row["air"] * 1.8:.2f}]',
                        *[" / ".join(map(amount, pair)) for pair in gauges],
                        " → ".join(amount(v, 2.54) for v in row["depth"])])
        cells = []
        for model in POOL:
            mm, snow, code = row["models"].get(model, (None, None, None))
            cells.append(f"{amount(mm)} / {amount(snow, 2.54)} / {int(code) if code is not None else '?'}")
        forecasts.append([stamp, row["forecast"][11:16], *cells])
    parts.extend([
        table(["Observed", "Issued", "Air °C [°F]", "10 min", "Older hour", "Latest hour", "Depth"], details),
        "The question mark is the 9 December 20:00 starting depth. Its archived zero has QA 0. "
        "The 21:00 and 22:00 readings both passed QA at 0 cm [0 in]. No nonnegative starting depth "
        "can rise to zero, so this case is decidable without imputing a value.",
        "Model entries show precipitation in mm [in] / snowfall in cm [in] / weather code at the forecast "
        "hour ending UTC. Columns follow the deterministic pool.",
        table(["Observed", "End", *(LABELS[m] for m in POOL)], forecasts),
        "## Terrace A, report only",
        "All six switches came from one six-hour period. The second winter had no switches.",
        table(["Hour ending UTC", "Weather description", "Valid precipitation models"], corrections),
        "Counts include descriptions with more than one term.",
        table(["Winter", "Term", "Hours", "Baseline Snow", "Switched to Rain"], hazards),
        "Missing lead-one model values in all UTC hours. The last column counts wet predictions without "
        "a snowfall amount. One hour can affect several models.",
        table(["Winter", "Model", "Missing precipitation", "Missing snowfall", "Wet missing snowfall"], gaps),
        "## Reproduction",
        f"Run `uv run python backend/scripts/now_rain_switch.py` with the local data history at "
        f"`{DATA}` and the original `data/cache/now_snow` and `data/cache/snow_depth/om/1068134` "
        "files. [Registration](../../ALGORITHM.md). Data Source: Environment and Climate Change Canada. "
        "Weather data by Open-Meteo.com (CC BY 4.0).",
    ])
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    result = report(kitimat(), {winter: terrace(winter) for winter in WINTERS})
    path = ROOT / "docs/research/now_rain_switch/results.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result)
    print(result, end="")
