# RAINMAP1 | 18 Dec 2026

Recorded before extraction. The lead had already seen one Kitimat reader check, 1.5 mm (0.059 in) over 24 h ending 16 Dec at 12 UTC. That window is excluded from daily scoring.

* Use the nearest HRDPA cell to each configured point and preserve the surrounding 3 by 3 minimum and maximum and the second field. No confidence filter or neighbourhood selection. Missing values stay missing.
* Target D runs from D at 06 UTC to D + 1 at 06 UTC. Use only the 24 h map ending then. Count each paired target once per place using recorded station precipitation from live issues. Report wet/dry agreement at ≥0.2 mm (0.008 in) and ≥1.0 mm (0.039 in), mean absolute difference and mean map minus gauge.
* Use morning ledger issues at leads 1 through 7, target = issue date + lead. Call wet at published chance ≥50%. Compare to both events without recalibration. Pair map and gauge on identical days at stations. Else use all available map days.
* Report days, hits / observed wet, false alarms / called wet and mean squared probability error (Brier), alongside constant wet and dry probabilities. Mark undefined ratios and suppress scores below 10 days as "too few".
* Sum the four consecutive 6 h windows for Kitimat on 16 Dec 2026 against the gauge and saved forecast in the December case study. Report only. Judge usefulness descriptively, without tuning.
