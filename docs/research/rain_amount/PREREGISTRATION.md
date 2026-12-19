# Rain amount correction: rules fixed before any result (18 Dec 2026)

**Question.** Does correcting for a lasting habit of forecasting too much (or too little) rain make our daily precipitation amount closer to the gauge?

**Why now.** Live record, Kitimat, 4 to 17 Dec 2026, morning issue, next day: we forecast 319 mm (12.6 in), the gauge caught 222 mm (8.7 in), and ECCC's rain map shows 249 mm (9.8 in). The shipped amount weights sources by past miss but has no habit correction (`wxc.consensus.precip_consensus`). Those 14 days gave us the idea, so they are report only and never decide anything. No ratio has been computed on the history below before writing this.

## Data
- Archived day-ahead forecasts (Open-Meteo Previous Runs, leads 1 to 7), the 9 sources in `config/sources.json`, climate day 06 to 06 UTC, loaded as `backend/scripts/backtest.py` does.
- Truth: ECCC daily gauge totals, NOAA for Yuma, as the backtest already uses them. A day with a missing total is left out.
- **Development:** Squamish, Powell River, Victoria, Vancouver, target dates to 30 Sep 2025.
- **Holdout, opened once:** Kitimat (all its cached year, 1 Nov 2025 to 31 Oct 2026, never used in development), Terrace (from 1 Oct 2025), and Squamish, Powell River, Victoria, Vancouver from 1 Oct 2025 to the end of the cache. These six are the **main six**. Ottawa and Yuma, same dates, are guard places. Burnaby shares Vancouver's gauge: report only.
- The first 60 days of each place's record only warm up the windows. Every method is scored on the same place, date and lead rows, and only where the shipped method gives an amount.

## Methods
Factor f = (sum of gauge + 30 mm) / (sum of forecast + 30 mm) over the trailing window, paired days only, using only days whose gauge total was known on the issue date (same lag as `_trailing`). Held between 0.5 and 1.5. Under 20 paired days: f = 1. The 30 mm (1.2 in) pulls dry spells toward no change. A forecast of 0 stays 0.

| Name | Applied to | Window |
|---|---|---|
| T60, T120 | the shipped consensus amount | 60, 120 days |
| S60, S120 | each source, then weighted by its past miss after correction | 60, 120 days |

The chance of precipitation, the temperatures and days 8 to 14 do not change.

**Choice on development:** the lowest average, over the four places and leads 1 to 5, of (mean absolute miss / shipped mean absolute miss), among methods whose same average for root mean square miss is 1.00 or less. If none is under 1.00, stop: FAIL, the holdout stays closed.

## Pass marks on the holdout (all must hold, chosen method only, leads 1 to 5)
1. **Closer:** pooled over the main six, mean absolute miss at least 2% lower than shipped, and the whole 95% interval of the difference below 0 (block bootstrap, blocks of 7 consecutive calendar days kept together across places and leads, 1,000 draws, seed 0).
2. **Kitimat and Terrace:** each no worse than shipped.
3. **Total:** forecast total over gauge total is nearer to 1 than shipped at Kitimat, and at 4 or more of the main six.
4. **Heavy days** (gauge 20 mm, 0.8 in, or more), pooled main six: mean absolute miss no more than 2% worse, and the share of heavy days forecast at under half the gauge total up by no more than 2 percentage points.
5. **Cold days** (station daily mean 1.0 C, 33.8 F, or lower, when snow is likely), pooled main six: mean absolute miss no more than 2% worse, and the total ratio not below 0.90 unless shipped was already lower. Snow amounts are made from this number, and 16 Dec 2026 was forecast too low, not too high.
6. **No place hurt:** none of the main six or Ottawa more than 2% worse. Yuma counts only with 10 or more days of 1 mm (0.04 in) or more; otherwise report only.
7. Pooled root mean square miss no worse than shipped.

Mean absolute miss alone can reward forecasting too little rain, so marks 3, 4 and 5 are there to stop that.

## Report only
Leads 6 and 7; each place and lead; by month; the unchosen methods on the holdout, clearly marked as not eligible; Kitimat live 4 to 17 Dec 2026 with the chosen method if the forecasts and gauge history allow it; how many gauge days were missing. Gauges catch too little in wind and snow, so part of any "too wet" habit may be the gauge. Say so.

A FAIL ships nothing. A PASS still needs the owner's yes before the app's numbers change.

## Clarifications (18 Dec 2026, before any result: the builder stopped and asked, nothing had been computed)
- Mark 1 bootstrap: fixed, non-overlapping 7-day blocks counted from 1 Oct 2025 on one calendar for all places (the last block may be short). Draw as many blocks as there are, with replacement; the statistic is the pooled mean over all rows in the drawn blocks; the 95% interval is the 2.5 and 97.5 percentiles.
- "Pooled" in marks 1, 3, 4, 5 and 7 always means all place, lead and date rows of the main six, leads 1 to 5, each row counted once. Mark 7 covers the main six only; Ottawa and Yuma are judged by mark 6 alone.
