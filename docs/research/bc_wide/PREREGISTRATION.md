# Does our weighting work across BC? Rules fixed before any result (19 Dec 2026)

## Why
Today 12 places get a weighted, habit-fixed forecast; every other BC place gets a plain average with no Certainty. Our own server can now score every Environment Canada station in BC. This asks whether the shipped method, unchanged, beats a plain average there with about three months of history, before anything is built on it.

## Data
- Forecasts: the saved replay archive (00 UTC runs, 18 Sep to 17 Dec 2026, nine model families, 92 BC stations). Nine runs of CMA and JMA are missing: that model drops out on those days, as in the live code. Lead L for a run on date D is the climate day D + L, 06 to 06 UTC, 22 or more of 24 hours, for as many leads up to 7 as the saved hours allow.
- Truth: ECCC `climate-daily` highs and lows for the same station and climate day. Stations with fewer than 60 days of both are left out and counted.

## Methods
- **Weighted:** `wxc.consensus.temperature_consensus`, unchanged (30-day habit fix, 60-day weights, guardrails, its own minimum day counts).
- **Plain:** the mean of the raw models, as untested places get now.
- **Habit only:** each model's 30-day habit fix, then a plain mean. Report only.
- All three are scored on the same rows: those where Weighted exists.

## Pass marks, highs and lows separately (all must hold for each)
1. Pooled over stations and leads 1 to 5, the mean absolute miss is at least 10% lower than Plain, with the whole 95% interval below 0 (7-day blocks of dates kept together across stations, 1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles).
2. Better than Plain at three quarters or more of the stations with 20 or more scored days.
3. No more than 1 station in 20 is over 10% worse than Plain.
4. Better than Plain on each of leads 1, 3 and 5.

## Report only
Each station (name, height, scored days, miss before and after, lean); coast, inland and north groups; how many scored days pass before Weighted beats Plain; how often the high lands within 2 C (3.6 F); **borrowing:** for each station, the habit fixes and weights of the nearest other station applied instead of its own, against Plain, by distance (under 10, 10 to 25, 25 to 50, over 50 km) and height difference. Borrowing cannot decide anything here: an earlier test did not support it.

## After
PASS on both: build nightly scoring of BC stations on the always-on Mac, published as one small file, so a searched place at a scored station gets the weighted forecast. Certainty there needs its own test. FAIL: those places stay a plain average. Either way nothing ships without the owner's yes. Autumn only, one year.
