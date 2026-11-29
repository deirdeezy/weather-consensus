"""Recover or fingerprint the inputs to the original Kitimat Tested card. Default is offline."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import eccc, openmeteo

START = dt.date(2025, 11, 1)
END = dt.date(2026, 10, 31)
DAY = dt.timedelta(days=1)
HOUR = dt.timedelta(hours=1)
DAYS = [START + i * DAY for i in range((END - START).days + 1)]
HOURS = [(dt.datetime.combine(START, dt.time()) + i * HOUR).isoformat(timespec="minutes")
         for i in range(len(DAYS) * 24)]
FIELDS = [f"{variable}_previous_day{lead}" for variable in ("temperature_2m", "precipitation")
          for lead in range(1, 8)]
STATION = "1064324"


def checksum(data):
    payload = json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def value(x):
    if x is None:
        return None
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError(f"unexpected numeric value: {x!r}")
    return float(x)


def download(url, cache, label):
    """Retain both network failures and successful provider charge headers, without implicit retries."""
    receipt = {"input": label, "url": url, "started_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "weather-consensus annual pilot verification",
                                                       "Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=240) as response:
            receipt["http"] = response.status
            receipt["rate_limit_cost"] = response.headers.get("X-RateLimit-Cost")
            return json.load(response)
    except Exception as error:
        receipt["error"] = str(error)
        headers = getattr(error, "headers", None)
        if headers is not None:
            receipt["http"] = error.code
            receipt["rate_limit_cost"] = headers.get("X-RateLimit-Cost")
        raise
    finally:
        with (cache / "annual_fetch_log.jsonl").open("a") as log:
            print(json.dumps(receipt), file=log)


def fetch_model(model, place, cache):
    # Use the exact legacy model IDs recorded in this pilot. Split AIFS to avoid long response times.
    spans = (92, 92, 92, 30, 30, 29) if model == "ecmwf_aifs025_single" else (len(DAYS),)
    combined = None
    offset = 0
    for span in spans:
        first, last = DAYS[offset], DAYS[offset + span - 1]
        url = openmeteo.previous_runs_url(place["lat"], place["lon"], place["elevation_m"], model,
                                          first.isoformat(), last.isoformat())
        segment = cache / "annual_segments" / f"{model}_{first}_{last}.json"
        cached = span < len(DAYS) and segment.is_file()
        part = json.loads(segment.read_text()) if cached else download(url, cache, model)
        expected = HOURS[offset * 24:(offset + span) * 24]
        offset += span
        if part.get("utc_offset_seconds") != 0 or part["hourly"]["time"] != expected:
            raise ValueError(f"invalid UTC interval for {model} from {first} through {last}")
        for key in FIELDS:
            if len(part["hourly"][key]) != len(expected):
                raise ValueError(f"incomplete {key} for {model}")
        if not cached and span < len(DAYS):
            save(segment, part)
        if combined is None:
            combined = part
        else:
            if combined["hourly_units"] != part["hourly_units"]:
                raise ValueError(f"inconsistent forecast units for {model}")
            for name in ["time", *FIELDS]:
                combined["hourly"][name].extend(part["hourly"][name])
    return combined


def fingerprint_model(doc):
    hourly = doc["hourly"]
    if doc.get("utc_offset_seconds") != 0 or hourly["time"] != HOURS:
        raise ValueError("expected the full annual sequence of UTC hours")
    content = {"time": HOURS}
    for key in FIELDS:
        unit = "°C" if key.startswith("temperature") else "mm"
        if doc["hourly_units"][key] != unit or len(hourly[key]) != len(HOURS):
            raise ValueError(f"invalid unit or length for {key}")
        content[key] = [value(x) for x in hourly[key]]
    return checksum(content)


def fingerprint_daily(payload):
    rows = []
    for feature in payload["features"]:
        if feature["id"].split(".")[0] != STATION:
            raise ValueError("unexpected station in daily observations")
        properties = feature["properties"]
        date = properties["LOCAL_DATE"][:10]
        rows.append([date, *[value(properties[k]) for k in ("MAX_TEMPERATURE", "MIN_TEMPERATURE",
                                                             "TOTAL_PRECIPITATION")]])
    rows.sort(key=lambda row: row[0])
    if [r[0] for r in rows] != [day.isoformat() for day in DAYS]:
        raise ValueError("missing or duplicated daily station dates")
    return checksum(rows)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".part")
    temporary.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
    temporary.replace(path)


def compare_cards(actual_path, original_path):
    actual = actual_path.read_bytes()
    original = original_path.read_bytes()
    card = json.loads(actual)
    first = card["leads"][0]
    matches = [s["consensus"] < s["miss"] for lead in card["leads"] for var in ("high", "low")
               for s in lead[var]["sources"]]
    return {"byte_identical": original == actual,
            "actual_sha256": hashlib.sha256(actual).hexdigest(),
            "original_sha256": hashlib.sha256(original).hexdigest(),
            "start": card["scored_from"], "end": card["scored_to"], "warmup": card["warmup_from"],
            "day_one_high_dates": first["high"]["days"], "day_one_high_c": first["high"]["consensus"],
            "day_one_low_c": first["low"]["consensus"], "day_one_rain_brier": first["rain"]["brier_chance"],
            "temperature_wins": sum(matches), "temperature_comparisons": len(matches)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--fetch", action="store_true", help="download missing inputs sequentially")
    parser.add_argument("--compare-cards", type=Path, nargs=2, metavar=("GENERATED", "REFERENCE"),
                        help="compare a regenerated card to a pristine copy from the baseline revision")
    args = parser.parse_args()
    cache = args.cache
    places = json.loads((ROOT / "config/places.json").read_text())["places"]
    place = next(p for p in places if p["id"] == "kitimat")
    pool = json.loads((ROOT / "config/sources.json").read_text())["deterministic_pool"]
    result = {"start": str(START), "end": str(END), "utc_hours": len(HOURS), "days": len(DAYS), "models": {}}
    if args.fetch:
        cache.mkdir(parents=True, exist_ok=True)
    for model in pool:
        path = cache / "prev" / (model + ".json")
        if args.fetch and not path.exists():
            data = fetch_model(model, place, cache)
            result["models"][model] = fingerprint_model(data)
            save(path, data)
        else:
            result["models"][model] = fingerprint_model(json.loads(path.read_text()))
    path = cache / f"daily_{STATION}.json"
    if args.fetch and not path.exists():
        data = download(eccc.daily_url(STATION, str(START), str(END)), cache, "ECCC daily")
        result["station_hash"] = fingerprint_daily(data)
        save(path, data)
    else:
        result["station_hash"] = fingerprint_daily(json.loads(path.read_text()))
    if args.compare_cards:
        result["card"] = compare_cards(*args.compare_cards)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
