"""Fetch-limited wave height estimates from wind for Douglas Channel.

WMO Guide to Wave Analysis and Forecasting, WMO-No. 702, 2nd edition 1998:
- Eq. 1.30: fully developed sea, Hm0 = 0.0246 u^2 (u = wind at 10 m, m/s).
- Eq. 3.2 (JONSWAP 1973): fp* = 3.5 X*^-0.33, E* = 1.6e-7 X*, with X* = gX/u^2, E* = E g^2/u^4; Hm0 = 4 sqrt(E).
- Eq. 7.12 with CERC (1973) coefficients, deep water (h* to infinity, so the depth tanh terms are 1): H* = A tanh(k1 X*^m1), T* = 2 pi B tanh(k2 X*^m2), H* = g Hs/u^2, T* = g Ts/u, A = 0.283, B = 1.2, k1 = 0.0125, k2 = 0.077, m1 = 0.42, m2 = 0.25.
- Eq. 2.8 and 2.11 (log wind profile with Charnock roughness): u(z) = (u*/kappa) ln(z/z0), z0 = alpha u*^2/g, kappa = 0.4, alpha = 0.0185 (Wu 1980).
Data: DFO MEDS wave buoy archive via CIOOS Pacific ERDDAP, dataset DFO_MEDS_BUOYS, station C46181 (https://data.cioospacific.ca/erddap/info/DFO_MEDS_BUOYS/index.html). VWH = significant wave height reported by the buoy (m, 0.1 m steps). WSPD (m/s), WDIR (degrees true, direction the wind blows FROM). Q_FLAG: 0 no QC, 1 good, 3 doubtful, 4 erroneous, 5 changed, 6 acceptable, 7 off position.
"""
from __future__ import annotations

import math

G = 9.81

# Direction FROM in degrees true: start inclusive, end exclusive.
SECTORS = {
    "inflow": (150.0, 285.0),
    "outflow": (330.0, 75.0),
    "cross": None,
}


def fully_developed_hm0(u10: float) -> float:
    """WMO Eq. 1.30 fully developed sea significant wave height (m)."""
    if u10 <= 0.0:
        return 0.0
    return 0.0246 * u10 * u10


def to_10m(u: float, z: float, kappa: float = 0.4, alpha: float = 0.0185) -> float:
    """Adjust wind speed u (m/s) from height z (m) to 10 m via log profile and Charnock z0."""
    if u <= 0.0:
        return 0.0
    if z <= 0.0:
        raise ValueError("Anemometer height z must be positive")
    z0 = 0.0002
    for _ in range(100):
        u_star = u * kappa / math.log(z / z0)
        z0 = max(alpha * u_star * u_star / G, 1e-300)
    return float(u * math.log(10.0 / z0) / math.log(z / z0))


def cerc_deep(u10: float, fetch_m: float) -> tuple[float, float]:
    """Deep-water CERC (1973) significant wave height (m) and peak period (s), capped by Eq. 1.30."""
    if u10 <= 0.0 or fetch_m <= 0.0:
        return (0.0, 0.0)
    x_star = G * fetch_m / (u10 * u10)
    h_star = 0.283 * math.tanh(0.0125 * (x_star ** 0.42))
    t_star = 2.0 * math.pi * 1.2 * math.tanh(0.077 * (x_star ** 0.25))
    hm0 = min(h_star * (u10 * u10) / G, fully_developed_hm0(u10))
    tp = t_star * u10 / G
    return (hm0, tp)


def jonswap(u10: float, fetch_m: float) -> float:
    """JONSWAP (1973) significant wave height (m), capped by Eq. 1.30."""
    if u10 <= 0.0 or fetch_m <= 0.0:
        return 0.0
    x_star = G * fetch_m / (u10 * u10)
    e_star = 1.6e-7 * x_star
    energy = e_star * (u10 ** 4) / (G * G)
    hm0 = 4.0 * math.sqrt(energy)
    return min(hm0, fully_developed_hm0(u10))


def sector(deg: float) -> str:
    """Map meteorological wind direction FROM (degrees true) to channel sector name."""
    d = deg % 360.0
    for name, bounds in SECTORS.items():
        if bounds is None:
            continue
        start, end = bounds
        if start < end:
            if start <= d < end:
                return name
        else:
            if d >= start or d < end:
                return name
    return "cross"


def estimate(u10: float, direction_deg: float, fetch_km: dict, formula: str = "cerc") -> float:
    """Estimate significant wave height Hm0 (m) from 10 m wind and sector fetch map (km)."""
    sec = sector(direction_deg)
    fetch_m = fetch_km[sec] * 1000.0
    if formula == "cerc":
        return cerc_deep(u10, fetch_m)[0]
    if formula == "jonswap":
        return jonswap(u10, fetch_m)
    raise ValueError(f"Unknown wave formula: {formula}")
