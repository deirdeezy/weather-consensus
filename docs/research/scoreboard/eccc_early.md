# Against ECCC's official forecast: early look, 25 Dec 2026 (run by `backend/scripts/eccc_compare.py`)

Morning issues, 6 BC places (Terrace has no paired station days yet), 28 Nov to 24 Dec 2026 at Kitimat and from mid-December elsewhere. Average miss in °C; differences are ours minus ECCC with 95% intervals by whole days. ECCC writes one forecast for a city in whole degrees and we tune to the scoring station, which favours us, most of all at Vancouver and Burnaby (Vancouver Harbour station). 11 days at the south coast places prove little.

```
{'morning': 1079, 'evening': 1038} {True: 1469, False: 648}
ALL d1 | high: n83 ours 0.93 (rounded 0.96) ECCC 1.68 diff [-1.1  -0.46] in2 89/65% | low: n83 ours 0.97 (rounded 1.03) ECCC 1.43 diff [-0.74 -0.18] in2 88/71% | wet/dry n82 ours 89% ECCC 84% (stated 40)
ALL d2 | high: n77 ours 0.93 (rounded 0.97) ECCC 1.76 diff [-1.28 -0.48] in2 87/60% | low: n77 ours 1.15 (rounded 1.21) ECCC 1.46 diff [-0.6  -0.04] in2 82/75% | wet/dry n76 ours 88% ECCC 82% (stated 29)
ALL d3 | high: n71 ours 1.02 (rounded 1.07) ECCC 2.17 diff [-1.61 -0.74] in2 90/48% | low: n71 ours 1.21 (rounded 1.24) ECCC 1.47 diff [-0.58  0.04] in2 80/76% | wet/dry n70 ours 87% ECCC 83% (stated 20)
ALL d5 | high: n59 ours 1.13 (rounded 1.13) ECCC 2.99 diff [-2.91 -1.2 ] in2 85/29% | low: n59 ours 1.33 (rounded 1.35) ECCC 2.07 diff [-1.27 -0.32] in2 81/54% | wet/dry n58 ours 83% ECCC 79% (stated 28)
kitimat d1 | high: n27 ours 0.87 (rounded 1.00) ECCC 1.96 diff [-1.57 -0.58] in2 100/52% | low: n27 ours 1.19 (rounded 1.18) ECCC 1.33 diff [-0.62  0.32] in2 78/85% | wet/dry n27 ours 93% ECCC 85% (stated 9)
terrace d1 | high: 0 days | low: 0 days
victoria d1 | high: n11 ours 0.86 (rounded 0.85) ECCC 1.16 diff [-0.85  0.18] in2 91/91% | low: n11 ours 0.38 (rounded 0.45) ECCC 1.19 diff [-1.31 -0.33] in2 100/82% | wet/dry n10 ours 60% ECCC 60% (stated 8)
powell-river d1 | high: n12 ours 0.64 (rounded 0.76) ECCC 1.14 diff [-0.82 -0.15] in2 92/92% | low: n12 ours 0.83 (rounded 0.94) ECCC 1.47 diff [-1.37  0.01] in2 100/67% | wet/dry n12 ours 83% ECCC 75% (stated 7)
squamish d1 | high: n11 ours 1.67 (rounded 1.66) ECCC 1.63 diff [-0.85  0.98] in2 64/64% | low: n11 ours 1.65 (rounded 1.92) ECCC 1.99 diff [-1.15  0.34] in2 64/45% | wet/dry n11 ours 100% ECCC 100% (stated 6)
burnaby d1 | high: n11 ours 0.83 (rounded 0.76) ECCC 1.91 diff [-1.77 -0.32] in2 82/55% | low: n11 ours 0.75 (rounded 0.75) ECCC 1.36 diff [-1.1  -0.06] in2 100/64% | wet/dry n11 ours 91% ECCC 91% (stated 5)
vancouver d1 | high: n11 ours 0.79 (rounded 0.71) ECCC 1.91 diff [-1.77 -0.37] in2 91/55% | low: n11 ours 0.73 (rounded 0.75) ECCC 1.36 diff [-1.14 -0.12] in2 100/64% | wet/dry n11 ours 100% ECCC 91% (stated 5)
```
