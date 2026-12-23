# Rain or snow from the weighted temperature

**FAIL** for P2. Pre-registered 22 Dec 2026 in `docs/ALGORITHM.md`.

- (a) PASS  Kitimat hit gains at least 5 points.
- (b) PASS  Kitimat false snow rises by at most 5 points.
- (c) PASS  Kitimat hit does not fall in either winter.
- (d) PASS  Terrace A false snow rises by at most 5 points and hit does not fall.
- (e) FAIL  Terrace A snow amount miss rises by at most 0.10 cm (0.04 in).

## P1 (shipped) and P2 (weighted)

Hit: share of snow days shown as snow. False snow: share of rain days shown as snow. Leads 4 to 5 are report only.

| Station | Winter | Leads | Method | Snow trials | Rain trials | Hit | False snow | Hit incl. mixed | False incl. mixed |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| Kitimat | Both | 1 to 3 | P1 | 78 | 90 | 61.54% | 0.00% | 93.59% | 1.11% |
| Kitimat | Both | 1 to 3 | P2 | 78 | 90 | 70.51% | 0.00% | 96.15% | 4.44% |
| Kitimat | Both | 4 to 5 | P1 | 52 | 60 | 71.15% | 0.00% | 90.38% | 5.00% |
| Kitimat | Both | 4 to 5 | P2 | 52 | 60 | 69.23% | 0.00% | 94.23% | 10.00% |
| Kitimat | 2024-25 | 1 to 3 | P1 | 24 | 33 | 66.67% | 0.00% | 95.83% | 0.00% |
| Kitimat | 2024-25 | 1 to 3 | P2 | 24 | 33 | 79.17% | 0.00% | 100.00% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | P1 | 16 | 22 | 81.25% | 0.00% | 93.75% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | P2 | 16 | 22 | 75.00% | 0.00% | 100.00% | 4.55% |
| Kitimat | 2025-26 | 1 to 3 | P1 | 54 | 57 | 59.26% | 0.00% | 92.59% | 1.75% |
| Kitimat | 2025-26 | 1 to 3 | P2 | 54 | 57 | 66.67% | 0.00% | 94.44% | 7.02% |
| Kitimat | 2025-26 | 4 to 5 | P1 | 36 | 38 | 66.67% | 0.00% | 88.89% | 7.89% |
| Kitimat | 2025-26 | 4 to 5 | P2 | 36 | 38 | 66.67% | 0.00% | 91.67% | 13.16% |
| Terrace A | Both | 1 to 3 | P1 | 108 | 225 | 87.96% | 0.89% | 100.00% | 6.22% |
| Terrace A | Both | 1 to 3 | P2 | 108 | 225 | 94.44% | 0.44% | 100.00% | 13.33% |
| Terrace A | Both | 4 to 5 | P1 | 72 | 150 | 83.33% | 2.00% | 100.00% | 14.00% |
| Terrace A | Both | 4 to 5 | P2 | 72 | 150 | 87.50% | 1.33% | 100.00% | 14.67% |
| Terrace A | 2024-25 | 1 to 3 | P1 | 36 | 102 | 80.56% | 0.00% | 100.00% | 3.92% |
| Terrace A | 2024-25 | 1 to 3 | P2 | 36 | 102 | 91.67% | 0.00% | 100.00% | 12.75% |
| Terrace A | 2024-25 | 4 to 5 | P1 | 24 | 68 | 83.33% | 0.00% | 100.00% | 10.29% |
| Terrace A | 2024-25 | 4 to 5 | P2 | 24 | 68 | 87.50% | 0.00% | 100.00% | 16.18% |
| Terrace A | 2025-26 | 1 to 3 | P1 | 72 | 123 | 91.67% | 1.63% | 100.00% | 8.13% |
| Terrace A | 2025-26 | 1 to 3 | P2 | 72 | 123 | 95.83% | 0.81% | 100.00% | 13.82% |
| Terrace A | 2025-26 | 4 to 5 | P1 | 48 | 82 | 83.33% | 3.66% | 100.00% | 17.07% |
| Terrace A | 2025-26 | 4 to 5 | P2 | 48 | 82 | 87.50% | 2.44% | 100.00% | 13.41% |

## Terrace A snow amount, leads 1 to 3

| Days | Trials | P1 mean miss | P2 mean miss | P1 average minus truth | P2 average minus truth |
|---|---:|---:|---:|---:|---:|
| All | 885 | 0.73 cm (0.29 in) | 0.92 cm (0.36 in) | 0.06 cm (0.02 in) | 0.29 cm (0.12 in) |
| 1 cm or more fell | 174 | 2.39 cm (0.94 in) | 2.71 cm (1.07 in) | -0.95 cm (-0.37 in) | -0.42 cm (-0.17 in) |
| 10 cm or more fell | 18 | 7.84 cm (3.09 in) | 8.29 cm (3.26 in) | -6.58 cm (-2.59 in) | -5.83 cm (-2.30 in) |

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
