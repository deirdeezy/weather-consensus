"""Public marine products. Each section keeps its own source clock."""
from datetime import datetime, timezone
import math
from statistics import mean

AREA = {
    "id": "douglas-channel", "name": "Douglas Channel", "site": "m0000152",
    "buoy": "46181", "tide_station": "09140", "lat": 53.83, "lon": -128.83,
}
ECCC = "https://weather.gc.ca/marine/forecast_e.html?mapID=01&siteID=03700"
MSC = "https://eccc-msc.github.io/open-data/licence/readme_en/"
CHS = "https://tides.gc.ca/en/stations/09140"
DFO = "https://www.pac.dfo-mpo.gc.ca/fm-gp/rec/tidal-maree/a-s6-eng.html"
NOTICES = "https://www-ops2.pac.dfo-mpo.gc.ca/fns-sap/index-eng.cfm"
STUDY = "https://doi.org/10.1186/s40462-017-0094-0"
NOAA = "https://www.fisheries.noaa.gov/marine-mammal-protection/ca-or-wa-salmon-troll-fishery-mmpa-list-fisheries"
CREDITS = [
    ("Data Source: Environment and Climate Change Canada", ECCC, MSC),
    ("Nanakwa Shoal observations by ECCC via NOAA NDBC", "https://www.ndbc.noaa.gov/station_page.php?station=46181", MSC),
    ("Weather data by Open-Meteo.com · ECCC models, averaged by Cedar Sky", "https://open-meteo.com/en/docs/gem-api", "https://creativecommons.org/licenses/by/4.0/"),
    ("Movement Ecology · Pacific salmon depth data, converted to feet", STUDY, "https://creativecommons.org/publicdomain/zero/1.0/"),
    ("NOAA Fisheries · Pacific salmon trolling", NOAA, "https://www.fisheries.noaa.gov/national/about-us/website-policies-and-disclaimers"),
    ("NOAA Fisheries · Chinook species guide", "https://www.fisheries.noaa.gov/species/chinook-salmon/science", "https://www.fisheries.noaa.gov/national/about-us/website-policies-and-disclaimers"),
    ("NOAA Fisheries · coho species guide", "https://www.fisheries.noaa.gov/species/coho-salmon/science", "https://www.fisheries.noaa.gov/national/about-us/website-policies-and-disclaimers"),
    ("CHS · official station predictions (link only)", CHS, "https://www.tides.gc.ca/en/licence-agreement"),
    ("DFO · North and Central Coast recreational catch · Contains information licensed under the Open Government Licence – Canada", "https://open.canada.ca/data/en/dataset/477bf268-1984-49d4-9747-594116f7de0b", "https://open.canada.ca/en/open-government-licence-canada"),
    ("DFO · Area 6 rules and subareas (link only)", DFO, None),
    ("NOAA · daylight calculation", "https://gml.noaa.gov/grad/solcalc/solareqns.PDF", None),
    ("NASA · lunar phase names", "https://science.nasa.gov/moon/moon-phases/", None),
    ("DFO · Fishery Notices (link only)", NOTICES, None),
]
MODELS = {"gem_hrdps_continental": "cmc_gem_hrdps", "gem_regional": "cmc_gem_rdps_10km"}
FIELDS = {"wind_speed_10m": "wind", "wind_direction_10m": "direction", "wind_gusts_10m": "gust",
          "precipitation": "rain", "visibility": "visibility"}
UNITS = ["km/h", "°", "km/h", "mm", "m"]


def epoch(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing offset")
    return int(stamp.timestamp())


def number(value, minimum=0, maximum=1e5):
    return value if type(value) in (int, float) and math.isfinite(value) and minimum <= value <= maximum else None


def english(obj):
    value = obj.get("en") if isinstance(obj, dict) else None
    return value if isinstance(value, str) and value.strip() else None


# Words shown after a warning's place when ECCC's list was damaged.
NO_STATUS = "Status not given"
UNCONFIRMED = " (not confirmed at the latest check)"
DAMAGED = (ValueError, TypeError, KeyError, AttributeError)


def forecast_products(block, kind, area):
    products = []
    for place in block.get("locations", []):
        conditions = place.get("weatherCondition", {})
        lines = [english(conditions.get(field)) for field in
                 ("periodOfCoverage", "wind", "weatherVisibility", "airTemperature", "freezingSpray", "textSummary")]
        lines += [english(place.get("statusStatement"))]
        for day in conditions.get("forecastPeriods", []):
            lines.append(" ".join(filter(None, (english(day.get("name")), english(day.get("value"))))))
        lines = list(filter(None, lines))
        if lines:
            products.append({"kind": kind, "location": english(place.get("name")) or area["name"],
                             "issued": epoch(block["issuedDatetimeUTC"]), "lines": lines})
    return products


def warning_events(warnings, area):
    """Every warning that can be read, and whether the whole list could be."""
    locations = warnings.get("locations") if isinstance(warnings, dict) else None
    if not isinstance(locations, list):
        return [], False
    events, complete = [], True
    for place in locations:
        items = place.get("events") if isinstance(place, dict) else None
        if not isinstance(items, list) or not items:
            complete = False
            continue
        for event in items:
            name, status = (english(event.get(k)) for k in ("name", "status")) if isinstance(event, dict) else (None, None)
            if not name or not status:
                complete = False
            if name:
                events.append({"location": english(place.get("name")) or area["name"], "name": name,
                               "status": status or NO_STATUS})
    return events, complete


def warning_key(event):
    return event["location"], event["name"]


def is_ended(event):
    return event["status"].upper().startswith("ENDED")


def is_carried(event):
    return event["status"].endswith(UNCONFIRMED)


def covers(value, other):
    """True when `value`, a copy of the same bulletin as `other`, accounts for every warning active in `other`: it
    lists it as active, or says it ended and is the newer copy (or `other` had only carried it along)."""
    active = {warning_key(e) for e in value["events"] if not is_ended(e)}
    ended = {warning_key(e) for e in value["events"]} - active
    return all(is_ended(e) or warning_key(e) in active or
               warning_key(e) in ended and (is_carried(e) or value["updated"] > other["updated"])
               for e in other["events"])


def combine(readings, old):
    """One bulletin from an hour's readings when none gave a whole warning list that can be trusted. The newest word
    on each warning wins, and at the same moment "in effect" beats "ended". Warnings the newest reading does not
    repeat stay, marked as not confirmed, unless ended."""
    ordered = sorted(([old] if old else []) + readings, key=lambda r: r["updated"])
    newest = [r for r in ordered if r is not old][-1]
    known = {}
    for reading in ordered:
        for event in sorted(reading["events"], key=lambda e: not is_ended(e)):  # an active entry beats its duplicate
            before, source = known.get(warning_key(event), (None, None))
            if before and (is_carried(event) or is_ended(event) and not is_ended(before) and not is_carried(before)
                           and source["updated"] == reading["updated"]):
                continue
            known[warning_key(event)] = event, reading
    events = []
    for event, reading in known.values():
        if reading is newest:
            events.append(event)
        elif not is_ended(event):
            events.append({**event, "status": event["status"].removesuffix(UNCONFIRMED) + UNCONFIRMED})
    return {**newest, "updated": ordered[-1]["updated"], "complete": False, "events": events}


def parse_official(feature, area, now, old=None):
    """One reading of the bulletin: only the warnings it gives itself, and `complete` when that is the whole list.
    A forecast product that cannot be read comes from `old`, an earlier reading, with its own issue time."""
    p = feature["properties"]
    if feature["id"] != area["site"] or english(p["area"]["value"]) != area["name"]:
        raise ValueError("Unexpected marine area")
    updated = epoch(p["lastUpdated"])
    old = old or {}
    products, readable = [], False
    for kind in ("regularForecast", "extendedForecast", "waveForecast"):
        try:
            found = forecast_products(p.get(kind) or {}, kind, area)
            damaged = kind == "regularForecast" and not found  # ECCC always issues this one
        except DAMAGED:
            found, damaged = [], True
        readable = readable or bool(found)
        products += [q for q in old.get("products", []) if q["kind"] == kind] if damaged else found
    events, complete = warning_events(p.get("warnings"), area)
    if not events and not readable:
        complete = False  # nothing in it could be read: never an all-clear
    return {"site": area["site"], "updated": updated, "checked": now, "complete": complete,
            "products": products, "events": events}


def parse_buoy(raw, station):
    headers, units, first, *_ = raw.splitlines()
    keys = headers.split()
    row = dict(zip(keys, first.split(), strict=True))
    scale = dict(zip(keys, units.split(), strict=True))
    if [scale[k] for k in ("WTMP", "WVHT", "WSPD", "GST", "WDIR")] != ["degC", "m", "m/s", "m/s", "degT"]:
        raise ValueError("Unexpected buoy units")
    date = datetime(*(int(row[k]) for k in ("#YY", "MM", "DD", "hh", "mm")), tzinfo=timezone.utc)

    def reading(key, low=0, high=500):
        return None if row[key] == "MM" else number(float(row[key]), low, high)

    return {"station": station, "observed": int(date.timestamp()), "water": reading("WTMP", -5, 45),
            "waves": reading("WVHT"), "windMS": reading("WSPD"), "gustMS": reading("GST"),
            "direction": reading("WDIR", 0, 360)}


def model_grid(payload, model, run, area):
    lat, lon = payload["latitude"], payload["longitude"]
    # Local tangent-plane distance only for rejecting displaced grid cells.
    distance = 111.2 * math.hypot(lat - area["lat"], (lon - area["lon"]) * math.cos(math.radians(area["lat"])))
    if not math.isfinite(distance) or distance > 20:
        raise ValueError("Grid outside planning area")
    units = payload["hourly_units"]
    if units["time"] != "unixtime":
        raise ValueError("Unexpected grid units")
    hourly = payload["hourly"]
    for key, expected in zip(FIELDS, UNITS):
        if units.get(key) != expected and any(v is not None for v in hourly[key]):
            raise ValueError("Unexpected grid units")
    times = hourly["time"]
    if any(type(t) is not int for t in times) or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("Unexpected grid clock")
    rows = []
    for stamp, *values in zip(hourly["time"], *(hourly[k] for k in FIELDS), strict=True):
        row = {key: number(v, 0, 360 if key == "direction" else 1e5) for key, v in zip(FIELDS.values(), values)}
        if any(v is not None for v in row.values()):
            rows.append({"time": stamp, **row})
    if not rows:
        raise ValueError("Empty grid")
    return {"id": model, "run": run, "lat": lat, "lon": lon, "hours": rows}


def loses_wind(new, old, now):
    """True when a new run has no wind from now on, or is missing wind or gusts for an hour ahead that the saved run has.
    A later run reaches at least as far, so this means it is not all there yet. In the saved history (3 to 24 Dec
    2026) none of 166 new runs did this."""
    def hours(grid, key):
        return {r["time"] for r in grid["hours"] if r[key] is not None and r["time"] + 3600 > now}
    if not hours(new, "wind"):
        return True
    return bool(old) and 0 <= now - old["run"] <= 18 * 3600 and any(
        hours(old, key) - hours(new, key) for key in ("wind", "gust"))


def blend(grids, now):
    active = [g for g in grids if 0 <= now - g["run"] <= 18 * 3600]
    slots = {}
    for g in active:
        for row in g["hours"]:
            if row["time"] <= now < row["time"] + 3600 or now < row["time"] <= now + 72 * 3600:
                slots.setdefault(row["time"], []).append((g["id"], row))
    result = []
    for stamp, pairs in sorted(slots.items()):
        out = {"time": stamp, "models": [model for model, _ in pairs]}
        for key in ("wind", "rain", "visibility"):
            values = [r[key] for _, r in pairs if r[key] is not None]
            out[key] = round(mean(values), 2) if values else None
        if any("wind_model" in r for _, r in pairs):
            raw_winds = [r["wind_model"] if "wind_model" in r else r["wind"] for _, r in pairs]
            raw_winds = [v for v in raw_winds if v is not None]
            out["wind_model"] = round(mean(raw_winds), 2) if raw_winds else None
        # Gusts take the max across models: safer for boaters, as averaging softens the strongest gust.
        gusts = [r["gust"] for _, r in pairs if r["gust"] is not None]
        out["gust"] = round(max(gusts), 2) if gusts else None
        if any("gust_model" in r for _, r in pairs):
            raw_gusts = [r["gust_model"] if "gust_model" in r else r["gust"] for _, r in pairs]
            raw_gusts = [v for v in raw_gusts if v is not None]
            out["gust_model"] = round(max(raw_gusts), 2) if raw_gusts else None
        # Speed-weighted circular mean of meteorological directions from true north.
        vectors = [(r["wind"], math.radians(r["direction"])) for _, r in pairs
                   if r["direction"] is not None and r["wind"] is not None]
        x = sum(v * math.cos(a) for v, a in vectors)
        y = sum(v * math.sin(a) for v, a in vectors)
        out["direction"] = round(math.degrees(math.atan2(y, x))) % 360 if math.hypot(x, y) > 1e-6 else None
        result.append(out)
    return {"grids": [{k: v for k, v in g.items() if k != "hours"} for g in active], "hours": result}
