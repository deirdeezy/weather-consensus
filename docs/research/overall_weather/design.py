"""Fixed study inputs and gross archive budget. No network access."""
from datetime import date, timedelta
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SITES = {"1108446": "Vancouver Harbour CS", "7060400": "Bagotville A",
         "USW00014922": "Minneapolis St Paul", "USW00014739": "Boston Logan"}
MODELS = json.loads((ROOT / "config/sources.json").read_text())["deterministic_pool"]
FIELDS = ("temperature_2m", "precipitation", "snowfall", "cloud_cover",
          "wind_speed_10m", "wind_direction_10m")
LEADS = (1, 3, 7)
ISSUES = tuple(date(2027, month, day) for month in (1, 4, 7, 10) for day in range(1, 29))
ARCHIVE_DAYS = max(LEADS) + 1  # includes the last day's closing 06 UTC
WIND_KMH = 20
CLIMO_YEARS = range(2016, 2026)
MIN_CLIMO = 100
MIN_CASES = 50
MIN_CLASS = 10
MIN_SITES = 3
BLOCK = 7
DRAWS = 5000
SEED = 41

# Old Terrace forecast point, independent of every winter study site.
PILOT_POINT = (54.4686, -128.5783, 217)
PILOT_DAYS = tuple(date(2026, month, day) for month in (6, 7, 8) for day in (3, 10, 17, 24))
PILOT_HISTORY = (2024, 2025)
PILOT_MODELS = ("ecmwf_ifs", "gfs_seamless", "gem_seamless")


def budget():
    calls = len(ISSUES) * len(SITES) * len(MODELS)
    per_request = max(1, len(FIELDS) / 10) * max(1, ARCHIVE_DAYS / 14)
    return {"sites": SITES, "models": MODELS, "issue_days": len(ISSUES), "fields": FIELDS,
            "leads": LEADS, "forecast_days": ARCHIVE_DAYS, "http_requests": calls,
            "units_per_request": per_request, "gross_units": calls * per_request,
            "units_per_issue_date": len(SITES) * len(MODELS) * per_request,
            "last_target": str(ISSUES[-1] + timedelta(days=max(LEADS)-1)),
            "wind_kmh": WIND_KMH, "wind_mph": round(WIND_KMH/1.609344, 1),
            "baseline_years": [CLIMO_YEARS.start, CLIMO_YEARS.stop - 1], "min_climo": MIN_CLIMO,
            "min_cases": MIN_CASES, "min_observed_per_class": MIN_CLASS, "min_sites": MIN_SITES,
            "block_days": BLOCK, "draws": DRAWS, "seed": SEED}


if __name__ == "__main__":
    print(json.dumps(budget(), indent=2))
