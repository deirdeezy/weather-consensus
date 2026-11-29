"""Check every archive interval, then report the raw blend against open station temperatures."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from archive import END, FIELDS, PLACES, SOURCES, START, archive_url, segments, validate
from wxc.daily import hourly_to_daily, previous_runs_daily


def observations(cache, station):
    columns = ["DATE_PST", "ROUNDED_VALUE", "UNIT"]
    old = pq.read_table(cache / "TEMP_MEAN-2024.parquet", columns=columns,
                        filters=[("EMS_ID", "=", station)])
    units = {u.decode("latin1") for u in old["UNIT"].cast(pa.binary()).unique().to_pylist() if u}
    if units != {"°C"}:
        raise ValueError(f"unexpected verified temperature units {units}")
    verified = old.select(columns[:2]).to_pandas().rename(columns={"ROUNDED_VALUE": "temp"})
    raw = pd.read_csv(cache / f"{station}.csv", usecols=["DATE_PST", "EMS_ID", "TEMP_MEAN", "TEMP_MEAN_UNITS"])
    if set(raw.EMS_ID) != {station} or set(raw.TEMP_MEAN_UNITS.dropna()) != {"°C"}:
        raise ValueError("unexpected station or temperature units")
    rows = pd.concat([verified, raw.rename(columns={"TEMP_MEAN": "temp"})], ignore_index=True)
    stamps = rows.DATE_PST.astype(str)
    # BC uses 24:00 for some hour-ending means and timestamps in fixed PST.
    # Shift to the beginning of each observation hour before applying the model climate day.
    utc = pd.to_datetime(stamps.str[:10]) + pd.to_timedelta(stamps.str[11:13].replace("", "00").astype(int) + 7, unit="h")
    temp = pd.to_numeric(rows.temp, errors="coerce")
    obs = pd.DataFrame({"utc": utc, "temp": temp}).drop_duplicates("utc", keep="first").sort_values("utc")
    return hourly_to_daily(obs.utc.tolist(), obs.temp.tolist(), min_hours=24)


def verify(cache, place):
    by_lead = {lead: [] for lead in range(1, 8)}
    availability = {}
    digest = hashlib.sha256()
    files = 0
    for model in SOURCES["deterministic_pool"]:
        hourly = {k: [] for k in ["time", *FIELDS]}
        for a, b in segments():
            path = cache / place["id"] / model / f"{a}_{b}.json.gz"
            with gzip.open(path, "rt") as stream:
                record = json.load(stream)
            url = archive_url(place, model, a, b)
            if record["url"] != url:
                raise ValueError("request does not match the forecast point")
            data = record["response"]
            validate(data, a, b)
            digest.update(url.encode())
            digest.update(json.dumps(data["hourly"], sort_keys=True, separators=(",", ":")).encode())
            files += 1
            for field, values in data["hourly"].items():
                hourly[field].extend(values)
        availability[model] = sum(x is not None for x in hourly["temperature_2m_previous_day1"])
        for lead, daily in previous_runs_daily({"hourly": hourly}).items():
            by_lead[lead].append(daily[["tmax", "tmin"]])
    result = dict(start=str(START), end=str(END), point=[place[k] for k in ("lat", "lon", "elevation_m")],
                  files=files, sha256=digest.hexdigest(), day1_temperature_hours=availability)
    if "comparison_station" in place:
        station = place["comparison_station"]["id"]
        truth = observations(cache, station)
        scores = {}
        for lead, models in by_lead.items():
            metrics = {}
            for var in ["tmax", "tmin"]:
                values = pd.concat([f[var] for f in models], axis=1)
                # Match the fallback publisher: arithmetic mean of all available sources.
                error = (values.mean(axis=1) - truth[var]).dropna().abs()
                metrics[var] = {"days": len(error), "mae_c": round(error.mean(), 3)}
            scores[lead] = metrics
        result["temperature_comparison"] = {"station": station, "leads": scores}
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    result = {p["id"]: verify(args.cache, p) for p in PLACES}
    temp = args.output.with_suffix(".tmp")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    temp.replace(args.output)


if __name__ == "__main__":
    main()
