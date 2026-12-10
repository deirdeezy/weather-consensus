"""Create explicitly synthetic device-test records in development only."""
import argparse
from datetime import UTC, datetime, timedelta
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from wxc.push.cloudkit import Writer


def scenarios(scenario, run_id, now):
    rows = {"one": [("new", "yellow", "WIND")],
            "two": [("new", "yellow", "WIND"), ("new", "yellow", "SNOWFALL")],
            "upgrade": [("upgrade", "orange", "WIND")],
            "ended": [("ended", "orange", "WIND")]}
    return [{"key": uuid.uuid5(uuid.NAMESPACE_URL, f"warning-test/{run_id}/{kind}/{hazard}").hex, "placeID": "kitimat", "placeName": "Kitimat",
             "kind": kind, "level": level, "headline": f"TEST {hazard} {kind.upper()}", "area": "Kitimat",
             "issuedAt": now.isoformat(), "expiresAt": (now + timedelta(minutes=30)).isoformat(),
             "sourceURL": "", "test": 1} for kind, level, hazard in rows[scenario]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("one", "two", "upgrade", "ended"))
    args = parser.parse_args()
    notices = scenarios(args.scenario, uuid.uuid4().hex, datetime.now(UTC))
    try:
        accepted = Writer(os.environ).send(notices)
        print(f"Development test records confirmed: {len(accepted)} of {len(notices)}")
        sys.exit(0 if len(accepted) == len(notices) else 1)
    except Exception as error:
        sys.exit(f"Development test failed ({type(error).__name__})")
