# Hourly chance of rain by track record

Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. Two winters, leads 1 to 3, 238,929 station-hours, wet 21%.

| Rule | Brier (lower is better) | Average chance said | Right side of 50% | Change, 95% interval | Worst station | Verdict |
|---|---:|---:|---:|---|---:|---|
| H0 | 0.1249 | 18% | 83.6% | +0.0000 (+0.0000 to +0.0000) | +0.0000 | live |
| H1 | 0.1250 | 17% | 83.8% | +0.0002 (-0.0001 to +0.0005) | +0.0024 | FAIL |
| H2 | 0.1245 | 17% | 83.8% | -0.0003 (-0.0005 to -0.0001) | +0.0005 | PASS |

| Station | H0 | H1 | H2 |
|---|---:|---:|---:|
| Victoria Intl A | 0.1075 | 0.1076 | 0.1075 |
| Comox A | 0.1101 | 0.1103 | 0.1100 |
| Port Hardy A | 0.1313 | 0.1317 | 0.1311 |
| Williams Lake A | 0.0818 | 0.0825 | 0.0823 |
| Abbotsford A | 0.1295 | 0.1289 | 0.1278 |
| Vancouver Intl A | 0.1290 | 0.1279 | 0.1271 |
| Penticton A | 0.0800 | 0.0798 | 0.0801 |
| Cranbrook A | 0.1178 | 0.1202 | 0.1180 |
| Kamloops A | 0.0561 | 0.0557 | 0.0556 |
| Fort St. John A | 0.1917 | 0.1924 | 0.1921 |
| Fort Nelson A | 0.2384 | 0.2382 | 0.2379 |

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
