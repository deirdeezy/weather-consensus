# FAIL for T120

Mark | Result | Limit | Verdict
:---|:---|:---|:---
1. Closer | -13.666%, 95% interval [-0.51644, -0.28976] mm | at least 2% lower and upper end below zero | PASS
2. Kitimat and Terrace | -13.383%, -21.118% | both at or below 0% | PASS
3. Total | Kitimat 1.3053 to 1.0406, 6/6 closer | nearer 1 at Kitimat and at least 4/6 | PASS
4. Heavy | +7.645%, under half +7.752 points | at most +2% and +2 percentage points | FAIL
5. Cold | -3.099%, ratio 1.0104 to 0.8141 | at most +2%, ratio at least 0.90 unless shipped below 0.90 | FAIL
6. No place hurt | worst yuma +4.571%, Yuma 10 wet days | at most +2% each, Yuma counts from 10 wet days | FAIL
7. Root mean square | 6.00036 to 5.74843 mm | no increase | PASS

Across 10,845 forecasts at the six main places, the average absolute miss went from 2.854 mm (0.112 in) to 2.464 mm (0.097 in). T120 adjusts the shipped amount using the previous 120 days of available history. On heavy days the share forecast below half the measured amount went from 12.40% to 20.16%. Nothing ships.

## Holdout by place and lead

Each cell gives shipped / T120 absolute miss (mm), shipped / T120 forecast-to-gauge total ratio, then row count. Leads 6 and 7 and Burnaby are report only.

Place | Lead 1 | Lead 2 | Lead 3 | Lead 4 | Lead 5 | Lead 6 | Lead 7
:---|:---|:---|:---|:---|:---|:---|:---
kitimat | 2.492/2.055, 1.297/1.008, 302 | 2.879/2.460, 1.290/1.036, 302 | 3.496/2.778, 1.373/1.044, 302 | 3.878/3.442, 1.345/1.087, 302 | 3.834/3.625, 1.221/1.027, 302 | 4.484/4.093, 1.257/1.042, 302 | 4.810/4.576, 1.216/1.055, 302
terrace | 3.049/2.205, 1.357/0.881, 138 | 3.126/2.394, 1.330/0.868, 138 | 3.357/2.562, 1.345/0.853, 138 | 3.863/3.127, 1.428/0.877, 138 | 4.042/3.466, 1.359/0.910, 138 | 4.828/3.848, 1.377/0.855, 138 | 4.972/4.113, 1.339/0.883, 138
squamish | 2.990/2.855, 1.061/0.977, 435 | 3.515/3.126, 1.151/0.935, 435 | 4.023/3.625, 1.150/0.948, 435 | 4.647/4.295, 1.109/0.933, 435 | 4.928/4.796, 1.006/0.943, 435 | 5.865/5.739, 0.979/0.943, 435 | 6.714/6.627, 0.952/0.935, 435
powell-river | 1.691/1.450, 1.252/1.002, 435 | 2.045/1.640, 1.338/1.013, 435 | 2.350/1.967, 1.356/1.031, 435 | 2.646/2.257, 1.346/1.018, 435 | 2.627/2.510, 1.231/1.038, 435 | 2.958/2.918, 1.203/1.066, 435 | 3.413/3.191, 1.218/1.011, 435
victoria | 1.198/1.130, 1.202/1.097, 429 | 1.317/1.292, 1.158/1.078, 429 | 1.597/1.533, 1.178/1.094, 429 | 1.868/1.719, 1.293/1.093, 429 | 1.971/1.877, 1.185/1.082, 429 | 2.240/2.216, 1.139/1.046, 429 | 2.391/2.323, 1.156/1.045, 429
vancouver | 2.211/1.662, 1.421/1.053, 430 | 2.838/1.977, 1.525/1.056, 430 | 3.184/2.294, 1.578/1.068, 430 | 3.316/2.505, 1.572/1.067, 430 | 3.438/2.824, 1.449/1.071, 430 | 3.758/3.358, 1.388/1.088, 430 | 4.489/3.643, 1.545/1.075, 430
ottawa | 1.752/1.614, 1.134/0.987, 422 | 1.957/1.802, 1.151/0.969, 422 | 2.118/2.029, 1.100/0.959, 422 | 2.411/2.289, 1.050/0.915, 422 | 2.708/2.669, 0.968/0.922, 422 | 2.946/2.964, 0.957/0.957, 422 | 3.099/3.180, 0.904/0.959, 422
yuma | 0.164/0.172, 1.213/1.271, 423 | 0.205/0.225, 1.326/1.478, 421 | 0.219/0.227, 1.306/1.314, 422 | 0.277/0.278, 1.570/1.474, 423 | 0.322/0.340, 1.600/1.527, 421 | 0.364/0.367, 1.192/1.188, 421 | 0.368/0.373, 1.166/1.202, 419
burnaby | 2.320/1.635, 1.450/1.074, 430 | 2.718/1.882, 1.505/1.079, 430 | 3.009/2.242, 1.521/1.092, 430 | 3.076/2.467, 1.489/1.091, 430 | 3.268/2.782, 1.401/1.112, 430 | 3.469/3.285, 1.293/1.112, 430 | 3.769/3.556, 1.244/1.077, 430

## Report only

Main six, leads 1 to 5. The same measures appear below.

Month | Miss (mm), ratio, n
:---|:---
2025-10 | 3.374/2.843, 1.294/1.032, 620
2025-11 | 4.441/3.684, 1.335/1.048, 600
2025-12 | 5.103/5.082, 0.976/0.790, 605
2026-01 | 3.820/3.341, 1.197/1.011, 765
2026-02 | 2.953/2.781, 1.168/1.009, 690
2026-03 | 4.180/3.504, 1.429/1.239, 770
2026-04 | 1.208/1.036, 1.540/1.293, 750
2026-05 | 1.303/0.954, 2.273/1.731, 775
2026-06 | 1.073/0.834, 1.538/1.070, 740
2026-07 | 1.572/1.268, 1.335/0.879, 780
2026-08 | 1.364/1.165, 1.359/0.914, 930
2026-09 | 2.523/2.317, 1.155/0.830, 900
2026-10 | 2.223/1.849, 1.343/1.055, 910
2026-11 | 5.313/4.327, 1.338/1.036, 745
2026-12 | 5.562/4.927, 1.077/0.789, 265

Unchosen methods are ineligible. Main six, leads 1 to 5.

Method | Absolute miss (mm) | Root mean square (mm) | Ratio
:---|---:|---:|---:
T60 | 2.4890 | 5.7081 | 1.0180
S60 | 2.5077 | 5.7088 | 1.0461
S120 | 2.4732 | 5.7233 | 1.0288

Kitimat morning lead 1, 4 to 17 Dec 2026, 14/14 pairs. Shipped 319.000 mm (12.559 in), gauge 222.000 mm (8.740 in). T120 319.000 mm (12.559 in). Prior morning pairs ranged from 5 to 18. Below 20 pairs the factor stays 1.

Missing gauge days after warm-up in the overlapping records, counted once per place.

Place | Development | Holdout | Scored holdout dates
:---|---:|---:|:---
kitimat | n/a | 2 | 2025-12-31 to 2026-10-30
terrace | n/a | 3 | 2026-07-31 to 2026-12-17
squamish | 15 | 0 | 2025-10-01 to 2026-12-09
powell-river | 8 | 0 | 2025-10-01 to 2026-12-09
victoria | 20 | 6 | 2025-10-01 to 2026-12-09
vancouver | 15 | 5 | 2025-10-01 to 2026-12-09
ottawa | n/a | 13 | 2025-10-01 to 2026-12-09
yuma | n/a | 0 | 2025-10-01 to 2026-12-02
burnaby | n/a | 5 | 2025-10-01 to 2026-12-09

## Limits

Gauges can catch too little in wind and snow. Some apparent overforecasting may come from the gauge. Burnaby shares Vancouver’s gauge. The live dates prompted the study and never affect the verdict.

Warm-up uses the first 60 calendar days of overlapping records. Cold uses the reported station mean at or below 1 °C (33.8 °F). Heavy begins at 20 mm (0.8 in), Yuma wet days at 1 mm (0.04 in). Miss changes compare absolute errors unless marked root mean square. Bootstrap draws use NumPy default_rng(0) and linear percentiles. Decisions use unrounded values.
