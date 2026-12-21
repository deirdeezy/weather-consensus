# BCWIDE2 station test

## Fixed before DEV scoring

Use BCWIDE1 eligibility, dates, model pool, climate days, missing runs, warm-up and verified history unchanged. Read data/archive/replay and cached ECCC truth only. BCWIDE1 already evaluated the shipped method on these stations. HOLDOUT is unseen for this adjustment only. This autumn test covers the temperature marks below, only part of Gate A.

Within each BCWIDE1 group reserve DEV places first for Kitimat, Squamish and the four fresh VALLEY1 stations. Terrace A is absent. Fill to half rounded down by ascending SHA256 of the exact station ID encoded as UTF-8. Freeze membership in split.json.

Group | DEV | HOLDOUT
:---|---:|---:
Coast | 20 | 20
Inland | 17 | 17
North | 6 | 7
Total | 43 | 44

Keep shipped weights, eligibility and highs. For lows on leads 1 to 5, R is the weighted raw forecast and S the shipped consensus. Apply R + k × (S minus R). In tie order, half uses k = 0.5, three_quarters uses 0.75 and half_cooling uses 0.5 when S < R and 1 otherwise. Later leads stay shipped.

Select on DEV lows by most marks passed, then most eligible stations beating Plain, then lowest pooled mean absolute error (MAE), then listed order. Freeze before opening HOLDOUT. Never reselect on HOLDOUT.

## Decision on HOLDOUT

Require all five marks for highs and separately all five for lows. Pool station, date and lead rows on leads 1 to 5 where shipped and truth exist. Plain averages available raw forecasts.

1. MAE at least 10% below Plain and the entire 95% interval for weighted minus Plain below zero. Reuse BCWIDE1 calendar blocks of 7 target days from the first scored date across stations and leads, 1,000 draws with replacement using numpy default_rng(0), percentiles 2.5 and 97.5.
2. Strictly beat Plain at 75% or more of stations with at least 20 distinct scored dates.
3. At most 5% of those stations have MAE over 10% worse than Plain.
4. Strictly beat Plain on each of leads 1, 3 and 5.
5. Pooled MAE strictly below each raw model's own MAE on its available scored rows. Missing models fail this mark.

Report first place against all raw models by the same strict comparison at eligible stations. Report group and lead results, lean (forecast minus observed), share within 2 C (3.6 F) and raw model misses. DEV uses identical metrics for description only.

## Frozen after DEV scoring

Frozen winner: half_cooling. Keep warming intact and halve only net cooling on lows for leads 1 to 5. Apply the same rule in every group. No valley override.

DEV lows had 11,027 scored rows and Plain MAE of 1.640 C (2.952 F).

Candidate | Marks | Better stations | MAE | Reduction
:---|---:|---:|---:|---:
half | 5/5 | 41/43 | 1.370 C (2.465 F) | 16.48%
three_quarters | 5/5 | 39/43 | 1.355 C (2.439 F) | 17.37%
half_cooling | 5/5 | 41/43 | 1.358 C (2.445 F) | 17.18%

Station wins put half and half_cooling ahead of three_quarters. The lower pooled MAE broke the tie.
