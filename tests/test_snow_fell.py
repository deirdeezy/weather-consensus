"""Snow alone in the last hour or today is given in cm; any rain keeps mm. The website uses the same rule."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import obs, phase  # noqa: E402
PLACE = {"id": "k", "lat": 54.05, "lon": -128.63}
STATION = {"network": "ECCC", "climate_id": "1", "name": "Gauge"}
# (gauge mm, air temperature, relative humidity)
CASES = {"snow": [(2.8, -3.1, 97), (1.0, -2.0, 95), (0.0, 1.5, 80)], "near": [(2.0, 0.3, 97)],
         "rain at noon": [(2.8, -3.1, 97), (0.4, 3.0, 95)], "sleet": [(2.8, 1.0, 97)],
         "dry": [(0.0, -3.0, 90)], "no humidity": [(1.0, -3.0, None)]}


def records(hours):
    out = []
    for i, (mm, t, rh) in enumerate(hours):
        out.append({"date_tm-value": f"2026-12-23T{7 + i:02d}:00:00.000Z", "clim_id-value": "1", "data_pvdr-value": "MSC",
                    "pcpn_amt_pst1hr": mm, "air_temp": t, "rel_hum": rh})
    return out


def block(hours):
    now = 1798009200 + 3600 * (len(hours) - 1) + 60  # just after the newest hour
    return obs.build_now(records(hours), None, PLACE, STATION, now)


def test_snow_alone_is_in_cm_and_any_rain_keeps_mm():
    assert phase.fell_as_snow(CASES["snow"]) == pytest.approx(3.8)
    assert 1.6 < phase.fell_as_snow(CASES["near"]) < 1.9  # some melts just above freezing
    assert all(phase.fell_as_snow(CASES[k]) is None for k in ("rain at noon", "sleet", "dry", "no humidity"))


def test_now_block():
    b = block(CASES["snow"])
    assert b["precip_so_far_mm"] == 3.8 and b["snow_so_far_cm"] == 3.8
    assert b["precip_1h_mm"] == 0 and b["snow_1h_cm"] == 0  # a dry hour on a day of snow alone
    b = block(CASES["rain at noon"])
    assert "snow_so_far_cm" not in b and "snow_1h_cm" not in b
    b = block(CASES["rain at noon"][::-1])  # rain first: the hour is snow, the day is not
    assert b["snow_1h_cm"] == 2.8 and "snow_so_far_cm" not in b


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_the_website_uses_the_same_rule():
    js = f"""import {{fellAsSnow}} from "{ROOT / 'web/js/point/stations.js'}";
    const cases = {json.dumps({k: records(v) for k, v in CASES.items()})};
    console.log(JSON.stringify(Object.fromEntries(Object.entries(cases).map(([k, v]) => [k, fellAsSnow(v)]))));"""
    out = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True).stdout)
    for name, hours in CASES.items():
        want = phase.fell_as_snow(hours)
        assert out[name] == (None if want is None else pytest.approx(want))
