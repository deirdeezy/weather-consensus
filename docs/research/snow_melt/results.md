# Track-record weights for rain or snow, with melting

**Ships: P4.** Pre-registered 22 Dec 2026 in `docs/ALGORITHM.md`. Leads 1 to 3, two winters, 11 stations not used in development. P1 is the shipped rule, P3 uses track-record weights and melting, P4 also leaves out sources that miss far more than the rest.

| Check | P3 | P4 |
|---|---|---|
| (a) All-day snow miss is not higher than P1's. | PASS | PASS |
| (b) On days of 10 cm or more it is at most 0.3 cm higher. | PASS | PASS |
| (c) No station is more than 0.2 cm worse. | PASS | PASS |
| (d) Snow days shown as snow do not fall. | PASS | PASS |
| (e) Rain days shown as snow rise by at most 2 points. | PASS | PASS |

| Snow amount, average miss | Trials | P1 | P3 | P4 |
|---|---:|---:|---:|---:|
| All days | 9918 | 0.33 cm (0.13 in) | 0.29 cm (0.11 in) | 0.29 cm (0.11 in) |
| 1 cm or more fell | 978 | 2.08 cm (0.82 in) | 2.14 cm (0.84 in) | 2.14 cm (0.84 in) |
| 10 cm or more fell | 66 | 6.52 cm (2.57 in) | 6.72 cm (2.65 in) | 6.72 cm (2.65 in) |

| Average minus truth | P1 | P3 | P4 |
|---|---:|---:|---:|
| All days | -0.02 cm (-0.01 in) | -0.09 cm (-0.03 in) | -0.09 cm (-0.04 in) |
| 1 cm or more fell | -1.33 cm (-0.52 in) | -1.51 cm (-0.59 in) | -1.51 cm (-0.59 in) |
| 10 cm or more fell | -6.47 cm (-2.55 in) | -6.67 cm (-2.63 in) | -6.67 cm (-2.62 in) |

All days, P3 minus P1: -0.041 cm, 95% week-block interval -0.055 to -0.030.
All days, P4 minus P1: -0.041 cm, 95% week-block interval -0.055 to -0.030.

| Word | Trials | P1 | P3 | P4 |
|---|---:|---:|---:|---:|
| Snow days shown as snow | 861 | 96.6% | 96.6% | 96.6% |
| Rain days shown as snow | 2187 | 1.4% | 1.5% | 1.5% |

| Station | Trials | P1 miss, cm | P3 | P4 | Days P4 left a source out |
|---|---:|---:|---:|---:|---|
| Victoria Intl A | 906 | 0.07 | 0.04 | 0.04 | gfs_seamless 51, cma_grapes_global 35, ukmo_seamless 10 |
| Comox A | 903 | 0.12 | 0.07 | 0.07 | cma_grapes_global 206, jma_seamless 70, gfs_seamless 13 |
| Port Hardy A | 906 | 0.23 | 0.16 | 0.17 | meteofrance_seamless 93, cma_grapes_global 36, jma_seamless 6 |
| Williams Lake A | 882 | 0.60 | 0.56 | 0.56 | cma_grapes_global 43, gfs_seamless 1 |
| Abbotsford A | 900 | 0.11 | 0.07 | 0.07 | cma_grapes_global 446, gfs_seamless 33, jma_seamless 28 |
| Vancouver Intl A | 903 | 0.10 | 0.07 | 0.07 | cma_grapes_global 29, gfs_seamless 3 |
| Penticton A | 906 | 0.26 | 0.18 | 0.18 | meteofrance_seamless 1 |
| Cranbrook A | 903 | 0.49 | 0.43 | 0.43 | cma_grapes_global 88, jma_seamless 7 |
| Kamloops A | 903 | 0.29 | 0.24 | 0.24 | gfs_seamless 39, ukmo_seamless 1 |
| Fort St. John A | 906 | 0.76 | 0.75 | 0.75 | cma_grapes_global 83, jma_seamless 61, ukmo_seamless 19 |
| Fort Nelson A | 900 | 0.59 | 0.59 | 0.59 | jma_seamless 186, cma_grapes_global 107 |

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
