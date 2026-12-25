"""Write tests/fixtures/feels_like/cases.json: feels like at the ranges' edges and inside them.

The Python rule (wxc.hourly.feels_like) is the reference; the website and Swift tests read the file.
tests/test_feels_like_official.py checks that rule against the values ECCC and the NWS print.
    uv run python backend/scripts/feels_like_cases.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import hourly as hr  # noqa: E402

PATH = ROOT / "tests" / "fixtures" / "feels_like" / "cases.json"
TEMPS = (-30, -5, 0, 0.1, 2.5, 5, 9.9, 10, 10.1, 12.5, 15, 17.5, 19.9, 20, 22, 24.9, 25, 26.6, 26.7, 28, 30, 35, 43)
AIR = ((0, 50), (2.5, 70), (4.9, 90), (5, 90), (20, 70), (60, 10), (None, 100), (10, None))


def build() -> list[dict]:
    return [{"us": us, "temp": t, "wind_kmh": wind, "rh": rh, "feels_like": round(hr.feels_like(t, wind, rh, us), 6)}
            for us in (False, True) for t in TEMPS for wind, rh in AIR]


if __name__ == "__main__":
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text("[\n" + ",\n".join(json.dumps(c) for c in build()) + "\n]\n")
