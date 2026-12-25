"""Feels like against the values the weather services print themselves, and no jump at any edge.

Canada: https://climate.weather.gc.ca/glossary_e.html (formulas and ranges),
https://www.canada.ca/en/services/environment/weather/severeweather/humidex.html (table).
US: https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml,
https://www.weather.gov/safety/heat-index and https://www.weather.gov/safety/cold-wind-chill-chart.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

from wxc import hourly as hr  # noqa: E402
from wxc.region import is_us  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def f(c):
    return c * 1.8 + 32


def c(fahrenheit):
    return (fahrenheit - 32) / 1.8


def test_no_jump_at_25_degrees():
    below, above = hr.feels_like(24.9, 10, 90), hr.feels_like(25.0, 10, 90)
    assert abs(above - below) < 0.5


@pytest.mark.parametrize("t, wind, printed", [
    (0, 10, -3), (-10, 20, -18), (-15, 20, -24), (-20, 30, -33), (-30, 40, -48), (-50, 60, -78)])
def test_canada_wind_chill_table(t, wind, printed):
    assert round(hr.feels_like(t, wind, 80)) == printed


# The page's own table is a degree or two off its formula in places, so allow one degree.
@pytest.mark.parametrize("t, rh, printed", [
    (21, 100, 29), (25, 80, 34), (30, 70, 41), (30, 100, 49), (35, 60, 48), (40, 30, 47)])
def test_canada_humidex_table(t, rh, printed):
    assert hr.feels_like(t, 10, rh) == pytest.approx(printed, abs=1.0)


def test_canada_light_wind_formula():
    # ECCC's second equation, for more than 0 and less than 5 km/h at 0 degrees or below.
    assert hr.feels_like(-30, 2.5, 80) == pytest.approx(-30 + (-1.59 + 0.1345 * -30) / 5 * 2.5)


def test_us_printed_examples():
    # "If the temperature is 0 F and the wind is blowing at 15 mph, the wind chill is -19 F."
    assert round(f(hr.feels_like(c(0), 15 * 1.609344, 50, us=True))) == -19
    # "if the air temperature is 96 F and the relative humidity is 65%, the heat index is 121 F"
    assert round(f(hr.feels_like(c(96), 5, 65, us=True))) == 121


def test_us_and_canada_differ_where_their_rules_do():
    assert hr.feels_like(32, 5, 60) - hr.feels_like(32, 5, 60, us=True) > 3      # humidex runs higher
    assert hr.feels_like(9, 30, 60) == pytest.approx(5.27, abs=0.01)                # owner, 30 Nov 2026: 10 C or below
    assert hr.feels_like(15, 30, 60) == 15                                       # faded out by 15 C
    assert hr.feels_like(9, 30, 60, us=True) < 7                                 # NWS: 50 F or below


def test_dry_heat_and_cold_never_go_the_wrong_way():
    for us in (False, True):
        for t in range(-50, 51):
            for wind in (0, 2, 5, 30, 100):
                for rh in (1, 10, 40, 70, 100):
                    v = hr.feels_like(t, wind, rh, us=us)
                    assert v <= t if t < 15 else v >= t


@pytest.mark.parametrize("us", [False, True])
def test_no_jump_anywhere(us):
    """A tenth of a degree, a tenth of a km/h or a tenth of a percent never moves it far."""
    def value(t, wind, rh):
        return hr.feels_like(t, wind, rh, us=us)
    for t10 in range(-500, 480):
        t = t10 / 10
        for wind in (0, 3, 5, 20, 60, 100):
            for rh in (5, 30, 48, 60, 90, 100):
                if t > 0 and hr.dew_point(t, rh) > 30:
                    continue  # past any dew point seen in Canada or the US, where the equations run steep
                assert abs(value(t + 0.1, wind, rh) - value(t, wind, rh)) < 0.5, (t, wind, rh)
    for t in (-40, -10, 0, 4, 9.9, 12):
        for w10 in range(0, 600):
            assert abs(value(t, w10 / 10 + 0.1, 50) - value(t, w10 / 10, 50)) < 0.6, (t, w10)
    for t in (16, 22, 26.6, 26.7, 27, 33, 40):
        for rh10 in range(10, 999):
            if hr.dew_point(t, rh10 / 10) > 30:
                break
            assert abs(value(t, 5, rh10 / 10 + 0.1) - value(t, 5, rh10 / 10)) < 0.5, (t, rh10)  # NWS steps 0.4 at 49%


def test_region_list():
    data = json.loads((FIXTURES / "region" / "zones.json").read_text())
    assert all(is_us(z) for z in data["us"])
    assert not any(is_us(z) for z in data["not_us"])
    assert not is_us(None)


def test_shared_cases_are_current():
    import feels_like_cases
    assert json.loads((FIXTURES / "feels_like" / "cases.json").read_text()) == feels_like_cases.build()
