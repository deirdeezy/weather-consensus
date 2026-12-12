"""Registered light snow replay (docs/ALGORITHM.md). Only --fetch uses the network.

API references used by snow_depth, sky_nightly and swob_archive:
https://open-meteo.com/en/docs/previous-runs-api
https://api.weather.gc.ca/collections/{climate-stations,climate-hourly,swob-realtime}
"""
import argparse
import datetime as dt
import json
import re
from urllib.parse import urlencode

import pandas as pd

import snow_phase as sp
from snow_phase import sd
from wxc import eccc, nowcast, obs, openmeteo as om, phase, swob_archive as sa

CACHE = sd.CACHE.parent / "now_snow"
OUT = sd.OUT.parent / "now_snow"
STORE = sd.ROOT / "data/store"
PRIMARY = "Terrace A"
OTHERS = ("Prince Rupert A", "Smithers A")
PCP = "precipitation_previous_day1"
GAUGE = "pcpn_amt_pst1hr"
PAGE = 5000


def stations(meta):
    result = {PRIMARY: sd.TERRACE_A}
    for name in OTHERS:
        # The current Prince Rupert airport series lacks the old A suffix.
        aliases = {"PRINCE RUPERT A", "PRINCE RUPERT"} if name == "Prince Rupert A" else {name.upper()}
        candidates = [cid for cid, p in meta.items()
                      if p["STATION_NAME"].upper() in aliases
                      and p.get("HAS_HOURLY_DATA") == "Y"
                      and (p.get("HLY_LAST_DATE") or "") >= "2025-11-01"
                      and (p["STATION_NAME"].upper() == name.upper()
                           or str(p.get("STATION_TYPE")).startswith("Aviation"))]
        if candidates:
            result[name] = max(candidates, key=lambda cid: (
                meta[cid]["STATION_NAME"].upper() == name.upper(), meta[cid]["HLY_LAST_DATE"]))
    return result


def pages(collection, **params):
    offset = 0
    while True:
        query = urlencode(dict(params, f="json", limit=PAGE, offset=offset, skipGeometry="true"))
        data = sd.eccc_get(f"{sd.ECCC}/{collection}/items?{query}")
        features = data["features"]
        for feature in features:
            yield feature["properties"]
        offset += len(features)
        total = data.get("numberMatched")
        if isinstance(total, int):
            if offset >= total:
                return
        elif len(features) < PAGE and not any(x.get("rel") == "next" for x in data.get("links", [])):
            return
        if not features:
            raise ValueError(f"Incomplete {collection} response at offset {offset}")


def climate(cid, start, end):
    # GeoMet may filter on local dates. Pad the query and trim by UTC_DATE.
    span = f"{start - sp.DAY}T00:00:00Z/{end + sp.DAY}T23:59:59Z"
    rows = pages("climate-hourly", CLIMATE_IDENTIFIER=cid, datetime=span, sortby="LOCAL_DATE",
                 properties="UTC_DATE,LOCAL_DATE,TEMP,RELATIVE_HUMIDITY,WEATHER_ENG_DESC")
    return [p for p in rows if start <= dt.date.fromisoformat(p["UTC_DATE"][:10]) <= end]


def recent_swob(start, end):
    fields = [sa.TIME_KEY, "_is-minutely_obs-value", "clim_id-value", GAUGE, GAUGE + "-data_flag-value"]
    rows = pages("swob-realtime", **{"clim_id-value": sd.TERRACE_A},
                 datetime=f"{start:%Y-%m-%dT%H:%M:%SZ}/{end:%Y-%m-%dT%H:%M:%SZ}",
                 sortby=sa.TIME_KEY, properties=",".join(fields))
    return [p for p in rows if p["_is-minutely_obs-value"] is False
            and str(p["clim_id-value"]) == sd.TERRACE_A]


def forecast_path(name, winter, model):
    return CACHE / "om" / name.replace(" ", "_") / f"{winter}_{model}.json"


def fetch():
    todo = [(name, w, m, a, b) for name in OTHERS for w, (a, b) in sd.WINTERS.items()
            for m in sd.POOL if not forecast_path(name, w, m).exists()]
    cost = sum(sd.weighted_cost(1, a, b) for *_, a, b in todo)
    print(f"Open-Meteo estimate: {len(todo)} requests, {cost:.2f} weighted.", flush=True)

    def discover():
        catalog = sd.bc_stations()
        return {name: catalog[cid] for name, cid in stations(catalog).items()}

    sites = sd.cached(CACHE / "stations.json", discover)
    meta = {p["CLIMATE_IDENTIFIER"]: p for p in sites.values()}
    ids = {name: p["CLIMATE_IDENTIFIER"] for name, p in sites.items()}
    for name, cid in ids.items():
        print(name, cid, meta[cid]["STATION_NAME"], flush=True)
        for w, (a, b) in sd.WINTERS.items():
            sd.cached(CACHE / f"{cid}_{w}.json", lambda: climate(cid, a, b))
    recent = []
    for name, w, m, a, b in todo:
        if name not in ids:
            continue
        url = om.previous_runs_url(*sd.point_of(ids[name], meta), sd.DOCS_IDS.get(m, m),
                                   str(a), str(b), leads=(1,), variables=("precipitation",))
        sd.throttle(recent, sd.weighted_cost(1, a, b))
        data = om.get_json(url)
        h = data["hourly"]
        expected = pd.date_range(a, b + sp.DAY, freq="h", inclusive="left")
        if not pd.to_datetime(h["time"]).equals(expected) or len(h[PCP]) != len(expected):
            raise ValueError(f"Incomplete forecast for {name} {w} {m}")
        path = forecast_path(name, w, m)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    print(om.usage_summary())
    end = dt.datetime.now(dt.UTC).replace(minute=0, second=0, microsecond=0)
    start = end - 30 * sp.DAY
    first = min([start.date()] + [dt.date.fromisoformat(t[:10]) for t in nowcast.truth(STORE, "kitimat").index])
    sd.cached(CACHE / "recent.json", lambda: climate(sd.TERRACE_A, first, end.date()))
    sd.cached(CACHE / "swob.json", lambda: recent_swob(start, end))
    print(f"ECCC requests: {sd.eccc_requests[0]}")


def description(term):
    if pd.isna(term) or term.strip().upper() in ("", "NA"):
        return None
    term = term.lower()
    if re.search(r"\b(rain|drizzle)\b", term):
        return "precip"
    if re.search(r"\b(snow|flurries|ice pellets)\b", term):
        return "snow"
    return "precip" if re.search(r"\b(hail|freezing)\b", term) else "dry"


def station_frame(path):
    frame = pd.DataFrame(json.loads(path.read_text()),
                         columns=["UTC_DATE", "TEMP", "RELATIVE_HUMIDITY", "WEATHER_ENG_DESC"])
    frame.index = pd.to_datetime(frame.pop("UTC_DATE"), utc=True)
    for key in ("TEMP", "RELATIVE_HUMIDITY"):
        frame[key] = pd.to_numeric(frame[key], errors="coerce")
    frame["truth"] = frame.WEATHER_ENG_DESC.map(description)
    return frame


def precipitation(name, winter):
    series = {}
    for model in sd.POOL:
        if name == PRIMARY:
            parts = sp.existing(sd.TERRACE_A, winter, model)
            supplement = sp.Request(sd.TERRACE_A, winter, model, *sd.WINTERS[winter], ("precipitation",))
            if supplement.path.exists():
                parts.append(json.loads(supplement.path.read_text())["hourly"])
            if not any(PCP in h for h in parts) and sd.model_span(model, sd.WINTERS[winter]):
                raise FileNotFoundError(sd.prev_path(sd.TERRACE_A, winter, model))
        else:
            parts = [json.loads(forecast_path(name, winter, model).read_text())["hourly"]]
        for h in parts:
            if PCP in h:
                values = pd.Series(h[PCP], index=pd.to_datetime(h["time"], utc=True), dtype=float)
                series[model] = series[model].combine_first(values) if model in series else values
    return pd.DataFrame(series)


def fires(rows, chance, rh):
    return rows.chance.ge(chance) & rows.RELATIVE_HUMIDITY.ge(rh)


def detector(station, mm):
    rows = station.copy()
    mm = mm.reindex(rows.index)
    rows["models"] = mm.count(axis=1)
    rows["wet_models"] = mm.ge(nowcast.WET_MM).sum(axis=1)
    rows["chance"] = (rows.wet_models / rows.models * 100).round()
    rows["fires"] = fires(rows, 70, 95)
    rows["wet_bulb_c"] = phase.wet_bulb(rows.TEMP, rows.RELATIVE_HUMIDITY)
    share = rows.wet_bulb_c.map(phase.hour_share)
    rows["phase"] = share.map({1.: "snow", .5: "mixed", 0.: "rain"}).where(rows.fires)
    return rows


def passes(rows):
    dry = rows.loc[rows.truth == "dry", "fires"]
    snow = rows.loc[rows.truth == "snow", "fires"]
    return dry.mean() <= .10, snow.mean() >= .40


def verdict(rows):
    return (*passes(rows), all(all(passes(rows[rows.winter == w])) for w in sd.WINTERS))


def rate(values):
    return f"{values.sum()}/{len(values)} ({values.mean():.2%})" if len(values) else "n/a (0/0)"


def periods(rows):
    yield "Pooled", rows
    for w in sd.WINTERS:
        yield w, rows[rows.winter == w]


def measures(rows, chance=70, rh=95):
    fire = fires(rows, chance, rh)
    snow = rows.truth == "snow"
    share = rows.loc[snow & fire, "wet_bulb_c"].map(phase.hour_share)
    return " | ".join(map(rate, (fire[snow], fire[rows.truth.isin(["snow", "precip"])],
                                 fire[rows.truth == "dry"], share.eq(1), share.isin([1, .5]))))


def tables(rows):
    lines = ["", "| Winter | Snow | All precip | Dry | NA or missing | No chance | No RH |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for label, r in periods(rows):
        t = r.truth
        lines.append(f"| {label} | {t.eq('snow').sum()} | {t.isin(['snow', 'precip']).sum()} | "
                     f"{t.eq('dry').sum()} | {t.isna().sum()} | {r.chance.isna().sum()} | "
                     f"{r.RELATIVE_HUMIDITY.isna().sum()} |")
    header = "Snow hit | Precip hit | False alarm | Snow phase | Snow or mixed |"
    lines += ["", "| Winter | " + header, "|---|---:|---:|---:|---:|---:|"]
    for label, r in periods(rows):
        lines.append(f"| {label} | {measures(r)} |")
    lines += ["", "### Cutoff grid (report only)", "", "| Winter | Chance | RH | " + header,
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for label, r in periods(rows):
        for chance in (50, 70, 90):
            for rh in (90, 95, 98):
                lines.append(f"| {label} | {chance}% | {rh}% | {measures(r, chance, rh)} |")
    return lines


def gauge_section():
    lines = ["", "## Gauge misses (report only)", ""]
    recent = CACHE / "recent.json"
    if not recent.exists():
        return lines + ["not available"]
    truth = station_frame(recent).truth
    kitimat = nowcast.truth(STORE, "kitimat").precip  # expands the monthly SWOB archive
    kitimat.index = pd.to_datetime(kitimat.index, utc=True)
    path = CACHE / "swob.json"
    terrace = {}
    if path.exists():
        for p in json.loads(path.read_text()):
            if p.get(GAUGE + "-data_flag-value") in (None, 1):
                terrace[pd.Timestamp(p[sa.TIME_KEY], tz="UTC")] = p.get(GAUGE)
    for name, gauge in [(PRIMARY, pd.Series(terrace, dtype=float)), ("Kitimat", kitimat)]:
        amounts = gauge.reindex(truth[truth == "snow"].index).dropna()
        if amounts.empty:
            lines.append(f"- {name} gauge compared with Terrace A snow hours: not available")
        else:
            lines.append(f"- {name} gauge below 0.1 mm (0.004 in) during Terrace A snow hours, "
                         f"{amounts.index.min()} to {amounts.index.max()}: "
                         f"{rate(amounts.lt(obs.FALLING_GAUGE_MM))}")
    return lines


READINGS = """
## Readings

- November through March in UTC. Each description matches the forecast hour ending at that UTC time.
  Previous Runs day 1 is the archived 24-hour proxy. It cannot identify the newest run at least one hour old.
- Chance is the rounded percent of available models at or above 0.2 mm (0.008 in). Missing chance or RH
  cannot fire D. All hours with descriptions stay in the denominators. Missing hours count with NA.
- Snow is a subset of precipitation. Rain or drizzle excludes snow. Phase rates use all detected snow
  hours, including those without temperature as unclassified. Wet-bulb at or below 0.5 C (32.9 F)
  means snow, at or above 1.5 C (34.7 F) rain, otherwise mixed.
- A comparison station needs at least one usable description in each winter. No minimum coverage was specified.
  Undefined primary rates cannot pass. Only Terrace A at 70% chance and 95% RH determines the verdict.
- The gauge comparison uses hourly totals with absent or 1 data flags, a proxy for the live ten-minute rule.
  Only matching times with a gauge value count. All snow descriptions qualify because intensity is unspecified.
  Terrace A snow is a regional comparison for Kitimat and cannot establish snowfall there.
"""


def run():
    manifest = CACHE / "stations.json"
    if not manifest.exists():
        raise SystemExit("Missing station cache. Run with --fetch first.")
    sites = json.loads(manifest.read_text())
    if sites[PRIMARY]["CLIMATE_IDENTIFIER"] != sd.TERRACE_A:
        raise ValueError("Expected Terrace A 1068134")
    frames, lines = [], []
    for name in (PRIMARY, *OTHERS):
        if name not in sites:
            lines += ["", f"## {name} (report only)", "", "Station not available"]
            continue
        cid = sites[name]["CLIMATE_IDENTIFIER"]
        role = "primary" if name == PRIMARY else "report only"
        lines += ["", f"## {name} ({role})", "", f"ECCC {sites[name]['STATION_NAME']} ({cid})"]
        winters = {}
        for w, (a, b) in sd.WINTERS.items():
            hours = pd.date_range(a, b + sp.DAY, freq="h", inclusive="left", tz="UTC")
            winters[w] = station_frame(CACHE / f"{cid}_{w}.json").reindex(hours)
        if name != PRIMARY and any(r.truth.isna().all() for r in winters.values()):
            lines += ["", "No usable descriptions in one or both winters. " +
                      ", ".join(f"{w} valid hours {r.truth.count()}" for w, r in winters.items())]
            continue
        rows = pd.concat([detector(r, precipitation(name, w)).assign(station=name, climate_id=cid, winter=w)
                          for w, r in winters.items()])
        frames.append(rows)
        lines += tables(rows)
    checks = verdict(frames[0])
    labels = ["(a) Pooled false alarm at most 10%", "(b) Pooled snow hit at least 40%",
              "(c) Both limits met in each winter"]
    heading = ["# Light snow now", "", "PASS" if all(checks) else "FAIL", ""]
    heading += [f"- {label}: {'PASS' if ok else 'FAIL'}" for label, ok in zip(labels, checks)]
    lines = heading + lines + gauge_section() + [READINGS, om.CREDIT + ". " + eccc.CREDIT]
    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat(frames).to_csv(OUT / "per_hour.csv", index_label="UTC_DATE")
    (OUT / "results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(heading))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="cache missing inputs only")
    if parser.parse_args().fetch:
        fetch()
    else:
        run()
