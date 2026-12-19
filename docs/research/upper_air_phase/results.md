# Verdict: FAIL

Chosen challenger from development: U(0.5,-2) (a = 0.5 C (32.9 F), b = -2.0 C (28.4 F)).

Mark | Needed | Got | Verdict
:---|:---|:---|:---
0. Enough data | 150+ rain and 150+ snow hours, each from 6+ stations and 15+ dates | rain 840 (16 stns, 29 dates); snow 390 (9 stns, 17 dates) | PASS
1. Score gain | score >= +3.0 pts over P and 95% CI > 0 | 79.18 to 78.03 (-1.15 pts), 95% CI [-3.27, +0.76] pts | FAIL
2. Rain and snow shares | neither rain nor snow share more than 2.0 pts below P | rain 90.54% to 92.86% (+2.32 pts); snow 67.82% to 63.21% (-4.62 pts) | FAIL
3. Each day ahead | score no lower than P on each of day 1, day 2 and day 3 | day 1: -1.16 pts, day 2: -1.52 pts, day 3: -0.76 pts | FAIL
4. No station hurt | no station with 20+ rain and 20+ snow rows loses > 5.0 pts | worst of 6: Bella Coola (1060845) -9.52 pts | FAIL
5. Changed words | (changed to right) / (changed to right + changed from right) >= 0.65, mixed left out | 17/27 (63.0%), 33 mixed left out | FAIL

## Report only: each station and day ahead

Station | Day | Rain rows | Snow rows | P score | U score | Diff (pts)
:---|---:|---:|---:|---:|---:|---:
Campbell River (1021267) | All | 30 | 0 | n/a | n/a | n/a
Campbell River (1021267) | 1 | 10 | 0 | n/a | n/a | n/a
Campbell River (1021267) | 2 | 10 | 0 | n/a | n/a | n/a
Campbell River (1021267) | 3 | 10 | 0 | n/a | n/a | n/a
Comox (1021830) | All | 3 | 0 | n/a | n/a | n/a
Comox (1021830) | 1 | 1 | 0 | n/a | n/a | n/a
Comox (1021830) | 2 | 1 | 0 | n/a | n/a | n/a
Comox (1021830) | 3 | 1 | 0 | n/a | n/a | n/a
Port Hardy (1026271) | All | 9 | 0 | n/a | n/a | n/a
Port Hardy (1026271) | 1 | 3 | 0 | n/a | n/a | n/a
Port Hardy (1026271) | 2 | 3 | 0 | n/a | n/a | n/a
Port Hardy (1026271) | 3 | 3 | 0 | n/a | n/a | n/a
Powell River (1046395) | All | 6 | 0 | n/a | n/a | n/a
Powell River (1046395) | 1 | 2 | 0 | n/a | n/a | n/a
Powell River (1046395) | 2 | 2 | 0 | n/a | n/a | n/a
Powell River (1046395) | 3 | 2 | 0 | n/a | n/a | n/a
Masset (1054921) | All | 3 | 3 | 75.00 | 75.00 | +0.00
Masset (1054921) | 1 | 1 | 1 | 75.00 | 75.00 | +0.00
Masset (1054921) | 2 | 1 | 1 | 75.00 | 75.00 | +0.00
Masset (1054921) | 3 | 1 | 1 | 75.00 | 75.00 | +0.00
Sandspit (1057052) | All | 12 | 0 | n/a | n/a | n/a
Sandspit (1057052) | 1 | 4 | 0 | n/a | n/a | n/a
Sandspit (1057052) | 2 | 4 | 0 | n/a | n/a | n/a
Sandspit (1057052) | 3 | 4 | 0 | n/a | n/a | n/a
Bella Coola (1060845) | All | 165 | 21 | 73.59 | 64.07 | -9.52
Bella Coola (1060845) | 1 | 55 | 7 | 71.36 | 67.79 | -3.57
Bella Coola (1060845) | 2 | 55 | 7 | 77.60 | 63.31 | -14.29
Bella Coola (1060845) | 3 | 55 | 7 | 71.82 | 61.10 | -10.71
Abbotsford (1100031) | All | 39 | 0 | n/a | n/a | n/a
Abbotsford (1100031) | 1 | 13 | 0 | n/a | n/a | n/a
Abbotsford (1100031) | 2 | 13 | 0 | n/a | n/a | n/a
Abbotsford (1100031) | 3 | 13 | 0 | n/a | n/a | n/a
Hope (1113542) | All | 105 | 6 | 49.05 | 47.86 | -1.19
Hope (1113542) | 1 | 35 | 2 | 49.29 | 48.57 | -0.71
Hope (1113542) | 2 | 35 | 2 | 48.57 | 47.86 | -0.71
Hope (1113542) | 3 | 35 | 2 | 49.29 | 47.14 | -2.14
Lytton (1114738) | All | 54 | 0 | n/a | n/a | n/a
Lytton (1114738) | 1 | 18 | 0 | n/a | n/a | n/a
Lytton (1114738) | 2 | 18 | 0 | n/a | n/a | n/a
Lytton (1114738) | 3 | 18 | 0 | n/a | n/a | n/a
Kelowna (1123939) | All | 96 | 48 | 78.65 | 82.03 | +3.39
Kelowna (1123939) | 1 | 32 | 16 | 76.56 | 77.34 | +0.78
Kelowna (1123939) | 2 | 32 | 16 | 80.47 | 83.59 | +3.12
Kelowna (1123939) | 3 | 32 | 16 | 78.91 | 85.16 | +6.25
Penticton (1126146) | All | 54 | 63 | 69.31 | 68.92 | -0.40
Penticton (1126146) | 1 | 18 | 21 | 62.50 | 62.50 | +0.00
Penticton (1126146) | 2 | 18 | 21 | 70.24 | 69.05 | -1.19
Penticton (1126146) | 3 | 18 | 21 | 75.20 | 75.20 | +0.00
Castlegar (1141456) | All | 99 | 54 | 81.65 | 72.52 | -9.13
Castlegar (1141456) | 1 | 33 | 18 | 78.91 | 68.69 | -10.23
Castlegar (1141456) | 2 | 33 | 18 | 84.47 | 74.12 | -10.35
Castlegar (1141456) | 3 | 33 | 18 | 81.57 | 74.75 | -6.82
Kamloops (1163781) | All | 81 | 18 | 85.80 | 86.11 | +0.31
Kamloops (1163781) | 1 | 27 | 6 | 95.83 | 95.83 | +0.00
Kamloops (1163781) | 2 | 27 | 6 | 79.17 | 79.17 | +0.00
Kamloops (1163781) | 3 | 27 | 6 | 82.41 | 83.33 | +0.93
Revelstoke (1176745) | All | 45 | 81 | 61.05 | 64.63 | +3.58
Revelstoke (1176745) | 1 | 15 | 27 | 60.93 | 66.67 | +5.74
Revelstoke (1176745) | 2 | 15 | 27 | 59.81 | 64.81 | +5.00
Revelstoke (1176745) | 3 | 15 | 27 | 62.41 | 62.41 | +0.00
Fort Nelson (1192946) | All | 39 | 96 | 91.67 | 99.36 | +7.69
Fort Nelson (1192946) | 1 | 13 | 32 | 92.31 | 100.00 | +7.69
Fort Nelson (1192946) | 2 | 13 | 32 | 92.31 | 100.00 | +7.69
Fort Nelson (1192946) | 3 | 13 | 32 | 90.38 | 98.08 | +7.69

## Report only: each model's 925 hPa temperature alone

Model | Rain rows | Snow rows | P score | U score | Diff (pts) | Rain (%) | Snow (%)
:---|---:|---:|---:|---:|---:|---:|---:
ecmwf_ifs | 840 | 390 | 79.18 | 71.91 | -7.26 | 93.57 | 50.26
ecmwf_aifs025_single | 840 | 390 | 79.18 | 78.54 | -0.64 | 92.08 | 65.00
gfs_seamless | 840 | 390 | 79.18 | 73.04 | -6.14 | 90.06 | 56.03
gem_seamless | 840 | 390 | 79.18 | 79.67 | +0.49 | 87.68 | 71.67
icon_seamless | 779 | 341 | 80.92 | 78.35 | -2.57 | 94.67 | 62.02
ukmo_seamless | 840 | 390 | 79.18 | 74.33 | -4.85 | 94.05 | 54.62
jma_seamless | 733 | 357 | 78.39 | 78.61 | +0.22 | 78.51 | 78.71
cma_grapes_global | 794 | 378 | 79.61 | 78.28 | -1.33 | 86.71 | 69.84
meteofrance_seamless | 840 | 390 | 79.18 | 70.24 | -8.94 | 97.02 | 43.46

## Report only: 12 and 14 Dec 2026 at Kitimat

Date | Day | Hours | P rain | P mixed | P snow | U rain | U mixed | U snow | Mean 2m temp | Mean wet-bulb | Mean 925 hPa temp
:---|---:|---:|---:|---:|---:|---:|---:|---:|:---|:---|:---
2026-12-12 | 1 | 24 | 1 | 3 | 20 | 1 | 0 | 23 | 0.7 C (33.3 F) | -0.2 C (31.7 F) | -2.4 C (27.8 F)
2026-12-12 | 2 | 24 | 1 | 5 | 18 | 1 | 3 | 20 | 0.7 C (33.3 F) | -0.2 C (31.7 F) | -2.2 C (28.0 F)
2026-12-12 | 3 | 24 | 1 | 3 | 20 | 1 | 2 | 21 | 0.2 C (32.3 F) | -0.6 C (31.0 F) | -2.3 C (27.9 F)
2026-12-14 | 1 | 24 | 23 | 1 | 0 | 23 | 1 | 0 | 3.2 C (37.8 F) | 2.9 C (37.1 F) | 0.7 C (33.3 F)
2026-12-14 | 2 | 24 | 20 | 4 | 0 | 20 | 4 | 0 | 3.5 C (38.3 F) | 3.1 C (37.5 F) | 1.0 C (33.9 F)
2026-12-14 | 3 | 24 | 17 | 7 | 0 | 17 | 7 | 0 | 3.2 C (37.8 F) | 2.8 C (37.0 F) | 0.8 C (33.4 F)

## Development

Baseline P: score 67.00 (rain 73.45%, snow 60.56%, 612 rain rows, 393 snow rows). Choice: U(0.5,-2).

Candidate | a | b | Score | Diff (pts) | Rain (%) | Rain diff | Snow (%) | Snow diff | Qualifies
:---|:---|:---|---:|---:|---:|---:|---:|---:|:---
U(0.5,-4) | 0.5 C (32.9 F) | -4.0 C (24.8 F) | 71.74 | +4.74 | 82.92 | +9.48 | 60.56 | +0.00 | Yes
U(0.5,-3) | 0.5 C (32.9 F) | -3.0 C (26.6 F) | 71.81 | +4.80 | 82.92 | +9.48 | 60.69 | +0.13 | Yes
U(0.5,-2) (chosen) | 0.5 C (32.9 F) | -2.0 C (28.4 F) | 72.43 | +5.42 | 82.52 | +9.07 | 62.34 | +1.78 | Yes
U(0.5,never) | 0.5 C (32.9 F) | never | 71.74 | +4.74 | 82.92 | +9.48 | 60.56 | +0.00 | Yes
U(1,-4) | 1.0 C (33.8 F) | -4.0 C (24.8 F) | 70.64 | +3.64 | 80.72 | +7.27 | 60.56 | +0.00 | Yes
U(1,-3) | 1.0 C (33.8 F) | -3.0 C (26.6 F) | 70.70 | +3.70 | 80.72 | +7.27 | 60.69 | +0.13 | Yes
U(1,-2) | 1.0 C (33.8 F) | -2.0 C (28.4 F) | 71.33 | +4.32 | 80.31 | +6.86 | 62.34 | +1.78 | Yes
U(1,never) | 1.0 C (33.8 F) | never | 70.64 | +3.64 | 80.72 | +7.27 | 60.56 | +0.00 | Yes
U(1.5,-4) | 1.5 C (34.7 F) | -4.0 C (24.8 F) | 68.72 | +1.72 | 76.88 | +3.43 | 60.56 | +0.00 | Yes
U(1.5,-3) | 1.5 C (34.7 F) | -3.0 C (26.6 F) | 68.78 | +1.78 | 76.88 | +3.43 | 60.69 | +0.13 | Yes
U(1.5,-2) | 1.5 C (34.7 F) | -2.0 C (28.4 F) | 69.41 | +2.40 | 76.47 | +3.02 | 62.34 | +1.78 | Yes
U(1.5,never) | 1.5 C (34.7 F) | never | 68.72 | +1.72 | 76.88 | +3.43 | 60.56 | +0.00 | Yes
U(2,-4) | 2.0 C (35.6 F) | -4.0 C (24.8 F) | 67.70 | +0.69 | 74.84 | +1.39 | 60.56 | +0.00 | Yes
U(2,-3) | 2.0 C (35.6 F) | -3.0 C (26.6 F) | 67.76 | +0.76 | 74.84 | +1.39 | 60.69 | +0.13 | Yes
U(2,-2) | 2.0 C (35.6 F) | -2.0 C (28.4 F) | 68.38 | +1.38 | 74.43 | +0.98 | 62.34 | +1.78 | Yes
U(2,never) | 2.0 C (35.6 F) | never | 67.70 | +0.69 | 74.84 | +1.39 | 60.56 | +0.00 | Yes

## Report only: score with stations above 500 m

0 fresh stations had elevation above 500 m (1,640 ft).

## Report only: excluded fresh truth hours

Category | Hours
:---|---:
mixed | 7
freezing | 201
ice_pellets | 0
ice | 0
na | 18422
missing | 0
other | 6174
temp_out_of_range | 5901

## Limits

One autumn only (1 Oct to 18 Dec 2026) and BC stations only, elevation 500 m (1,640 ft) or less. No habit fix for P or U. Near-freezing filter keeps station temperatures from -1.0 C (30.2 F) to 3.0 C (37.4 F). Block bootstrap keeps 3-day blocks from 1 Oct 2026 together across stations (1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles). Temperature differences in F are C x 1.8 with no +32 offset. Decisions use unrounded values.

Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.
