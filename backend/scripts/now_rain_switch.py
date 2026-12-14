"""Registered Rain switch and offline replay. Run from the project root."""
import argparse
import json
import math
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import now_snow as ns  # noqa: E402
import snow_depth as sd  # noqa: E402
from now_rain_phase import LABELS  # noqa: E402
from snow_depth import WINTERS, TERRACE_A, POOL, model_span, prev_path  # noqa: E402
from wxc import eccc, hourly, nowcast, obs, openmeteo as om, phase, swob_archive  # noqa: E402
from wxc.refresh import iso  # noqa: E402

DATA = "1df0ba94c025ac38305ed3cc1bee6e6294e0907c"
UNSEEN_STATIONS = (
    ("1066482", "Prince Rupert A"),
    ("1077498", "Smithers A"),
)
UNSEEN_CACHE = ROOT / "data" / "cache" / "now_rain_switch_2"
UNSEEN_OUT = ROOT / "docs" / "research" / "now_rain_switch_2" / "results.md"
UNSEEN_BUDGET = 400.0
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
            row = dict(rev=rev, observed=stamp, issue=issue, baseline=baseline, result="rain" if change else baseline,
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


def unseen_om_path(cid, winter, model):
    return UNSEEN_CACHE / "om" / cid / f"{winter}_{model}.json"


def station_meta_by_id(cid):
    query = urlencode({"f": "json", "CLIMATE_IDENTIFIER": cid, "skipGeometry": "true"})
    data = sd.eccc_get(f"{sd.ECCC}/climate-stations/items?{query}")
    features = data.get("features") or []
    if not features:
        raise ValueError(f"ECCC station not found: {cid}")
    return features[0]["properties"]


def fetch_unseen(budget=UNSEEN_BUDGET):
    """Fetch missing ECCC hourly truth and fresh Open-Meteo lead-1 Previous Runs
    for the pre-registered unseen stations (Prince Rupert A and Smithers A)."""
    UNSEEN_CACHE.mkdir(parents=True, exist_ok=True)
    meta = sd.cached(
        UNSEEN_CACHE / "stations.json",
        lambda: {cid: station_meta_by_id(cid) for cid, _ in UNSEEN_STATIONS},
    )
    for cid, name in UNSEEN_STATIONS:
        print(f"Station {name} ({cid}): {meta[cid]['STATION_NAME']}", flush=True)
        for winter, (start, end) in WINTERS.items():
            sd.cached(ns.CACHE / f"{cid}_{winter}.json",
                      lambda cid=cid, start=start, end=end: ns.climate(cid, start, end))

    todo = [
        (cid, name, winter, model, start, end)
        for cid, name in UNSEEN_STATIONS
        for winter, (start, end) in WINTERS.items()
        for model in POOL
        if not unseen_om_path(cid, winter, model).exists()
    ]
    est = sum(sd.weighted_cost(2, start, end) for *_, start, end in todo)
    print(f"Open-Meteo estimate: {len(todo)} calls, {est:.2f} weighted (budget {budget:.0f})", flush=True)
    if est > budget:
        raise SystemExit(f"Estimated cost {est:.2f} exceeds budget {budget:.0f}: nothing fetched")

    om.usage.clear()
    recent = []
    for cid, name, winter, model, start, end in todo:
        lat, lon, elev = sd.point_of(cid, meta)
        url = om.previous_runs_url(
            lat, lon, elev, sd.DOCS_IDS.get(model, model),
            start.isoformat(), end.isoformat(),
            leads=(1,), variables=("precipitation", "snowfall"),
        )
        sd.throttle(recent, sd.weighted_cost(2, start, end))
        data = om.get_json(url)
        h = data.get("hourly") or {}
        expected = pd.date_range(start, periods=24 * ((end - start).days + 1), freq="h")
        if (not pd.to_datetime(h.get("time", [])).equals(expected)
                or len(h.get("precipitation_previous_day1", [])) != len(expected)
                or len(h.get("snowfall_previous_day1", [])) != len(expected)):
            raise ValueError(f"Incomplete Previous Runs response for {name} {winter} {model}")
        path = unseen_om_path(cid, winter, model)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    log_path = UNSEEN_CACHE / "fetch_log.json"
    prior = json.loads(log_path.read_text()) if log_path.exists() else {"calls": []}
    prior["calls"].extend(om.usage)
    prior["total_calls"] = len(prior["calls"])
    prior["total_weighted_cost"] = round(sum(float(c.get("cost") or 0) for c in prior["calls"]), 4)
    prior["eccc_requests_last_run"] = sd.eccc_requests[0]
    log_path.write_text(json.dumps(prior, indent=2))
    print(om.usage_summary(), flush=True)
    print(f"Cumulative logged Open-Meteo: {prior['total_calls']} calls, "
          f"{prior['total_weighted_cost']:.2f} weighted", flush=True)
    print(f"ECCC requests: {sd.eccc_requests[0]}", flush=True)


def missing_spans(index, mask):
    """Describe contiguous UTC hour spans where mask is True."""
    count = int(mask.sum())
    if count == 0:
        return "none"
    if count == len(index):
        return f"all ({index[0]:%Y-%m-%d %H:%M} to {index[-1]:%Y-%m-%d %H:%M})"
    spans = []
    in_span = False
    start = None
    prev = None
    for ts, flag in zip(index, mask):
        if flag and not in_span:
            start = ts
            in_span = True
        elif not flag and in_span:
            spans.append((start, prev))
            in_span = False
        prev = ts
    if in_span:
        spans.append((start, prev))
    fmt = lambda a, b: (f"{a:%Y-%m-%d %H:%M}" if a == b
                        else f"{a:%Y-%m-%d %H:%M} to {b:%Y-%m-%d %H:%M}")
    if len(spans) <= 3:
        return "; ".join(fmt(a, b) for a, b in spans)
    return f"{len(spans)} spans ({spans[0][0]:%Y-%m-%d %H:%M} to {spans[-1][1]:%Y-%m-%d %H:%M})"


def airport_inputs(cid, winter, om_path_fn, *, require_full_grid=False):
    """Shared hourly truth, shipped baseline and lead-one values for R and H."""
    start, end = WINTERS[winter]
    hours = pd.date_range(start, periods=24 * ((end - start).days + 1), freq="h", tz="UTC")
    station = ns.station_frame(ns.CACHE / f"{cid}_{winter}.json")
    if station.index.has_duplicates:
        station = station[~station.index.duplicated(keep="last")]
    rows = station.reindex(hours)
    rows["absent"] = ~hours.isin(station.index)
    mm, snow = pd.DataFrame(index=hours), pd.DataFrame(index=hours)
    for m in POOL:
        path = om_path_fn(cid, winter, m)
        if not path.exists():
            raise FileNotFoundError(f"Missing Open-Meteo cache: {path}. Run with --test unseen --fetch.")
        h = json.loads(path.read_text())["hourly"]
        index = pd.to_datetime(h["time"], utc=True)
        if require_full_grid and not index.equals(hours):
            raise ValueError(f"Incomplete hour grid for {cid} {winter} {m}")
        for field, frame in (("precipitation_previous_day1", mm), ("snowfall_previous_day1", snow)):
            vals = h.get(field)
            if require_full_grid and (vals is None or len(vals) != len(hours)):
                raise ValueError(f"Incomplete {field} array for {cid} {winter} {m}")
            frame[m] = pd.Series(vals, index=index, dtype=float) if vals is not None else float("nan")
    rows["tw"] = phase.wet_bulb(rows.TEMP, rows.RELATIVE_HUMIDITY)
    rows["baseline"] = rows.tw.map(phase.hour_share).eq(1)
    rows["rain"], rows["snow"] = zip(*(truth_classes(t) if pd.notna(t) else (False, False)
                                       for t in rows.WEATHER_ENG_DESC))
    rows["falling"] = rows.truth.isin(["snow", "precip"])
    return rows, mm, snow


def airport_winter(cid, winter, om_path_fn=unseen_om_path):
    """Test 2 airport form of R for one station and winter."""
    rows, mm, snow = airport_inputs(cid, winter, om_path_fn)
    hours = rows.index
    rows["switch"] = [
        rain_switch(falling=falling, baseline="snow" if baseline else None, air=air,
                    models=zip(p, s, [None] * len(POOL)), terrace=True)
        for falling, baseline, air, p, s in zip(rows.falling, rows.baseline, rows.TEMP,
                                               mm.to_numpy(), snow.to_numpy(), strict=True)]
    rows["valid"] = mm.ge(0).sum(axis=1)
    rows["wet_missing"] = (mm.ge(nowcast.WET_MM) & snow.isna()).any(axis=1)
    missing = {
        m: (
            int(mm[m].isna().sum()),
            int(snow[m].isna().sum()),
            int((mm[m].ge(nowcast.WET_MM) & snow[m].isna()).sum()),
            missing_spans(hours, snow[m].isna()),
        )
        for m in POOL
    }
    return rows, missing


def unseen_report(winters_by_station, meta=None, fetch_log=None):
    """Build docs/research/now_rain_switch_2/results.md for the pre-registered unseen test."""
    gates = []
    scores = []
    station_scores = []
    counts_rows = []
    exclusion_rows = []
    switched_rows = []
    hazard_rows = []
    gap_rows = []

    def add_counts(winter, sample, rows):
        changed = rows.switch
        baseline = int((rows.baseline & rows.snow).sum())
        candidate = rows.falling & rows.baseline & rows.TEMP.gt(0)
        counts_rows.append([
            winter, sample, len(rows), int(rows.absent.sum()),
            int((rows.truth.isna() & ~rows.absent).sum()),
            int(rows.truth.eq("dry").sum()), int(rows.falling.sum()),
            int(rows.snow.sum()), baseline,
        ])
        exclusion_rows.append([
            winter, sample, int((rows.falling & rows.tw.isna()).sum()),
            int((rows.falling & rows.baseline).sum()), int(candidate.sum()),
            int((candidate & rows.valid.lt(5)).sum()),
            int((candidate & rows.wet_missing).sum()), int(changed.sum()),
        ])

    def add_hazards(winter, sample, rows):
        changed = rows.switch
        for term in ("Freezing Rain", "Freezing Drizzle", "Ice Pellets"):
            mask = rows.WEATHER_ENG_DESC.str.contains(term, case=False, na=False)
            hazard_rows.append([
                winter, sample, term, int(mask.sum()),
                int((mask & rows.baseline).sum()), int((mask & changed).sum()),
            ])

    for winter in WINTERS:
        station_frames = []
        for cid, name in UNSEEN_STATIONS:
            rows, missing = winters_by_station[winter][cid]
            station_frames.append(rows)
            changed = rows.switch
            rain = int((changed & rows.rain).sum())
            lost = int((changed & rows.snow).sum())
            baseline = int((rows.baseline & rows.snow).sum())
            a, b = winter_gates(rain, lost, baseline)
            pct = f"{lost / baseline:.2%}" if baseline else "n/a"
            station_scores.append([
                winter, name, f"{rain} rain vs {lost} snow ({mark(a)})",
                f"{lost}/{baseline} ({pct}, {mark(b)})",
            ])
            for t, row in rows[changed].iterrows():
                outcome = "rain" if row.rain else ("snow loss" if row.snow else "other")
                air_s = f"{row.TEMP:.1f} [{32 + row.TEMP * 1.8:.1f}]"
                tw_s = f"{row.tw:.2f} [{32 + row.tw * 1.8:.2f}]"
                switched_rows.append([
                    winter, name, t.strftime("%Y-%m-%d %H:%M"),
                    row.WEATHER_ENG_DESC, air_s, tw_s, int(row.valid), outcome,
                ])
            for m, (mp, ms, wms, span) in missing.items():
                gap_rows.append([winter, name, LABELS[m], mp, ms, wms, span])

        pooled = pd.concat(station_frames)
        changed = pooled.switch
        rain = int((changed & pooled.rain).sum())
        lost = int((changed & pooled.snow).sum())
        baseline = int((pooled.baseline & pooled.snow).sum())
        a, b = winter_gates(rain, lost, baseline)
        gates.extend([a, b])
        pct = f"{lost / baseline:.2%}" if baseline else "n/a"
        rain_word = "rain correction" if rain == 1 else "rain corrections"
        loss_word = "snow loss" if lost == 1 else "snow losses"
        scores.extend([
            ["2a", f"{winter} (pooled)", f"{rain} {rain_word} vs {lost} {loss_word}", mark(a)],
            ["2b", f"{winter} (pooled)", f"{lost}/{baseline} snow calls lost ({pct})", mark(b)],
        ])
        add_counts(winter, "Pooled", pooled)
        add_hazards(winter, "Pooled", pooled)
        for cid, name in UNSEEN_STATIONS:
            rows, _ = winters_by_station[winter][cid]
            add_counts(winter, name, rows)
            add_hazards(winter, name, rows)

    station_meta_rows = []
    if meta:
        for cid, name in UNSEEN_STATIONS:
            p = meta[cid]
            lat, lon, elev = sd.point_of(cid, meta)
            elev_s = f"{elev:.1f} m [{elev * 3.28084:.0f} ft]" if elev is not None else "?"
            station_meta_rows.append([name, cid, p.get("STATION_NAME", ""), f"{lat:.4f}", f"{lon:.4f}", elev_s])

    parts = [
        mark(all(gates)),
        "## Registered Rain switch, second attempt on unseen stations, 14 December 2026",
        table(["Gate", "Sample", "Result", "Mark"], scores),
        "Pre-registered in `docs/ALGORITHM.md` (14 December 2026). Both gates must pass in each winter on "
        "Prince Rupert A (1066482) and Smithers A (1077498) pooled. Gate 2a requires strictly more rain "
        "corrections than snow losses (a tie fails). Gate 2b allows at most 3% snow calls lost per winter. "
        "Kitimat checks 1a and 1b already passed in the first attempt and are unchanged.",
        "## Counts and exclusions",
        "1 November to 31 March UTC in both winters. Absent hours, unknown descriptions (NA) and dry hours "
        "are excluded from phase scoring. Classes and hourly wet-bulb match Test 2 of the first attempt: "
        "snow, flurries or ice pellets without rain or drizzle count as snow; rain or drizzle without a snow "
        "term count as rain; mixed descriptions earn no correction. The airport form of R uses positive air "
        "temperature (above 0.0 °C [32.0 °F]), at least 5 valid models, a strict wet majority at 0.2 mm "
        "[0.008 in] or more, and explicit zero snowfall on every wet model (no gauges or weather codes).",
    ]
    if station_meta_rows:
        parts.append(table(["Station", "Climate ID", "ECCC name", "Lat", "Lon", "Elevation"], station_meta_rows))
    parts.extend([
        table(["Winter", "Sample", "Hours", "Absent", "NA", "Dry", "Precipitation", "True snow",
               "True snow called Snow"], counts_rows),
        table(["Winter", "Sample", "Precipitation missing Tw", "Baseline Snow", "Air above freezing",
               "Under 5 valid", "Wet model missing snowfall", "Switched"], exclusion_rows),
        "## Each station alone, report only",
        "Report only; the pass rule uses the two stations pooled per winter.",
        table(["Winter", "Station", "2a (rain vs snow loss)", "2b (snow calls lost)"], station_scores),
    ])
    if switched_rows:
        parts.append("All switched hours (air and wet-bulb in °C [°F]):")
        parts.append(table(
            ["Winter", "Station", "Hour ending UTC", "Weather description",
             "Air °C [°F]", "Tw °C [°F]", "Valid models", "Outcome"],
            switched_rows,
        ))
    else:
        parts.append("No hours were switched in either winter at either station.")
    parts.extend([
        "## Freezing precipitation and pellets, report only",
        "Counts include descriptions with more than one term.",
        table(["Winter", "Sample", "Term", "Hours", "Baseline Snow", "Switched to Rain"], hazard_rows),
        "## Missing snowfall by model and span, report only",
        "Lead-1 Open-Meteo Previous Runs precipitation and snowfall in all 3,624 UTC hours per winter. "
        "Wet missing snowfall counts hours where a model had 0.2 mm [0.008 in] or more precipitation and no snowfall value.",
        table(["Winter", "Station", "Model", "Missing precipitation", "Missing snowfall",
               "Wet missing snowfall", "Missing snowfall span (UTC)"], gap_rows),
        "## Reproduction and API usage",
    ])
    if fetch_log:
        parts.append(
            f"Fresh Open-Meteo Previous Runs fetch logged {fetch_log['total_calls']} calls and "
            f"{fetch_log['total_weighted_cost']:.2f} weighted calls (from `X-RateLimit-Cost` headers; "
            f"limit 400 weighted calls)."
        )
    parts.append(
        "Run `uv run python backend/scripts/now_rain_switch.py --test unseen --fetch` then "
        "`uv run python backend/scripts/now_rain_switch.py --test unseen`. "
        "[Registration](../../ALGORITHM.md). " + eccc.CREDIT + " " + om.CREDIT + "."
    )
    return "\n\n".join(parts) + "\n"


def run_unseen():
    meta_path = UNSEEN_CACHE / "stations.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else None
    log_path = UNSEEN_CACHE / "fetch_log.json"
    fetch_log = json.loads(log_path.read_text()) if log_path.exists() else None
    winters_by_station = {
        winter: {cid: airport_winter(cid, winter) for cid, _ in UNSEEN_STATIONS}
        for winter in WINTERS
    }
    result = unseen_report(winters_by_station, meta=meta, fetch_log=fetch_log)
    UNSEEN_OUT.parent.mkdir(parents=True, exist_ok=True)
    UNSEEN_OUT.write_text(result)
    print(result, end="")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", choices=("rain1", "unseen"), default="rain1",
                        help="which registered test to run (default: rain1)")
    parser.add_argument("--fetch", action="store_true",
                        help="fetch missing ECCC and Open-Meteo inputs for --test unseen")
    args = parser.parse_args(argv)
    if args.test == "unseen":
        if args.fetch:
            fetch_unseen()
        else:
            run_unseen()
        return
    if args.fetch:
        raise SystemExit("--fetch is only supported with --test unseen")
    result = report(kitimat(), {winter: terrace(winter) for winter in WINTERS})
    path = ROOT / "docs/research/now_rain_switch/results.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
