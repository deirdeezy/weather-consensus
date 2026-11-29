"""Estimate daily catalogue capacity using two complete cached Kitimat pull days."""
import argparse
from datetime import date
import json
from pathlib import Path

FULL_DAILY_UPPER = 395  # docs/HOSTING.md
FULL_NIGHT = 189
WARM_NIGHT = 21.6  # measured in docs/handoff/14-fast-nightly.md


def costs(store):
    sample = {}
    for day in [date(2026, 11, 26), date(2026, 11, 27)]:
        files = (store / "kitimat" / str(day)).glob("*.json")
        sample[str(day)] = sum(json.loads(path.read_bytes())["kind"] == "deterministic" for path in files)
    peak = max(sample.values())
    if min(sample.values()) == 0:
        raise ValueError("missing sample day")
    checked = FULL_DAILY_UPPER - FULL_NIGHT + WARM_NIGHT
    return {"deterministic_pulls": sample, "checked_upper": checked, "plain_estimate": peak,
            "four_places": checked + 3 * peak, "all_checked_at_10000": int(10000 // checked),
            "all_checked_at_5000": int(5000 // checked),
            "one_checked_plus_plain_at_10000": int((10000-checked) // peak),
            "one_checked_plus_plain_at_5000": int((5000-checked) // peak),
            "all_checked_31_day_month": int(300000 // (31 * checked)),
            "one_checked_plus_plain_31_day_month": int((300000 / 31 - checked) // peak)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True)
    print(json.dumps(costs(ap.parse_args().store), indent=2))
