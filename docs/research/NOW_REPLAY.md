# How often did Now say rain or snow in a dry hour?

**96 of 883 scorable falling calls (10.9%)** had zero precipitation on the
weighing gauge. Both sensors read zero on 40 of those calls. The hourly
comparison found 269 dry calls in wet hours. Counting only the last issue
in each place and hour gives 43 false alarms and 113 misses.

**The cold-tip fix removed 2 false alarms and added 1 miss** on the weighing
gauge comparison. Both removed calls were Kitimat snow calls at a saved
wet bulb of 0 °C (32 °F). The rain sensor recorded 0.2 mm (0.008 in) in
each hour. No false alarm with both sensors dry changed. The added miss
had 7.2 mm (0.28 in) on the weighing gauge over the full hour.

These are disagreements across different time windows. An hourly total
cannot establish what was falling at the instant of publication. A ten-minute
window can reach into the previous hour, and precipitation can start after
publication. The sensors do not establish precipitation phase. A reported
snow disagreement is a published snow call against a dry weighing gauge.

## Reproduce

Code baseline and production functions from origin/main at `fa525004`.
The local clone's store ended earlier, so the tables use the locally
available origin/data snapshot `fc4a062911bbc743644a0c29d8f699dabf6669dc`.
Later publications are outside this audit. Run from the project root with
`DATA_REPO` pointing at a local repository containing that data commit.

```sh
snapshot=$(mktemp -d)
git -C "$DATA_REPO" archive fc4a062911bbc743644a0c29d8f699dabf6669dc \
  '*/now_log.jsonl' '*/swob/*' '*/2026-*/[0-9]*Z_*.json' | tar -xf - -C "$snapshot"
uv run python backend/scripts/now_replay.py --store "$snapshot"
uv run python backend/scripts/now_replay.py --store "$snapshot" --details
uv run pytest -q tests/test_now_replay.py
uv run pytest -q
```

The first Python command produces every table, count and fixture selection
below. The second prints each call as JSON, including the model vote and
phase. Nightly runs `uv run python backend/scripts/now_replay.py --last 24h`
after scoring against the current store. It prints one line per false alarm
or miss for hour ends in the preceding 24 hours, skips incomplete or absent
observations and exits successfully on disagreements. It reads local files
only. A late station report can be absent when the job runs.

## How to read the tables

* `nowcast.log_line` saves the published condition and per-model hours in
  `now_log.jsonl`. Count every condition issue, including repeats. An empty
  Now block supplies no call. Times and issue months are UTC. Coverage
  gives first and last timestamps and counts, allowing gaps. Model counts
  are distinct valid hours, including future forecasts beyond the audit.
* Follow `nowcast.matched` for falling. An issue at 13:10 uses the hour
  ending 14:00. Expand `swob/hourly-*.jsonl` with `swob_archive.expand`.
  Use `pcpn_amt_pst1hr` as primary because it measures snow too. Show
  `rnfl_amt_pst1hr` separately to expose conflicting tips. Reject bad QA,
  invalid amounts and data flags other than absent or derived. Dry means
  exactly zero, wet means at least 0.2 mm (0.008 in). Smaller positive
  amounts are trace. Missing inputs are unknown. Neither counts as agreement.
  Tsawwassen has hourly records without usable gauge amounts.
* WB is the saved precipitation wet bulb in °C. Zero goes with cold to
  match the fix. A question mark means unavailable. The model vote uses
  `nowcast.forecast_hour` on that issue's saved source values for the same
  ending hour. At least half the available models must be wet. Vote differs
  counts differences with published falling, including hours without truth.
* No raw minute series was archived. An exact minute replay, including
  freshness, flags, tip timing and unrounded wet bulb, is impossible.
  `rerun` supplies `obs.precip_now` with equivalent ten-minute totals,
  using a fixed clock and placing the saved bucket total in one minute.
  It passes the result to `nowcast.condition`. Only falling is evaluated.
  Rounded values near freezing could change the result. The pre-fix check
  uses the original 0.1 mm (0.004 in) weighing or 0.2 mm (0.008 in) tip
  thresholds. The changed calls below show the complete effect on this sample.
* Forecast-only calls have no usable minute totals. Recompute falling with
  `condition` at the published nearest forecast hour. For the next hour
  use the issue's strip. For the preceding hour use the latest deterministic
  pulls fetched by issue time, requiring every participating source to
  match the logged forward precipitation series. Missing counts refer to
  falling reconstruction only. Historical phase corrections are not replayed.
* Fixture selection requires both hourly sensors to agree and keeps one
  call per place and hour. Prefer measured calls, then direct forecast
  strips, then matched pulls. Prefer model support for the station result,
  lower wet votes for false alarms and larger corroborated amounts for
  misses. The tests use the logged totals or the individual model amounts.
  Each unresolved case uses a non-strict expected failure. An unexpected
  pass calls for review of the time windows before changing production.
* In the final tables, mm and rain are hourly weighing and rain amounts.
  Gauge and bucket are ten-minute amounts in mm. WB and air are in °C.
  Chance is the rounded percentage of wet models. Current is reconstructed
  falling under `fa525004`.

## Script output

| Place | Condition issues | SWOB ends | Strip valid hours | Pull valid hours (UTC) |
|---|---|---|---|---|
| burnaby | none | none | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| kitimat | 2026-11-28T05:10:55Z to 2026-12-21T00:59:30Z (1221) | 2026-10-30T00:00:00Z to 2026-12-20T23:00:00Z (1247) | 2026-11-28T06:00:00Z to 2026-12-21T06:00:00Z (553) | 2026-11-25T00:00 to 2027-01-05T18:00 (1003) |
| lakelse-lake | none | none | 2026-11-29T22:00:00Z to 2026-12-21T06:00:00Z (513) | 2026-11-29T00:00 to 2027-01-05T18:00 (907) |
| mk-bay-marina | none | none | 2026-11-29T22:00:00Z to 2026-12-21T06:00:00Z (513) | 2026-11-29T00:00 to 2027-01-05T18:00 (907) |
| ottawa | 2026-12-12T18:56:36Z to 2026-12-21T00:59:34Z (424) | 2026-11-13T18:00:00Z to 2026-12-20T22:00:00Z (893) | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| powell-river | 2026-12-12T18:56:35Z to 2026-12-21T00:59:31Z (424) | 2026-11-13T18:00:00Z to 2026-12-20T23:00:00Z (894) | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| squamish | 2026-12-12T18:56:35Z to 2026-12-21T00:59:32Z (424) | 2026-11-13T18:00:00Z to 2026-12-20T23:00:00Z (894) | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| terrace | none | none | 2026-11-29T22:00:00Z to 2026-12-21T06:00:00Z (513) | 2026-11-29T00:00 to 2027-01-05T18:00 (907) |
| tsawwassen | 2026-12-12T18:06:42Z to 2026-12-21T00:59:34Z (427) | 2026-11-13T18:00:00Z to 2026-12-20T22:00:00Z (893) | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| vancouver | 2026-12-12T18:56:36Z to 2026-12-21T00:59:33Z (424) | 2026-11-13T18:00:00Z to 2026-12-20T23:00:00Z (881) | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| victoria | 2026-12-12T18:56:35Z to 2026-12-21T00:59:31Z (424) | 2026-11-13T18:00:00Z to 2026-12-20T23:00:00Z (894) | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |
| yuma | none | none | 2026-12-12T19:00:00Z to 2026-12-21T06:00:00Z (204) | 2026-12-12T00:00 to 2027-01-05T18:00 (595) |

| Place | Month | WB | Calls | False | Miss | Agree | Trace | Unknown | Model wet | Model dry | Vote differs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| kitimat | 2026-11 | >0 | 134 | 0 | 5 | 129 | 0 | 0 | 5 | 129 | 5 |
| kitimat | 2026-11 | ? | 4 | 0 | 0 | 4 | 0 | 0 | 0 | 4 | 0 |
| kitimat | 2026-12 | <=0 | 269 | 3 | 11 | 240 | 11 | 4 | 117 | 152 | 45 |
| kitimat | 2026-12 | >0 | 777 | 33 | 79 | 607 | 58 | 0 | 492 | 285 | 221 |
| kitimat | 2026-12 | ? | 37 | 0 | 2 | 31 | 4 | 0 | 20 | 17 | 6 |
| ottawa | 2026-12 | <=0 | 288 | 0 | 28 | 241 | 12 | 7 | 30 | 258 | 31 |
| ottawa | 2026-12 | >0 | 136 | 0 | 12 | 119 | 5 | 0 | 61 | 75 | 14 |
| powell-river | 2026-12 | <=0 | 38 | 0 | 0 | 33 | 2 | 3 | 0 | 38 | 0 |
| powell-river | 2026-12 | >0 | 386 | 3 | 33 | 310 | 39 | 1 | 142 | 244 | 75 |
| squamish | 2026-12 | <=0 | 59 | 0 | 1 | 53 | 1 | 4 | 18 | 41 | 1 |
| squamish | 2026-12 | >0 | 365 | 10 | 31 | 293 | 31 | 0 | 194 | 171 | 91 |
| tsawwassen | 2026-12 | ? | 427 | 0 | 0 | 0 | 0 | 427 | 135 | 292 | 21 |
| vancouver | 2026-12 | ? | 424 | 46 | 12 | 343 | 19 | 4 | 184 | 240 | 20 |
| victoria | 2026-12 | >0 | 424 | 1 | 55 | 364 | 0 | 4 | 111 | 313 | 87 |

### Last issue in each place and hour

| Place | Month | WB | Calls | False | Miss | Agree | Trace | Unknown |
|---|---|---|---|---|---|---|---|---|
| kitimat | 2026-11 | >0 | 65 | 0 | 2 | 63 | 0 | 0 |
| kitimat | 2026-11 | ? | 2 | 0 | 0 | 2 | 0 | 0 |
| kitimat | 2026-12 | <=0 | 118 | 0 | 4 | 108 | 4 | 2 |
| kitimat | 2026-12 | >0 | 345 | 15 | 33 | 273 | 24 | 0 |
| kitimat | 2026-12 | ? | 12 | 0 | 0 | 9 | 3 | 0 |
| ottawa | 2026-12 | <=0 | 129 | 0 | 11 | 109 | 6 | 3 |
| ottawa | 2026-12 | >0 | 64 | 0 | 4 | 58 | 2 | 0 |
| powell-river | 2026-12 | <=0 | 19 | 0 | 0 | 17 | 0 | 2 |
| powell-river | 2026-12 | >0 | 174 | 1 | 17 | 137 | 19 | 0 |
| squamish | 2026-12 | <=0 | 26 | 0 | 0 | 24 | 0 | 2 |
| squamish | 2026-12 | >0 | 167 | 4 | 12 | 138 | 13 | 0 |
| tsawwassen | 2026-12 | ? | 193 | 0 | 0 | 0 | 0 | 193 |
| vancouver | 2026-12 | ? | 193 | 23 | 5 | 154 | 9 | 2 |
| victoria | 2026-12 | >0 | 193 | 0 | 25 | 166 | 0 | 2 |

| Comparison | Calls | False | Miss | Agree | Trace | Unknown |
|---|---|---|---|---|---|---|
| All issues | 3768 | 96 | 269 | 2767 | 182 | 454 |
| Last issue per place and hour | 1700 | 43 | 113 | 1258 | 80 | 206 |
| Published with gauge totals | 2917 | 50 | 257 | 2424 | 163 | 23 |
| Reconstructed from totals | 2917 | 48 | 258 | 2425 | 163 | 23 |
| Published with matching forecast | 851 | 46 | 12 | 343 | 19 | 431 |
| Reconstructed from matching forecast | 851 | 46 | 12 | 343 | 19 | 431 |
| Model vote vs weighing gauge | 3768 | 329 | 123 | 2680 | 182 | 454 |
| Published vs rain sensor | 3768 | 169 | 303 | 2842 | 0 | 454 |

| Published class | Phase | False | Rain sensor zero | Rain sensor positive |
|---|---|---|---|---|
| rain | rain | 78 | 39 | 39 |
| mixed | mixed | 14 | 1 | 13 |
| snow | snow | 4 | 0 | 4 |

False alarms among scorable falling calls: 96/883 (10.9%)

### Replay inputs by place

| Place | Totals | Same strip | Matched pulls | Missing |
|---|---|---|---|---|
| kitimat | 1221 | 0 | 0 | 0 |
| ottawa | 424 | 0 | 0 | 0 |
| powell-river | 424 | 0 | 0 | 0 |
| squamish | 424 | 0 | 0 | 0 |
| tsawwassen | 0 | 211 | 216 | 0 |
| vancouver | 0 | 211 | 213 | 0 |
| victoria | 424 | 0 | 0 | 0 |

Pre-fix threshold mismatches with published falling: 0

Forecast replay mismatches: 0

False alarms with zero on both gauges: 40

False alarms removed: 2

False alarms removed with both sensors zero: 0

New misses: 1

### Changed falling calls

| place | issue | cls | phase | falling | current | mm | rain | gauge | bucket | wb | air | vote | chance |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kitimat | 2026-12-16T23:13:09Z | snow | snow | True | False | 0.0 | 0.2 | 0.0 | 0.2 | -0.0 | 0.1 | True | 100 |
| kitimat | 2026-12-17T02:12:24Z | snow | snow | True | False | 0.0 | 0.2 | 0.0 | 0.2 | 0.0 | 0.0 | True | 67 |
| kitimat | 2026-12-20T21:15:19Z | snow | snow | True | False | 7.2 | 2.0 | 0.0 | 0.2 | -0.2 | -0.1 | False | 0 |

### Selected fixtures

| result | place | issue | cls | phase | falling | current | mm | rain | gauge | bucket | wb | air | vote | chance |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| false | victoria | 2026-12-13T16:00:15Z | rain | rain | True | True | 0.0 | 0.0 | 0.2 | 0.2 | 6.7 | 7.1 | False | 0 |
| false | kitimat | 2026-12-13T16:00:14Z | mixed | mixed | True | True | 0.0 | 0.0 | 0.1 | 0.2 | 1.0 | 1.0 | False | 33 |
| false | powell-river | 2026-12-14T06:16:47Z | rain | rain | True | True | 0.0 | 0.0 | 0.0 | 0.2 | 3.5 | 3.7 | True | 56 |
| false | kitimat | 2026-12-06T01:02:27Z | rain | rain | True | True | 0.0 | 0.0 | 0.1 | 0.0 | 3.2 | 3.2 | True | 67 |
| false | vancouver | 2026-12-14T13:56:55Z | rain | rain | True | True | 0.0 | 0.0 | ? | ? | ? | ? | True | 56 |
| false | vancouver | 2026-12-14T21:56:03Z | rain | rain | True | True | 0.0 | 0.0 | ? | ? | ? | ? | True | 56 |
| false | vancouver | 2026-12-14T22:55:53Z | rain | rain | True | True | 0.0 | 0.0 | ? | ? | ? | ? | True | 56 |
| false | vancouver | 2026-12-18T06:38:59Z | rain | rain | True | True | 0.0 | 0.0 | ? | ? | ? | ? | True | 56 |
| false | vancouver | 2026-12-18T07:55:56Z | rain | rain | True | True | 0.0 | 0.0 | ? | ? | ? | ? | True | 56 |
| false | vancouver | 2026-12-18T08:56:01Z | rain | rain | True | True | 0.0 | 0.0 | ? | ? | ? | ? | True | 56 |
| miss | squamish | 2026-12-18T08:11:57Z | cloudy | ? | False | False | 4.1 | 3.8 | 0.0 | 0.0 | 8.8 | 8.9 | True | 100 |
| miss | victoria | 2026-12-15T04:11:11Z | cloudy | ? | False | False | 3.0 | 3.0 | 0.0 | 0.0 | 8.6 | 8.8 | True | 100 |
| miss | victoria | 2026-12-13T23:35:56Z | cloudy | ? | False | False | 1.4 | 1.4 | 0.0 | 0.0 | 6.1 | 6.2 | True | 100 |
| miss | victoria | 2026-12-18T22:11:26Z | cloudy | ? | False | False | 1.4 | 1.4 | ? | 0.0 | 5.1 | 6.3 | True | 100 |
| miss | ottawa | 2026-12-14T06:16:49Z | cloudy | ? | False | False | 1.3 | 1.4 | 0.0 | 0.0 | 5.2 | 6.8 | True | 100 |

## NOWMISS

**Rejected.** The [registered rule](../ALGORITHM.md#nowmiss-pre-registration-21-dec-2026)
removed 36 misses but added 23 false alarms on each snapshot. That is a
30.7% increase on the original and 29.5% on the extended archive. Both
exceed 10%. Kitimat above freezing went from 25 to 44 false alarms while
agreements stayed flat. Keep NOWX and the existing expected failures.

On the original snapshot, the 269 published misses split 96, 41, 14 and
118 by successive quarter of the issue hour. Both ten-minute gauges read
zero on 248. The latest published station total reached 0.2 mm (0.008 in)
on 164 and the containing-hour vote was 100% on 66. These groups overlap.
In the same place and hour, 66 misses had an earlier measured falling call
and 81 had a later one. These are publication times. The windows can cross
an hour boundary and neither onset nor cessation can be timed precisely.

The published 96 false alarms and 269 misses precede NOWX. Reconstruct
NOWX using the logged minute flags with the cold-tip veto applied at saved
precision, and nearest-hour model amounts from the strip or matching
as-of pulls. The original audit's totals-only rerun omits model confirmation.
For the candidate, use the logged `precip_1h_mm` from `pcpn_amt_pst1hr`
and the forward strip. The completed station hour serves only as truth.
The extended snapshot overlaps the original. Do not add their counts.

Run from the project root with DATA_REPO as above. The offline test
reproduces falling decisions only. Its rows give false alarms, misses,
agreements, trace and unknown for NOWX then NOWMISS.

```sh
for rev in fc4a062911bbc743644a0c29d8f699dabf6669dc 75b1922dee9943aa87f7d8f259dc0400d186ade6
do
  snapshot=$(mktemp -d)
  git -C "$DATA_REPO" archive "$rev" '*/now_log.jsonl' '*/swob/*' \
    '*/2026-*/[0-9]*Z_*.json' | tar -xf - -C "$snapshot"
  uv run python backend/scripts/now_replay.py --store "$snapshot" --details |
    uv run python tests/test_nowmiss.py "$snapshot"
done
uv run python backend/scripts/backtest.py
uv run pytest -q
```

The daily backtest output was identical before and during the trial.

### Original snapshot

| Place and WB | False | Miss | Agree | Trace | Unknown |
|---|---|---|---|---|---|
| all | 75 to 98 | 284 to 248 | 2773 to 2786 | 182 | 454 |
| kitimat <=0 | 1 | 12 to 8 | 241 to 245 | 11 | 4 |
| kitimat >0 | 25 to 44 | 86 to 67 | 742 | 58 | 0 |
| kitimat ? | 0 | 2 | 35 | 4 | 0 |
| ottawa <=0 | 0 | 29 | 240 | 12 | 7 |
| ottawa >0 | 0 | 12 to 11 | 119 to 120 | 5 | 0 |
| powell-river <=0 | 0 | 0 | 33 | 2 | 3 |
| powell-river >0 | 1 | 38 to 32 | 307 to 313 | 39 | 1 |
| squamish <=0 | 0 | 1 | 53 | 1 | 4 |
| squamish >0 | 1 to 3 | 36 to 32 | 297 to 299 | 31 | 0 |
| tsawwassen ? | 0 | 0 | 0 | 0 | 427 |
| vancouver ? | 46 | 12 | 343 | 19 | 4 |
| victoria >0 | 1 to 3 | 56 to 54 | 363 | 0 | 4 |

### Extended snapshot

| Place and WB | False | Miss | Agree | Trace | Unknown |
|---|---|---|---|---|---|
| all | 78 to 101 | 291 to 255 | 3149 to 3162 | 183 | 501 |
| kitimat <=0 | 1 | 13 to 9 | 304 to 308 | 11 | 2 |
| kitimat >0 | 25 to 44 | 86 to 67 | 742 | 58 | 0 |
| kitimat ? | 0 | 2 | 35 | 4 | 0 |
| ottawa <=0 | 3 | 35 | 289 | 13 | 2 |
| ottawa >0 | 0 | 12 to 11 | 127 to 128 | 5 | 0 |
| powell-river <=0 | 0 | 0 | 78 | 2 | 2 |
| powell-river >0 | 1 | 38 to 32 | 326 to 332 | 39 | 0 |
| squamish <=0 | 0 | 1 | 106 | 1 | 2 |
| squamish >0 | 1 to 3 | 36 to 32 | 308 to 310 | 31 | 0 |
| tsawwassen ? | 0 | 0 | 0 | 0 | 489 |
| vancouver ? | 46 | 12 | 407 | 19 | 2 |
| victoria <=0 | 0 | 0 | 17 | 0 | 2 |
| victoria >0 | 1 to 3 | 56 to 54 | 410 | 0 | 0 |
