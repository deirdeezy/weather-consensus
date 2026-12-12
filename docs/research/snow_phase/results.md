# Snow or rain from our own temperature

**PASS** for P1. Pre-registered 12 Dec 2026 in `docs/ALGORITHM.md`. Only snow calls at leads 1 to 3 decide.

- (a) PASS  Kitimat hit gains at least 15 percentage points.
- (b) PASS  Kitimat false snow rises by at most 5 points.
- (c) PASS  Kitimat hit increases in each winter.
- (d) PASS  Terrace A false snow rises by at most 5 points and hit does not fall.

## Truth days, 1 November to 31 March

| Station | Winter | Snow | Rain | Left out | Other wet | Dry or light | Missing precip |
|---|---|---:|---:|---:|---:|---:|---:|
| Kitimat | 2024-25 | 8 | 11 | 132 | 56 | 74 | 2 |
| Kitimat | 2025-26 | 18 | 19 | 114 | 64 | 50 | 0 |
| Terrace A | 2024-25 | 12 | 34 | 105 | 18 | 86 | 1 |
| Terrace A | 2025-26 | 24 | 41 | 86 | 22 | 61 | 3 |

## P0 and P1

Each truth day contributes one trial per lead. Hit is the share of snow trials shown as snow. False snow is the share of rain trials shown as snow. The last two columns also count mixed. Leads 4 to 5 and all mixed-inclusive measures are report only.

| Station | Winter | Leads | Method | Snow trials | Rain trials | Hit | False snow | Hit incl. mixed | False incl. mixed |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| Kitimat | Both | 1 to 3 | P0 | 78 | 90 | 21.79% | 0.00% | 56.41% | 0.00% |
| Kitimat | Both | 1 to 3 | P1 | 78 | 90 | 61.54% | 0.00% | 93.59% | 1.11% |
| Kitimat | Both | 4 to 5 | P0 | 52 | 60 | 23.08% | 0.00% | 63.46% | 0.00% |
| Kitimat | Both | 4 to 5 | P1 | 52 | 60 | 71.15% | 0.00% | 90.38% | 5.00% |
| Kitimat | 2024-25 | 1 to 3 | P0 | 24 | 33 | 33.33% | 0.00% | 58.33% | 0.00% |
| Kitimat | 2024-25 | 1 to 3 | P1 | 24 | 33 | 66.67% | 0.00% | 95.83% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | P0 | 16 | 22 | 37.50% | 0.00% | 93.75% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | P1 | 16 | 22 | 81.25% | 0.00% | 93.75% | 0.00% |
| Kitimat | 2025-26 | 1 to 3 | P0 | 54 | 57 | 16.67% | 0.00% | 55.56% | 0.00% |
| Kitimat | 2025-26 | 1 to 3 | P1 | 54 | 57 | 59.26% | 0.00% | 92.59% | 1.75% |
| Kitimat | 2025-26 | 4 to 5 | P0 | 36 | 38 | 16.67% | 0.00% | 50.00% | 0.00% |
| Kitimat | 2025-26 | 4 to 5 | P1 | 36 | 38 | 66.67% | 0.00% | 88.89% | 7.89% |
| Terrace A | Both | 1 to 3 | P0 | 108 | 225 | 42.59% | 0.00% | 92.59% | 0.89% |
| Terrace A | Both | 1 to 3 | P1 | 108 | 225 | 87.96% | 0.89% | 100.00% | 6.22% |
| Terrace A | Both | 4 to 5 | P0 | 72 | 150 | 61.11% | 0.00% | 94.44% | 6.67% |
| Terrace A | Both | 4 to 5 | P1 | 72 | 150 | 83.33% | 2.00% | 100.00% | 14.00% |
| Terrace A | 2024-25 | 1 to 3 | P0 | 36 | 102 | 33.33% | 0.00% | 91.67% | 0.98% |
| Terrace A | 2024-25 | 1 to 3 | P1 | 36 | 102 | 80.56% | 0.00% | 100.00% | 3.92% |
| Terrace A | 2024-25 | 4 to 5 | P0 | 24 | 68 | 66.67% | 0.00% | 95.83% | 7.35% |
| Terrace A | 2024-25 | 4 to 5 | P1 | 24 | 68 | 83.33% | 0.00% | 100.00% | 10.29% |
| Terrace A | 2025-26 | 1 to 3 | P0 | 72 | 123 | 47.22% | 0.00% | 93.06% | 0.81% |
| Terrace A | 2025-26 | 1 to 3 | P1 | 72 | 123 | 91.67% | 1.63% | 100.00% | 8.13% |
| Terrace A | 2025-26 | 4 to 5 | P0 | 48 | 82 | 58.33% | 0.00% | 93.75% | 6.10% |
| Terrace A | 2025-26 | 4 to 5 | P1 | 48 | 82 | 83.33% | 3.66% | 100.00% | 17.07% |

## Wet-bulb threshold sweep (report only)

Snow at or below the first cutoff, rain at or above the second. Only 0.5/1.5 °C (32.9/34.7 °F) was registered for the decision.

| Station | Winter | Leads | Method | Snow trials | Rain trials | Hit | False snow | Hit incl. mixed | False incl. mixed |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| Kitimat | Both | 1 to 3 | 0.0/1.0 °C | 78 | 90 | 56.41% | 0.00% | 83.33% | 0.00% |
| Kitimat | Both | 1 to 3 | 0.5/1.5 °C | 78 | 90 | 61.54% | 0.00% | 93.59% | 1.11% |
| Kitimat | Both | 1 to 3 | 1.0/2.0 °C | 78 | 90 | 75.64% | 0.00% | 97.44% | 8.89% |
| Kitimat | Both | 4 to 5 | 0.0/1.0 °C | 52 | 60 | 61.54% | 0.00% | 86.54% | 0.00% |
| Kitimat | Both | 4 to 5 | 0.5/1.5 °C | 52 | 60 | 71.15% | 0.00% | 90.38% | 5.00% |
| Kitimat | Both | 4 to 5 | 1.0/2.0 °C | 52 | 60 | 76.92% | 0.00% | 94.23% | 15.00% |
| Kitimat | 2024-25 | 1 to 3 | 0.0/1.0 °C | 24 | 33 | 62.50% | 0.00% | 83.33% | 0.00% |
| Kitimat | 2024-25 | 1 to 3 | 0.5/1.5 °C | 24 | 33 | 66.67% | 0.00% | 95.83% | 0.00% |
| Kitimat | 2024-25 | 1 to 3 | 1.0/2.0 °C | 24 | 33 | 75.00% | 0.00% | 100.00% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | 0.0/1.0 °C | 16 | 22 | 81.25% | 0.00% | 87.50% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | 0.5/1.5 °C | 16 | 22 | 81.25% | 0.00% | 93.75% | 0.00% |
| Kitimat | 2024-25 | 4 to 5 | 1.0/2.0 °C | 16 | 22 | 81.25% | 0.00% | 100.00% | 4.55% |
| Kitimat | 2025-26 | 1 to 3 | 0.0/1.0 °C | 54 | 57 | 53.70% | 0.00% | 83.33% | 0.00% |
| Kitimat | 2025-26 | 1 to 3 | 0.5/1.5 °C | 54 | 57 | 59.26% | 0.00% | 92.59% | 1.75% |
| Kitimat | 2025-26 | 1 to 3 | 1.0/2.0 °C | 54 | 57 | 75.93% | 0.00% | 96.30% | 14.04% |
| Kitimat | 2025-26 | 4 to 5 | 0.0/1.0 °C | 36 | 38 | 52.78% | 0.00% | 86.11% | 0.00% |
| Kitimat | 2025-26 | 4 to 5 | 0.5/1.5 °C | 36 | 38 | 66.67% | 0.00% | 88.89% | 7.89% |
| Kitimat | 2025-26 | 4 to 5 | 1.0/2.0 °C | 36 | 38 | 75.00% | 0.00% | 91.67% | 21.05% |
| Terrace A | Both | 1 to 3 | 0.0/1.0 °C | 108 | 225 | 80.56% | 0.00% | 100.00% | 2.67% |
| Terrace A | Both | 1 to 3 | 0.5/1.5 °C | 108 | 225 | 87.96% | 0.89% | 100.00% | 6.22% |
| Terrace A | Both | 1 to 3 | 1.0/2.0 °C | 108 | 225 | 96.30% | 1.78% | 100.00% | 19.56% |
| Terrace A | Both | 4 to 5 | 0.0/1.0 °C | 72 | 150 | 80.56% | 0.67% | 97.22% | 8.67% |
| Terrace A | Both | 4 to 5 | 0.5/1.5 °C | 72 | 150 | 83.33% | 2.00% | 100.00% | 14.00% |
| Terrace A | Both | 4 to 5 | 1.0/2.0 °C | 72 | 150 | 90.28% | 3.33% | 100.00% | 20.00% |
| Terrace A | 2024-25 | 1 to 3 | 0.0/1.0 °C | 36 | 102 | 80.56% | 0.00% | 100.00% | 0.98% |
| Terrace A | 2024-25 | 1 to 3 | 0.5/1.5 °C | 36 | 102 | 80.56% | 0.00% | 100.00% | 3.92% |
| Terrace A | 2024-25 | 1 to 3 | 1.0/2.0 °C | 36 | 102 | 88.89% | 0.00% | 100.00% | 15.69% |
| Terrace A | 2024-25 | 4 to 5 | 0.0/1.0 °C | 24 | 68 | 83.33% | 0.00% | 95.83% | 8.82% |
| Terrace A | 2024-25 | 4 to 5 | 0.5/1.5 °C | 24 | 68 | 83.33% | 0.00% | 100.00% | 10.29% |
| Terrace A | 2024-25 | 4 to 5 | 1.0/2.0 °C | 24 | 68 | 87.50% | 1.47% | 100.00% | 16.18% |
| Terrace A | 2025-26 | 1 to 3 | 0.0/1.0 °C | 72 | 123 | 80.56% | 0.00% | 100.00% | 4.07% |
| Terrace A | 2025-26 | 1 to 3 | 0.5/1.5 °C | 72 | 123 | 91.67% | 1.63% | 100.00% | 8.13% |
| Terrace A | 2025-26 | 1 to 3 | 1.0/2.0 °C | 72 | 123 | 100.00% | 3.25% | 100.00% | 22.76% |
| Terrace A | 2025-26 | 4 to 5 | 0.0/1.0 °C | 48 | 82 | 79.17% | 1.22% | 97.92% | 8.54% |
| Terrace A | 2025-26 | 4 to 5 | 0.5/1.5 °C | 48 | 82 | 83.33% | 3.66% | 100.00% | 17.07% |
| Terrace A | 2025-26 | 4 to 5 | 1.0/2.0 °C | 48 | 82 | 91.67% | 4.88% | 100.00% | 23.17% |

## Readings

- Climate days run from 06 UTC through 05 UTC the next day. No chance gate. Pooled rates count date and lead pairs. Checks use unrounded fractions.
- Kitimat uses ECCC MEAN_TEMPERATURE and next morning minus this morning, with falls counting as no rise. Missing readings never count as zero. Terrace A requires an explicit zero for the opposite type. Other wet means excluded days with at least 1 mm (0.04 in) of precipitation.
- P0 needs 20 hours each of precipitation and snow per wet model. With no usable share, use the shipped mean of forecast high and low (each rounded to tenths), snow at or below 0 °C (32 °F), rain at or above 2 °C (35.6 °F).
- P1 uses each available high or low fix (10 verified days minimum in 30, ending lead + 1 days back). Omit models without a fix from temperature. RH and precipitation use independent available-model medians. Use Stull (2011) directly, including at saturation, without clipping. Missing wet-bulb hours have no weight. If no hour reaches 0.1 mm (0.004 in), weight hours equally.

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
