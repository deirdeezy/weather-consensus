# Weights that allow for sources missing together (run by `backend/scripts/joint_weights.py`)

Average miss in deg C. Stations: 1018621, 1021830, 1026271, 1098941, 1100031, 1108395, 1126146, 1152105, 1163781, 1183001.

| value | forecasts | stations | now | new | change | low95 | high95 | stations_better | worst_station | nights_below_0 | result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tmax | 31311 | 10 | 1.276 | 1.248 | -0.027 | -0.034 | -0.021 | 10 | -0.002 | -0.047 | PASS |
| tmin | 31311 | 10 | 1.433 | 1.412 | -0.021 | -0.026 | -0.017 | 10 | -0.002 | -0.036 | PASS |

| var | lead | now | new |
|---|---|---|---|
| tmax | 1 | 1.067 | 1.028 |
| tmax | 2 | 1.159 | 1.127 |
| tmax | 3 | 1.267 | 1.244 |
| tmax | 5 | 1.612 | 1.598 |
| tmin | 1 | 1.245 | 1.219 |
| tmin | 2 | 1.32 | 1.296 |
| tmin | 3 | 1.429 | 1.404 |
| tmin | 5 | 1.741 | 1.731 |

Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). Observations: Environment and Climate Change Canada.
