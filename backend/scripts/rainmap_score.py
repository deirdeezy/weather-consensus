"""Offline HRDPA check. Supply --archive DIRECTORY or rebuild with --from-points."""
import argparse
import csv
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/research/rainmap"
STORE = ROOT / "data/store"
PLACES = {p["id"]: p for p in json.loads((ROOT / "config/places.json").read_text())["places"]}
FIELDS = {(0, 1, 8): "mm", (0, 1, 193): "field_0_1_193"}
LIMITS = (.2, 1.0)


def target(end, hours):
    if hours == 24 and end.endswith("T06Z"):
        return datetime.strptime(end, "%Y%m%dT%HZ").date() - timedelta(days=1)


def cells(index, width, height):
    y, x = divmod(index, width)
    return [j * width + i for j in range(y-1, y+2) for i in range(x-1, x+2)
            if 0 <= j < height and 0 <= i < width]


def locate(ec, g):
    import numpy as np

    width, height = (ec.codes_get(g, k) for k in ("Ni", "Nj"))
    if any(ec.codes_get(g, k) for k in ("jPointsAreConsecutive", "alternativeRowScanning")):
        raise ValueError("Unexpected scan mode")
    lat, lon = (np.radians(ec.codes_get_array(g, k)) for k in ("latitudes", "longitudes"))
    coslat = np.cos(lat)
    for place, p in PLACES.items():
        a, b = np.radians([p["lat"], p["lon"]])
        hav = np.sin((lat-a)/2)**2 + coslat*np.cos(a)*np.sin((lon-b)/2)**2
        i = int(hav.argmin())
        yield place, i, cells(i, width, height), np.degrees(lat[i]), (np.degrees(lon[i])+180)%360-180


def extract(archive):
    try:
        import eccodes as ec
    except ImportError as exc:
        raise SystemExit("Reading GRIB requires eccodes in the interpreter. Use --from-points for CSV.") from exc

    grids = {}
    for path in sorted(archive.glob("*/*_MSC_HRDPA_APCP-Accum*h_Sfc_RLatLon0.0225_PT0H.grib2")):
        end, duration = re.match(r"(\d{8}T\d\dZ).*Accum(\d+)h", path.name).groups()
        rows = {}
        seen = set()
        with path.open("rb") as stream:
            while (g := ec.codes_grib_new_from_file(stream)) is not None:
                try:
                    key = tuple(ec.codes_get(g, k) for k in
                                ("discipline", "parameterCategory", "parameterNumber"))
                    field = FIELDS[key]
                    grid = ec.codes_get(g, "md5GridSection")
                    valid = f"{ec.codes_get(g, 'validityDate')}T{ec.codes_get(g, 'validityTime')//100:02}Z"
                    if valid != end or field in seen or (rows and grid != last_grid):
                        raise ValueError(path.name)
                    seen.add(field)
                    last_grid = grid
                    if grid not in grids:
                        grids[grid] = list(locate(ec, g))
                    missing = ec.codes_get(g, "missingValue")
                    values = ec.codes_get_values(g)
                    for place, i, nearby, lat, lon in grids[grid]:
                        row = rows.setdefault(place, dict(place=place, end=end, hours=duration,
                                                         cell=i, lat=lat, lon=lon,
                                                         edge=int(len(nearby) < 9)))
                        row[field] = values[i] if values[i] != missing else ""
                        if field == "mm":
                            valid_cells = [values[j] for j in nearby if values[j] != missing]
                            row.update(min_mm=min(valid_cells, default=""), max_mm=max(valid_cells, default=""))
                finally:
                    ec.codes_release(g)
        if seen != set(FIELDS.values()):
            raise ValueError(path.name)
        yield from rows.values()


def write(name, rows):
    rows = list(rows)
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, sorted(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def metrics(chances, amounts, threshold):
    n = len(chances)
    wet = [v >= threshold for v in amounts]
    result = dict(days=n, wet_days=sum(wet))
    for prefix, probs in (("", chances), ("wet_", [100]*n), ("dry_", [0]*n)):
        called = [p >= 50 for p in probs]
        hits = sum(a and b for a, b in zip(called, wet))
        for key, num, den in (("hit", hits, sum(wet)), ("far", sum(called)-hits, sum(called)),
                              ("brier", sum((p/100-w)**2 for p, w in zip(probs, wet)), n)):
            result[prefix+key] = "too few" if n < 10 else round(num/den, 6) if den else "n/a"
    return result


def gauges(place):
    path = STORE / place / "live_issues.csv"
    obs = {}
    if path.exists():
        with path.open() as f:
            for r in csv.DictReader(f):
                if r["obs_precip"]:
                    day = date.fromisoformat(r["target_date"])
                    value = float(r["obs_precip"])
                    if obs.setdefault(day, value) != value:
                        raise ValueError("Conflicting gauge totals")
    return obs


def supplement(place):
    if place == "terrace":
        path = STORE / place / "history/airport/eccc_daily_1068134.json"
        records = (f["properties"] for f in json.loads(path.read_text())["features"])
        return {date.fromisoformat(r["LOCAL_DATE"][:10]): r["TOTAL_PRECIPITATION"]
                for r in records if r["TOTAL_PRECIPITATION"] is not None}
    station = PLACES[place]["truth"].get("climate_id")
    if not station:
        return {}
    source = next((k for k, p in PLACES.items()
                   if (p.get("obs_station") or {}).get("climate_id") == station), None)
    if not source:
        return {}
    folder = STORE / source / "swob"
    fields = json.loads((folder / "fields.json").read_text())
    hours = {}
    key = "pcpn_amt_pst1hr"
    for path in sorted(folder.glob("hourly-*.jsonl")):
        with path.open() as f:
            for r in map(json.loads, f):
                qa = key + "-qa"
                flag = r["v"].get(qa)
                if qa in fields["sets"][r["c"]] and qa not in r.get("absent", []):
                    flag = fields["const"][qa]
                if flag == 100 and r["v"].get(key) is not None:
                    t = datetime.fromisoformat(r["t"])
                    day = (t - timedelta(hours=7)).date()
                    hours.setdefault(day, {})[t] = r["v"][key]
    return {d: round(sum(h.values()), 6) for d, h in hours.items() if len(h) == 24}


def forecasts(place):
    issues = {i: {} for i in range(1, 8)}
    with (STORE / place / "issue_ledger.jsonl").open() as f:
        for r in map(json.loads, f):
            if r["slot"] != "morning":
                continue
            for lead, _, _, _, chance, *_ in r["days"]:
                if lead in issues and chance is not None:
                    day = date.fromisoformat(r["issue_date"]) + timedelta(days=lead)
                    issues[lead][day] = chance
    return issues


def analyse(points):
    scores, checks = [], {}
    order = sorted(PLACES, key=lambda p: bool(PLACES[p]["truth"]))
    for place in order:
        maps = {target(r["end"], int(r["hours"])): float(r["mm"]) for r in points
                if r["place"] == place and r["mm"] and r["edge"] == "0"}
        maps.pop(None, None)
        sources = {"map": maps}
        if PLACES[place]["truth"]:
            live = gauges(place)
            extended = supplement(place) | live
            for label, obs in (("live", live), ("extended", extended)):
                dates = sorted(maps.keys() & obs.keys())
                checks[place, label] = [(maps[d], obs[d], d) for d in dates]
                sources[label+"_map"] = {d: maps[d] for d in dates}
                sources[label+"_gauge"] = {d: obs[d] for d in dates}
        for lead, issues in forecasts(place).items():
            for limit in LIMITS:
                for label, truth in sources.items():
                    days = sorted(issues.keys() & truth.keys())
                    scores.append(dict(place=place, lead=lead, threshold_mm=limit, truth=label,
                                       **metrics([issues[d] for d in days], [truth[d] for d in days], limit)))
    return scores, checks


def matched(pairs, limit):
    return sum((a >= limit) == (b >= limit) for a, b, _ in pairs)


def water(v):
    return f"{v:.2f} mm ({v/25.4:.3f} in)"


def case(points):
    start = datetime(2026, 12, 16, 6)
    saved = json.loads((OUT.parent / "case_dec2026/forecast_20261212T0456Z.json").read_text())
    forecast = next(r["precip_mm"] for r in saved["days"] if r["date"] == start.date().isoformat())
    gauge = gauges("kitimat")[start.date()]
    rows = {(r["end"], r["hours"]): r for r in points if r["place"] == "kitimat"}
    total = 0
    windows = []
    for h in range(0, 24, 6):
        a = start + timedelta(hours=h)
        b = a + timedelta(hours=6)
        end = b.strftime("%Y%m%dT%HZ")
        r = rows[end, "6"]
        total += float(r["mm"])
        windows.append(f"|{a:%d %b %H:%M} to {b:%d %b %H:%M}|{water(float(r['mm']))}|"
                       f"{water(float(r['min_mm']))} to {water(float(r['max_mm']))}|")
    daily = float(rows[end, "24"]["mm"])
    return (f"Kitimat, {start:%d %b %Y}, 06 UTC to {b:%d %b} 06 UTC. The four 6 h maps total "
            f"{water(total)}, versus {water(gauge)} at the gauge and {water(forecast)} forecast.",
            ["", "## Kitimat snowfall, water equivalent", "",
             "|Window UTC|Nearest cell|3 by 3 range|", "|:---|---:|---:|", *windows, "",
             f"The separate 24 h analysis gives {water(daily)}. The sum uses unrounded values. "
             f"The [saved forecast](../case_dec2026/results.md) was issued {saved['issued_at']}."


             ])


def report(points, scores, checks):
    def pooled(label):
        return [pair for (p, source), pairs in checks.items() if source == label for pair in pairs]

    def evidence(label):
        pairs = pooled(label)
        return (f"{matched(pairs, LIMITS[0])}/{len(pairs)} at {water(LIMITS[0])} and "
                f"{matched(pairs, LIMITS[1])}/{len(pairs)} at {water(LIMITS[1])} "
                f"over {len({d for _, _, d in pairs})} distinct days")

    first = {(r["place"], r["truth"], r["threshold_mm"]): r for r in scores if r["lead"] == 1}
    lake, bay, ferry = [first[p, "map", 1.] for p in ("lakelse-lake", "mk-bay-marina", "tsawwassen")]
    summary, windows = case(points)
    lines = [
        f"* Yes near gauges, for a rough wet or dry check at both thresholds: map and gauge agreed on {evidence('live')}. "
        "Far from a gauge this is untested, because the map is built with gauges like these.",
        f"* The extended check found {evidence('extended')}. Agreement near gauges may not carry over to distant places.",
        f"* At {water(1)}, next-day Brier scores beat always wet at Lakelse Lake "
        f"({lake['brier']:.3f} vs {lake['wet_brier']:.3f}, {lake['days']} days) and MK Bay Marina "
        f"({bay['brier']:.3f} vs {bay['wet_brier']:.3f}, {bay['days']} days). "
        f"Tsawwassen had {ferry['days']} days, too few.",
        "* " + summary, "",
        "## How closely did the map match gauges?", "",
        "ECCC uses gauges and radar to build HRDPA, so the comparison is not fully independent. "
        "Counts are place-days. Burnaby and Vancouver share a gauge. Only Kitimat reached 10 live pairs.",
        "Live uses one recorded precipitation total per target date across issue rows. "
        "Extended includes live and fills gaps with complete sets of 24 quality-checked hourly SWOB amounts "
        "or Terrace airport daily records. This supplemental check was added after registration.",
        "Terrace live precipitation was blank. Yuma is outside the grid. Its nearest edge values are retained but excluded.",
        "", "|Place|Sample|Days|Agree ≥0.2 mm|Agree ≥1.0 mm|Mean absolute gap|Mean map minus gauge|",
        "|:---|:---|---:|---:|---:|---:|---:|"]
    for (place, source), pairs in checks.items():
        delta = [a-b for a, b, _ in pairs]
        counts = "|".join(str(matched(pairs, l)) for l in LIMITS)
        gaps = f"{water(mean(map(abs, delta)))}|{water(mean(delta))}" if delta else "n/a|n/a"
        lines.append(f"|{PLACES[place]['name']}|{source}|{len(pairs)}|{counts}|{gaps}|")
    pairs = pooled("extended")
    for limit in LIMITS:
        wet = [(a >= limit, b >= limit) for a, b, _ in pairs]
        lines += ["", f"Extended, all places, {water(limit)}: both wet {wet.count((True, True))}, both dry "
                  f"{wet.count((False, False))}, map wet only {wet.count((True, False))}, "
                  f"gauge wet only {wet.count((False, True))}."]
    lines += ["", "## Forecast issued the morning before (lead 1)", "",
              "Each cell shows hit rate / false alarm ratio / Brier. Lower Brier is better. "
              "A hit is a wet call on a wet day. False alarms are the dry share of wet calls. "
              "Undefined ratios read n/a. Under 10 forecast days is too few.",
              "The published chance targets 1.0 mm (0.039 in). The 0.2 mm (0.008 in) check uses that same chance. "
              "A call is wet at 50% or above. Station rows use matching extended days.",
              "", "|Place|Days|Threshold mm|Map|Gauge|Always wet (map)|Always dry (map)|",
              "|:---|---:|---:|:---|:---|:---|:---|"]

    def display(row, prefix=""):
        if not row:
            return "n/a"
        if row["days"] < 10:
            return "too few"
        values = [row[prefix+k] for k in ("hit", "far", "brier")]
        return " / ".join(f"{v:.3f}" if isinstance(v, float) else v for v in values)

    for place in sorted(PLACES, key=lambda p: bool(PLACES[p]["truth"])):
        for limit in LIMITS:
            source = "extended_map" if PLACES[place]["truth"] else "map"
            row = first[place, source, limit]
            gauge = first.get((place, "extended_gauge", limit))
            lines.append(f"|{PLACES[place]['name']}|{row['days']}|{limit}|{display(row)}|{display(gauge)}|"
                         f"{display(row, 'wet_')}|{display(row, 'dry_')}|")
    lines += ["", "[All morning leads 1 to 7](scores.csv) include both baselines for each reference. "
              "Map alone uses every available day. Live and extended map/gauge pairs use common dates.",
              "Target date = issue date plus lead. Use the nearest cell from the 24 h analysis ending next day at 06 UTC.",
              "[Points](points.csv) preserves the 3 by 3 bounds and GRIB keys (discipline, category, number) "
              "0/1/8 as precipitation and 0/1/193 raw. Its interpretation as confidence is unverified.", *windows]
    (OUT / "results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:4]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--archive", type=Path)
    mode.add_argument("--from-points", action="store_true")
    args = parser.parse_args()
    if args.archive:
        write("points.csv", extract(args.archive))
    with (OUT / "points.csv").open() as f:
        points = list(csv.DictReader(f))
    scores, checks = analyse(points)
    write("scores.csv", scores)
    report(points, scores, checks)


if __name__ == "__main__":
    main()
