# PASS for 5/15 ordinary

Mark | Result | Verdict
:---|:---|:---
1. Closer | -5.111%, 95% interval [-0.12650, -0.08326] mm ([-0.00498, -0.00328] in) | PASS
2. Both winters | 2024-25 -4.941%, 2025-26 -5.264% | PASS
3. Total | 1.3026 to 1.2221, 9/11 closer | PASS
4. Heavy | +1.156%, under half +1.205 points | PASS
5. Cold | -0.294%, ratio 0.9922 to 0.9840 | PASS
6. No station hurt | Worst of 11 is FORT ST. JOHN A -0.008% | PASS
7. Root mean square | 4.067 mm (0.160 in) to 4.001 mm (0.158 in) | PASS

Across 16,535 winter forecasts, the average miss went from 2.032 mm (0.080 in) to 1.928 mm (0.076 in). The correction reduces amounts less as forecasts get wetter or colder. Owner approval is required before any app change.

## Development

Miss is the main six mean absolute error in mm. Changes are percentages except under half (percentage points). Worst includes all eight places.

Candidate | Miss | Kitimat | Terrace | Heavy | Under half | Cold | Cold ratio | Worst | Qualifies
:---|---:|---:|---:|---:|---:|---:|---:|---:|:---
5/15 all | 2.44045 | -5.274 | -9.075 | +0.916 | +0.188 | -1.439 | 1.1254 | -2.883 | Yes
5/15 ordinary | 2.43317 | -6.782 | -10.023 | +0.825 | +0.188 | -1.371 | 1.1257 | -1.450 | Yes
10/20 all | 2.38151 | -7.620 | -12.996 | +2.633 | +1.596 | -2.072 | 1.1187 | -2.788 | No
10/20 ordinary | 2.37112 | -9.711 | -13.753 | +2.477 | +1.690 | -1.888 | 1.1206 | -1.669 | No
15/30 all | 2.30586 | -10.143 | -15.015 | +7.253 | +4.789 | -2.395 | 1.1048 | -2.536 | No
15/30 ordinary | 2.29363 | -12.654 | -14.954 | +7.284 | +5.070 | -2.386 | 1.1047 | -1.385 | No

Kitimat development (1,510 rows)

Method | Mean absolute miss (mm) | Total ratio
:---|---:|---:
shipped | 3.3157 | 1.3053
5/15 all | 3.1408 | 1.2424
5/15 ordinary | 3.0908 | 1.2271
10/20 all | 3.0630 | 1.2067
10/20 ordinary | 2.9937 | 1.1785
15/30 all | 2.9794 | 1.1660
15/30 ordinary | 2.8961 | 1.1317

## Fresh results by station and lead

Each cell gives shipped / corrected mean absolute miss (mm), total ratios and row count.

Station | All | 1 | 2 | 3 | 4 | 5
:---|---:|---:|---:|---:|---:|---:
All | 2.032/1.928, 1.303/1.222, 16535 | 1.484/1.390, 1.254/1.177, 3307 | 1.802/1.688, 1.322/1.234, 3307 | 2.062/1.932, 1.354/1.258, 3307 | 2.423/2.299, 1.388/1.298, 3307 | 2.387/2.329, 1.195/1.144, 3307
ABBOTSFORD A | 4.052/3.898, 1.235/1.176, 1495 | 2.668/2.568, 1.154/1.106, 299 | 3.508/3.350, 1.245/1.181, 299 | 4.247/4.043, 1.287/1.218, 299 | 4.967/4.749, 1.318/1.244, 299 | 4.871/4.780, 1.172/1.132, 299
COMOX A | 3.135/3.014, 1.249/1.187, 1505 | 2.356/2.306, 1.210/1.165, 301 | 2.589/2.463, 1.247/1.179, 301 | 3.155/2.943, 1.318/1.223, 301 | 3.830/3.647, 1.351/1.284, 301 | 3.747/3.712, 1.120/1.086, 301
CRANBROOK A | 0.736/0.719, 1.273/1.232, 1505 | 0.553/0.531, 1.345/1.297, 301 | 0.699/0.678, 1.378/1.337, 301 | 0.723/0.712, 1.300/1.272, 301 | 0.835/0.822, 1.253/1.202, 301 | 0.868/0.851, 1.087/1.050, 301
FORT NELSON A | 0.722/0.722, 0.900/0.900, 1500 | 0.591/0.591, 0.947/0.947, 300 | 0.602/0.602, 0.900/0.900, 300 | 0.675/0.675, 0.849/0.849, 300 | 0.808/0.807, 0.933/0.933, 300 | 0.936/0.935, 0.873/0.873, 300
FORT ST. JOHN A | 0.945/0.945, 0.844/0.841, 1510 | 0.665/0.667, 0.834/0.831, 302 | 0.771/0.772, 0.842/0.837, 302 | 0.953/0.953, 0.885/0.882, 302 | 1.100/1.099, 0.912/0.910, 302 | 1.239/1.237, 0.747/0.745, 302
KAMLOOPS A | 0.804/0.692, 1.891/1.495, 1505 | 0.633/0.534, 1.795/1.444, 301 | 0.790/0.660, 2.055/1.584, 301 | 0.870/0.713, 2.060/1.554, 301 | 0.891/0.791, 1.952/1.579, 301 | 0.837/0.764, 1.596/1.314, 301
PENTICTON A | 1.180/0.978, 1.741/1.344, 1510 | 1.022/0.812, 1.690/1.281, 302 | 1.116/0.902, 1.782/1.336, 302 | 1.186/0.969, 1.837/1.396, 302 | 1.366/1.108, 1.870/1.421, 302 | 1.208/1.098, 1.524/1.287, 302
PORT HARDY A | 3.918/3.761, 1.282/1.218, 1505 | 2.914/2.740, 1.272/1.210, 301 | 3.334/3.156, 1.271/1.199, 301 | 3.764/3.550, 1.299/1.217, 301 | 4.778/4.628, 1.356/1.292, 301 | 4.797/4.730, 1.209/1.170, 301
VANCOUVER INTL A | 3.817/3.504, 1.664/1.525, 1505 | 2.725/2.430, 1.495/1.350, 301 | 3.830/3.463, 1.732/1.581, 301 | 4.084/3.748, 1.766/1.621, 301 | 4.445/4.108, 1.792/1.659, 301 | 4.001/3.769, 1.534/1.415, 301
VICTORIA INTL A | 2.159/2.096, 1.214/1.149, 1510 | 1.467/1.394, 1.196/1.127, 302 | 1.797/1.736, 1.227/1.161, 302 | 2.150/2.070, 1.257/1.187, 302 | 2.666/2.567, 1.304/1.195, 302 | 2.717/2.715, 1.084/1.076, 302
WILLIAMS LAKE A | 0.879/0.877, 1.298/1.285, 1485 | 0.724/0.719, 1.373/1.351, 297 | 0.791/0.789, 1.382/1.375, 297 | 0.879/0.878, 1.295/1.280, 297 | 0.969/0.967, 1.312/1.292, 297 | 1.032/1.032, 1.129/1.127, 297

## Report only

Method | Miss (mm) | RMS (mm) | Ratio | Heavy miss (mm) | Cold miss (mm) | g below 1 | Mean g
:---|---:|---:|---:|---:|---:|---:|---:
shipped | 2.0316 | 4.0670 | 1.3026 | 9.1418 | 0.7707 | n/a | n/a
5/15 ordinary | 1.9278 | 4.0006 | 1.2221 | 9.2475 | 0.7685 | 42.83% | 0.91433
5/15 all (not eligible) | 1.9225 | 3.9953 | 1.2193 | 9.2462 | 0.7687 | 46.39% | 0.91164
10/20 all (not eligible) | 1.8795 | 3.9441 | 1.1785 | 9.4966 | 0.7687 | 48.85% | 0.90162
10/20 ordinary (not eligible) | 1.8876 | 3.9538 | 1.1838 | 9.4646 | 0.7683 | 46.32% | 0.90501
15/30 all (not eligible) | 1.8272 | 3.8515 | 1.1331 | 10.1651 | 0.7686 | 51.27% | 0.89451
15/30 ordinary (not eligible) | 1.8330 | 3.8586 | 1.1399 | 10.0818 | 0.7684 | 50.21% | 0.89804
T120 (not eligible) | 1.7608 | 3.6763 | 1.0678 | 11.0109 | 0.7663 | n/a | n/a

At 40 mm (1.6 in) or more (45 rows), mean absolute miss went from 18.899 mm (0.744 in) to 18.905 mm (0.744 in).

Fresh station mean uses the midpoint of recorded high and low. The interval samples seven-day blocks from both winters together, including short final blocks. Mean g includes dry forecasts. Each winter starts with its own August warm-up.

## Limits

Development uses version one's dates and warm-up, with all eight places counted. Gauges can catch too little in wind and snow. The fresh set covers winter only. Two or three stations share weather with development places. The snow study already showed generally high model totals there. No correction had been tested there.

Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.
