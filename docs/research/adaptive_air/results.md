# Hourly wind and humidity by track record

Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. Leads 1, 2, 3 and 5.

## Wind (866,100 station-hours)

Average miss in km/h.

| Rule | Miss | Root mean square | Bias | 0 to 10 | 10 to 20 | 20 to 30 | 30 or more | Change, 95% interval | Worst station | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| now | 6.123 | 8.271 | -4.97 | 2.71 | 6.84 | 13.07 | 20.21 | +0.000 (+0.000 to +0.000) | +0.0% | live |
| match | 4.519 | 6.024 | +0.10 | 3.87 | 4.14 | 6.49 | 9.45 | -1.604 (-1.696 to -1.514) | -3.5% | PASS |
| half | 4.492 | 5.957 | -0.00 | 3.98 | 3.45 | 6.89 | 11.76 | -1.631 (-1.715 to -1.548) | -7.0% | PASS |
| shift | 4.735 | 6.257 | -0.05 | 4.29 | 3.13 | 7.55 | 14.36 | -1.388 (-1.461 to -1.317) | -6.6% | PASS |

**Ships: half.**

| Station | now | match | half | shift |
|---|---:|---:|---:|---:|
| Victoria Intl | 4.75 | 4.11 | 4.01 | 4.02 |
| Comox | 6.23 | 4.72 | 4.82 | 5.22 |
| Port Hardy | 5.64 | 4.85 | 4.90 | 5.22 |
| Williams Lake | 6.15 | 4.05 | 4.01 | 4.38 |
| Abbotsford | 5.18 | 3.93 | 3.83 | 3.97 |
| Vancouver Intl | 6.32 | 4.50 | 4.43 | 4.47 |
| Penticton | 8.51 | 5.63 | 5.65 | 6.21 |
| Cranbrook Canadian Rockies Intl | 5.38 | 4.10 | 4.10 | 4.28 |
| Kamloops | 7.72 | 5.70 | 5.72 | 6.11 |
| Fort St. John | 7.84 | 4.62 | 4.58 | 4.80 |
| Fort Nelson | 3.63 | 3.50 | 3.37 | 3.39 |

## Humidity (866,088 station-hours)

Average miss in points.

| Rule | Miss | Root mean square | Bias | 0 to 50 | 50 to 80 | 80 to 101 | Change, 95% interval | Worst station | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| now | 8.039 | 10.620 | +0.81 | 10.00 | 8.72 | 6.81 | +0.000 (+0.000 to +0.000) | +0.0% | live |
| match | 7.190 | 9.621 | -0.24 | 8.35 | 7.92 | 6.20 | -0.849 (-0.925 to -0.772) | -1.4% | PASS |
| half | 7.355 | 9.683 | -0.10 | 9.04 | 7.58 | 6.59 | -0.684 (-0.777 to -0.595) | +1.7% | PASS |
| shift | 7.219 | 9.599 | -0.10 | 8.67 | 7.74 | 6.29 | -0.820 (-0.898 to -0.742) | -1.2% | PASS |

**Ships: match.**

| Station | now | match | half | shift |
|---|---:|---:|---:|---:|
| Victoria Intl | 7.02 | 6.37 | 6.57 | 6.44 |
| Comox | 7.02 | 6.28 | 6.39 | 6.23 |
| Port Hardy | 6.27 | 5.31 | 5.43 | 5.36 |
| Williams Lake | 8.77 | 8.65 | 8.92 | 8.65 |
| Abbotsford | 6.60 | 6.33 | 6.53 | 6.52 |
| Vancouver Intl | 8.54 | 6.19 | 6.38 | 6.21 |
| Penticton | 9.27 | 8.86 | 8.74 | 8.80 |
| Cranbrook Canadian Rockies Intl | 9.36 | 8.83 | 9.08 | 8.88 |
| Kamloops | 10.16 | 8.33 | 8.42 | 8.36 |
| Fort St. John | 7.19 | 6.74 | 7.01 | 6.71 |
| Fort Nelson | 8.24 | 7.20 | 7.43 | 7.24 |

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
