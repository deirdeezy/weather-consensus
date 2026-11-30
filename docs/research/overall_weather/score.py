"""Offline daily verification of frozen issued ledgers or the bundled fixed-run pilot."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
import json
from math import isfinite
from pathlib import Path
from statistics import mean
import sys

from design import (CLIMO_YEARS, HERE, MIN_CLIMO, PILOT_DAYS, PILOT_HISTORY, PILOT_MODELS,
                    PILOT_POINT, ROOT, WIND_KMH)

sys.path.insert(0, str(ROOT / "backend"))
from wxc import hourly, nowcast
from wxc.daily import MIN_HOURS

WORDS = hourly.CLASSES
PHASE = ("rain", "snow", "mixed")
SKY = ("clear", "partly", "cloudy")


def number(value, upper=None):
    if value is None or value == "":
        return None
    n = float(value)
    if not isfinite(n) or n < 0 or (upper is not None and n > upper):
        raise ValueError(f"out-of-range observation or forecast: {value}")
    return n


def bounds_class(lo, hi, classifier):
    if lo is None or hi is None:
        return None
    if lo > hi:
        raise ValueError("reversed observation bounds")
    a, b = classifier(lo), classifier(hi)
    return a if a == b else None


def truth(row):
    """Measured phase mass in mm water equivalent. Unassigned water has unknown phase."""
    total = number(row.get("precip_mm"))
    rain = number(row.get("known_rain_mm"))
    snow = number(row.get("known_snow_we_mm"))
    wet = None if total is None else total >= hourly.WET_DAY_MM
    phase = fraction = None
    if row.get("phase_excluded", "") not in ("", "0", "1"):
        raise ValueError("phase_excluded must be blank, 0 or 1")
    if total is not None and (rain or 0) + (snow or 0) > total + 1e-8:
        raise ValueError("classified phase water exceeds measured total")
    if wet and row.get("phase_excluded") != "1":
        lo = round((snow or 0) / total, 10)
        hi = round(1 - (rain or 0) / total, 10)
        phase = bounds_class(lo, hi, hourly.phase_from_share)
        if lo == hi:
            fraction = lo
    sky = bounds_class(number(row.get("cloud_lo_pct"), 100), number(row.get("cloud_hi_pct"), 100),
                       nowcast.sky_class)
    speed = number(row.get("wind_max_kmh"))
    return dict(wet=wet, word=phase if wet else sky if wet is False else None,
                snow_share=fraction, windy=None if speed is None else speed >= WIND_KMH)


def hourly_bounds(hours):
    """24 ordered UTC slots, already QC'd and collocated. Times are checked by the caller."""
    if len(hours) != 24:
        raise ValueError("one row per hour of a complete climate day required")
    lows, highs, speeds = [], [], []
    for h in hours:
        lo, hi = number(h.get("cloud_lo_pct"), 100), number(h.get("cloud_hi_pct"), 100)
        if (lo is None) != (hi is None) or (lo is not None and lo > hi):
            raise ValueError("invalid hourly sky bounds")
        lows.append(0 if lo is None else lo)
        highs.append(100 if hi is None else hi)
        speeds.append(number(h.get("wind_kmh")))
    return dict(cloud_lo_pct=mean(lows), cloud_hi_pct=mean(highs),
                wind_max_kmh=max(speeds) if None not in speeds else None)


def daily_truth(path):
    """Reduce QC-screened measurements in UTC, one station and one source per file."""
    days = defaultdict(dict)
    with path.open() as src:
        for row in csv.DictReader(src):
            t = datetime.strptime(row["utc_hour_start"], "%Y-%m-%dT%H:00:00Z")
            day = hourly.climate_date(t)
            if t in days[day]:
                raise ValueError("duplicate observation hour")
            days[day][t] = row
    for day, samples in sorted(days.items()):
        start = datetime.combine(day, datetime.min.time()) + timedelta(hours=6)
        hours = [samples.get(start + timedelta(hours=i), {}) for i in range(24)]
        amounts = [number(h.get("precip_mm")) for h in hours]
        phases = [h.get("phase", "") for h in hours]
        if any(p not in ("", "rain", "snow", "mixed", "unknown", "excluded") for p in phases):
            raise ValueError("unknown observed phase code")
        yield dict(date=str(day), precip_mm=sum(amounts) if None not in amounts else None,
                   known_rain_mm=sum(v for v, p in zip(amounts, phases) if v is not None and p == "rain"),
                   known_snow_we_mm=sum(v for v, p in zip(amounts, phases) if v is not None and p == "snow"),
                   phase_excluded="1" if "excluded" in phases else "0", **hourly_bounds(hours))


def ratio(a, b):
    return a / b if b else None


def categories(pairs, labels):
    """Keep other-regime calls and abstentions in the observed class denominator."""
    matrix = {o: dict.fromkeys((*labels, "other", "missing"), 0) for o in labels}
    for forecast, observed in pairs:
        key = forecast if forecast in labels else "missing" if forecast is None else "other"
        matrix[observed][key] += 1
    events = {}
    for label in labels:
        hit = matrix[label][label]
        miss = sum(matrix[label].values()) - hit
        false = sum(row[label] for o, row in matrix.items() if o != label)
        events[label] = dict(hits=hit, misses=miss, false_alarms=false,
                             pod=ratio(hit, hit+miss), far=ratio(false, hit+false))
    correct = sum(matrix[o][o] for o in labels)
    missing = sum(row["missing"] for row in matrix.values())
    return dict(n=len(pairs), correct=correct, forecast_missing=missing, accuracy=ratio(correct, len(pairs)),
                accuracy_when_called=ratio(correct, len(pairs)-missing), matrix=matrix, events=events)


def skill(errors, reference):
    if not errors or not sum(reference):
        return None
    return 1 - sum(errors) / sum(reference)


def climatology(history, minimum):
    """Fit wet frequency and modal word separately from the supplied prior observations."""
    wet = [v["wet"] for v in history if v["wet"] is not None]
    words = Counter(v["word"] for v in history if v["word"] is not None)
    return dict(wet=mean(wet) if len(wet) >= minimum else None,
                word=max(WORDS, key=lambda w: words[w]) if words.total() >= minimum else None,
                n_wet=len(wet), n_word=words.total())


def summary(cases):
    word, wet, wind = [], [], []
    brier, bs_paired, bs_ref, errors, ref_errors, share_errors = [], [], [], [], [], []
    for forecast, observed, normal in cases:
        call = forecast["condition"]
        if call is not None and call not in WORDS:
            raise ValueError(f"unknown forecast word: {call}")
        pct = number(forecast["chance_pct"], 100)
        share = number(forecast.get("snow_share"), 1)
        speed = number(forecast.get("wind_max_kmh"))
        captured = forecast.get("weather_captured", True)
        if captured and observed["word"] is not None:
            word.append((call, observed["word"]))
            if normal["word"] is not None:
                errors.append(call != observed["word"])
                ref_errors.append(normal["word"] != observed["word"])
        if observed["wet"] is not None:
            event = observed["wet"]
            wet.append((None if pct is None else pct >= 50, event))
            if pct is not None:
                loss = (pct/100 - event)**2
                brier.append(loss)
                if normal["wet"] is not None:
                    bs_paired.append(loss)
                    bs_ref.append((normal["wet"] - event)**2)
        if captured and observed["windy"] is not None:
            wind.append((None if speed is None else speed >= WIND_KMH, observed["windy"]))
        if share is not None and observed["snow_share"] is not None:
            share_errors.append(abs(share-observed["snow_share"]))
    def binary(pairs, yes, no):
        def label(x):
            return None if x is None else yes if x else no
        return categories([(label(f), label(o)) for f, o in pairs], (yes, no))

    return {"forecast_rows": len(cases),
            "weather_archive_missing": sum(not f.get("weather_captured", True) for f, _, _ in cases),
            "condition_truth_known": sum(o["word"] is not None for _, o, _ in cases),
            "condition": categories(word, WORDS),
            "phase_on_observed_wet": categories([(f, o) for f, o in word if o in PHASE], PHASE),
            "sky_on_observed_dry": categories([(f, o) for f, o in word if o in SKY], SKY),
            "wet": binary(wet, "wet", "dry"), "wind": binary(wind, "windy", "below"),
            "wet_brier_n": len(brier), "wet_brier": mean(brier) if brier else None,
            "wet_bss_n": len(bs_ref), "wet_ref_brier": mean(bs_ref) if bs_ref else None,
            "wet_bss": skill(bs_paired, bs_ref), "condition_skill_n": len(errors),
            "condition_accuracy_gain": mean(ref_errors)-mean(errors) if errors else None,
            "condition_skill": skill(errors, ref_errors), "snow_share_n": len(share_errors),
            "snow_share_mae": mean(share_errors) if share_errors else None}


def ledger(path, slot):
    seen = set()
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        issue = json.loads(line)
        if issue["slot"] != slot:
            continue
        issue_day = date.fromisoformat(issue["issue_date"])
        issued = datetime.fromisoformat(issue["issued_at"])
        weather = issue.get("weather", {})
        for field in ("condition", "snow_share", "wind_max_kmh"):
            if field in weather and len(weather[field]) != len(issue["days"]):
                raise ValueError("ledger weather columns misaligned")
        for i, row in enumerate(issue["days"]):
            lead = row[0]
            day = issue_day + timedelta(days=lead)
            start = datetime.fromisoformat(f"{day}T06:00:00+00:00")
            key = (day, lead, issue["slot_start"])
            if issued >= start or key in seen:
                raise ValueError("late or duplicate issue for target")
            seen.add(key)
            f = {k: v[i] for k, v in weather.items() if k in ("condition", "snow_share", "wind_max_kmh")}
            yield day, lead, {"condition": None, **f, "chance_pct": row[4],
                              "weather_captured": "condition" in weather}


def read_truth(path):
    result = {}
    with path.open() as src:
        for row in csv.DictReader(src):
            day = date.fromisoformat(row["date"])
            if day in result:
                raise ValueError("duplicate day: provide one place and reference per file")
            result[day] = truth(row)
    return result


def score_ledger(path, observations, slot):
    obs = read_truth(observations)
    groups = defaultdict(list)
    normals = {}
    for day, lead, fc in ledger(path, slot):
        # Historical reference must predate the issue, even for old archives.
        issue_day = day - timedelta(days=lead)
        key = issue_day.year, day.month
        if key not in normals:
            baseline = [v for d, v in obs.items() if d.year in CLIMO_YEARS and d.month == day.month
                        and d.year < issue_day.year]
            normals[key] = climatology(baseline, MIN_CLIMO)
        groups[lead].append((fc, obs.get(day, truth({})), normals[key]))
    return {lead: summary(cases) for lead, cases in sorted(groups.items())}


def pilot():
    with (HERE / "pilot_hours.csv").open() as src:
        data = defaultdict(dict)
        for row in csv.DictReader(src):
            day, model, stamp = date.fromisoformat(row["target"]), row["model"], row["time"]
            if day not in PILOT_DAYS or model not in PILOT_MODELS or stamp in data[day, model]:
                raise ValueError("unexpected or duplicate pilot input")
            data[day, model][stamp] = row
    with (HERE / "pilot_rdpa.csv").open() as src:
        obs = {}
        for row in csv.DictReader(src):
            day = date.fromisoformat(row["start_date"])
            if day in obs or row["end_utc"] != f"{day + timedelta(days=1)}T06:00:00Z":
                raise ValueError("duplicate or misaligned RDPA reference")
            obs[day] = truth(row)
    cases, detail = [], []
    model_cases = defaultdict(list)
    for day in PILOT_DAYS:
        sources, totals = {}, {}
        start = datetime.combine(day, datetime.min.time()) + timedelta(hours=6)
        keys = [(start + timedelta(hours=h)).isoformat(timespec="minutes") for h in range(24)]
        for model in PILOT_MODELS:
            rows = data[day, model]
            if set(keys) != rows.keys():
                raise ValueError("incomplete pilot time axis")
            fields = {}
            for dest, col, upper in (("precip", "precip_mm", None), ("snowfall", "snow_cm", None),
                                     ("cloud", "cloud_pct", 100)):
                fields[dest] = {k: number(rows[k][col], upper) for k in keys if rows[k][col] != ""}
            sources[model] = fields
            if len(fields["precip"]) >= MIN_HOURS:
                totals[model] = sum(fields["precip"].values())
        pct = round(100 * mean(v >= hourly.WET_DAY_MM for v in totals.values())) if totals else None
        dc = hourly.day_condition(sources, day, pct, None, None)
        f = dict(condition=dc["class"], chance_pct=pct, snow_share=dc["snow_share"])
        normal = climatology([obs[d.replace(year=y)] for d in PILOT_DAYS if d.month == day.month
                              for y in PILOT_HISTORY], 1)
        cases.append((f, obs[day], normal))
        for model, amount in totals.items():
            vote = 100 if amount >= hourly.WET_DAY_MM else 0
            single = hourly.day_condition({model: sources[model]}, day, vote, None, None)
            model_cases[model].append((dict(condition=single["class"], chance_pct=vote,
                                            snow_share=single["snow_share"]), obs[day], normal))
        detail.append(dict(date=str(day), models=len(totals), **f, rdpa_wet=obs[day]["wet"],
                           prior_wet_frequency=normal["wet"], prior_days=normal["n_wet"]))
    return {"status": "preliminary, RDPA grid proxy, fixed runs at old Terrace point",
            "point": PILOT_POINT, "word_counts": dict(Counter(r["condition"] for r in detail)),
            "always_dry_correct": sum(not r["rdpa_wet"] for r in detail),
            "cases": detail, "scores": summary(cases),
            "by_model": {m: summary(rows) for m, rows in model_cases.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("pilot")
    normalize = sub.add_parser("hourly-truth")
    normalize.add_argument("hours", type=Path)
    issued = sub.add_parser("ledger")
    issued.add_argument("ledger", type=Path)
    issued.add_argument("observations", type=Path)
    issued.add_argument("--slot", choices=["morning", "evening"], required=True)
    args = parser.parse_args()
    if args.mode == "hourly-truth":
        columns = ("date", "precip_mm", "known_rain_mm", "known_snow_we_mm", "phase_excluded",
                   "cloud_lo_pct", "cloud_hi_pct", "wind_max_kmh")
        writer = csv.DictWriter(sys.stdout, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(daily_truth(args.hours))
    else:
        result = pilot() if args.mode == "pilot" else score_ledger(args.ledger, args.observations, args.slot)
        print(json.dumps(result, indent=2, allow_nan=False))
