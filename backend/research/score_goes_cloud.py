"""Score saved forecasts and GOES point observations; output aggregates only."""

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from airport_cloud import reference
from goes_cloud import PLACES, ROOT, schedule, season

sys.path.insert(0, str(ROOT / "backend"))
from wxc import nowcast


def record_time(text):
    t = dt.datetime.fromisoformat(text)
    if t.tzinfo is None:
        raise ValueError("UTC offset missing")
    return t.astimezone(dt.UTC)


def finite(percent):
    return isinstance(percent, (int, float)) and not isinstance(percent, bool) and math.isfinite(percent)


def read_points(cache, planned_only=False, rounded_full=False):
    points = {}
    counts = Counter()
    if cache.is_file():
        with gzip.open(cache, "rt") as stream:
            rows = [json.loads(line) for line in stream]
    else:
        rows = (json.loads(path.read_text()) for path in sorted(cache.glob("*/*.json")))
    for row in rows:
        hour = record_time(row["hour"])
        if planned_only and hour not in schedule(hour.date(), hour.date()):
            continue
        if hour in points:
            raise ValueError("Duplicate point scan")
        points[hour] = {}
        for name, vals in row["pixels"].items():
            cloud = vals["cloud_pct"] if vals["dqf"] == 0 else None
            status = "quality_" + str(vals["dqf"])
            if vals["dqf"] == 0:
                if cloud is not None:
                    status = "strict_valid"
                elif (vals.get("tcf_valid_max") == 65530 and vals.get("tcf_raw") == 65531
                      and vals.get("tcf_fill", 65535) != 65531 and 1 <= vals["tcf_decoded"] <= 1.00001):
                    status = "rounded_full"
                    if rounded_full:
                        cloud = 100.
                else:
                    status = "missing_value"
            counts[f"{season(hour)}/{name}/{status}"] += 1
            points[hour][name] = cloud
    return points, counts


def airport_observations(path):
    if not path:
        return {}
    out = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            hour = record_time(row["valid_utc"])
            if hour != hour.replace(minute=0, second=0, microsecond=0):
                raise ValueError("Airport report times must be normalized to their reporting hour")
            if hour in out:
                raise ValueError("Duplicate airport report hour")
            if row["cloud_pct"].strip():
                pct = float(row["cloud_pct"])
                if not 0 <= pct <= 100:
                    raise ValueError("Invalid sky amount")
                out[hour] = (pct, True)
    return out


def logged_forecasts(directory):
    path = directory / "now_log.jsonl"
    if not path.exists():
        return
    seen = set()
    # Choose the first publication for each issue hour, as the hourly verification does.
    issues = sorted((json.loads(line) for line in path.read_text().splitlines()), key=lambda row: row["issued_at"])
    for issue in issues:
        issued = record_time(issue["issued_at"])
        issue_hour = issued.replace(minute=0, second=0, microsecond=0)
        if issue_hour in seen:
            continue
        seen.add(issue_hour)
        fields = issue["by_source_fields"]
        for forecast in issue["strip"]:
            valid = record_time(forecast["valid"])
            lead = int((valid - issue_hour) / dt.timedelta(hours=1))
            if lead != forecast["h"] or valid <= issued:
                raise ValueError("Invalid shadow lead")
            for name, values in forecast["by_source"].items():
                cloud = dict(zip(fields, values)).get("cloud_pct")
                if finite(cloud):
                    yield valid, lead, name, cloud, None
            # Early strips contain the raw shadow median, before the beta condition was logged.
            yield valid, lead, "logged_" + issue["method"], forecast["cloud"], forecast.get("condition")


def single_forecasts(directory):
    """Fixed 00 UTC vintage from the repository's Single Runs layout (one day per file)."""
    for path in sorted((directory / "single").glob("*/*.json")):
        run = dt.datetime.combine(dt.date.fromisoformat(path.stem), dt.time(), dt.UTC)
        hourly = json.loads(path.read_text()).get("hourly", {})
        for text, cloud in zip(hourly.get("time", []), hourly.get("cloud_cover", [])):
            if finite(cloud):
                valid = dt.datetime.fromisoformat(text).replace(tzinfo=dt.UTC)
                lead = (valid - run) / dt.timedelta(hours=1)
                if lead.is_integer() and 1 <= lead <= 96:
                    yield valid, int(lead), "fixed00_" + path.parent.name, cloud, None


def station_condition(station, cloud):
    if station is None:
        return None
    if station["wet"] is True:
        phase = station["phase"]
        return phase if phase in ("rain", "snow", "mixed") else None
    return nowcast.sky_class(cloud) if station["wet"] is False else None


def pair_metrics(pairs):
    by_class = defaultdict(Counter)
    misses = []
    for observed, forecast in pairs:
        if isinstance(observed, (int, float)):
            misses.append(abs(observed - forecast))
            observed, forecast = nowcast.sky_class(observed), nowcast.sky_class(forecast)
        by_class[observed][forecast] += 1
    right = sum(counts[cls] for cls, counts in by_class.items())
    result = {"n": len(pairs), "right": right, "agreement_pct": round(100 * right / len(pairs), 2),
              "class_counts_observed_by_forecast": dict(by_class)}
    result["majority_class_agreement_pct"] = round(100 * max(sum(v.values()) for v in by_class.values()) / len(pairs), 2)
    if misses:
        result["always_cloudy_agreement_pct"] = round(100 * sum(by_class.get("cloudy", {}).values()) / len(pairs), 2)
        result["mae_percentage_points"] = round(mean(misses), 3)
    return result


def analyze(cache, store, airport=None, iem=None, planned_only=False, rounded_full=False):
    points, quality = read_points(cache, planned_only, rounded_full)
    references = reference(iem) if iem else airport_observations(airport)
    groups = defaultdict(list)
    counts = Counter()
    eligible = Counter()
    site_rows = {}
    matched_targets = defaultdict(set)
    airport_coverage = Counter()
    for valid, obs in points.items():
        label = season(valid)
        for place in PLACES:
            counts[f"{label}/{place}/scans"] += 1
            if obs.get(place) is not None:
                counts[f"{label}/{place}/good"] += 1
        terrace, kitimat = obs.get("terrace"), obs.get("kitimat")
        if valid in references:
            sky = nowcast.sky_class(references[valid][0])
            airport_coverage[f"{label}/{sky}/reported"] += 1
            if terrace is not None:
                airport_coverage[f"{label}/{sky}/scored"] += 1
        if terrace is not None and valid in references:
            amount, unambiguous = references[valid]
            groups[f"airport_agreement/terrace/{label}"].append((amount, terrace))
            if unambiguous:
                groups[f"airport_unambiguous/terrace/{label}"].append((amount, terrace))
        if terrace is not None and kitimat is not None:
            groups[f"spatial_difference/terrace_to_kitimat/{label}"].append((terrace, kitimat))
    for place in PLACES:
        directory = store / place
        # This task only reads station precipitation and wet-bulb estimates at the approved ECCC site.
        truth = nowcast.truth(store, place).to_dict(orient="index") if place == "kitimat" else {}
        models, hours = set(), set()
        n = 0
        for reader in (logged_forecasts, single_forecasts):
            for valid, lead, name, cloud, condition in reader(directory):
                label = season(valid)
                if not finite(cloud) and not condition:
                    continue
                n += 1
                hours.add(valid)
                models.add(name)
                eligible[f"{place}/{label}"] += 1
                tcf = points.get(valid, {}).get(place)
                if tcf is None:
                    continue
                key = f"{place}/{label}/{name}/{lead}h"
                summary_key = f"{place}/{label}/{name}"
                if finite(cloud):
                    groups["model_cloud/" + key].append((tcf, cloud))
                    groups["cloud_all_leads/" + summary_key].append((tcf, cloud))
                    matched_targets["cloud_all_leads/" + summary_key].add(valid)
                obs = station_condition(truth.get(valid.strftime("%Y-%m-%dT%H:%M:%SZ")), tcf)
                if condition and obs:
                    groups["condition/" + key].append((obs, condition))
                    groups["condition_all_leads/" + summary_key].append((obs, condition))
                    matched_targets["condition_all_leads/" + summary_key].add(valid)
        site_rows[place] = {"forecast_rows": n, "distinct_valid_hours": len(hours),
                            "series": sorted(models)}
    matched_reference = [(valid.isoformat(), references[valid]) for valid in sorted(points) if valid in references]
    digest = hashlib.sha256(json.dumps(matched_reference, separators=(",", ":")).encode()).hexdigest()
    return {"coverage": dict(counts), "pixel_status": dict(quality), "satellite_hours": len(points),
            "airport_reference_sha256_on_sample_hours": digest,
            "airport_reported_vs_scored": dict(airport_coverage),
            "airport_hours_supplied": len(references), "forecast_inputs": site_rows,
            "eligible_forecast_rows_by_season": dict(eligible),
            "matched_target_hours": {name: len(hours) for name, hours in sorted(matched_targets.items())},
            "scores": {key: pair_metrics(rows) for key, rows in sorted(groups.items())}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--planned-only", action="store_true", help="Exclude extra dates used to match short forecast logs")
    parser.add_argument("--rounded-full", action="store_true", help="Sensitivity only: treat DQF 0 packed 65531 as overcast when its decoded value rounds to 1")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--iem", type=Path, help="Directory of private IEM CYXT CSV files")
    sources.add_argument("--airport", type=Path, help="Optional private normalized hourly airport CSV")
    args = parser.parse_args()
    print(json.dumps(analyze(args.cache, args.store, args.airport, args.iem, args.planned_only, args.rounded_full), indent=2, sort_keys=True))
