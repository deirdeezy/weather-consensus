# 14. Fast nightly scoring

The optional nightly path replaces the last seven UTC dates of each verified model history. In one Kitimat replay, the warm path matched a full rebuild after a simulated late station correction. The patch was reapplied to fetched main `64e19503c235754e5ee2307d67943de4b0dd54f1`. The switch defaults off.

## Nightly request cost

The replay observed the following requests on the scoring night. Each path had one new Single Run per model. Station and normal requests are outside the Open-Meteo figures. The production freshest-day setting includes the issue date, which makes the full interval 201 UTC dates for 200 training days.

| Scoring path | Previous Runs | Single Runs | Total HTTP requests | Estimated weighted units |
| --- | --- | ---: | ---: | ---: |
| Full rebuild | 9 requests × 201 UTC dates | 9 | 18 | 189.9 |
| Verified warm history | 9 requests × 7 UTC dates | 9 | 18 | 21.6 |

The weights use the provider's public calculator for Previous Runs and the project's one-unit Single Run observation. With 14 fields, one model and one location, the calculator showed 1.4 units at seven days. The first complete model seed in the replay used nine full requests with an estimated weight of 180.9. A skipped second nightly has a different cost, as does a run with missing Single Runs or stale histories. The replay used zero live calls. Measured production charges appear below. [Open-Meteo pricing and calculator](https://open-meteo.com/en/pricing) · [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) · [Project measurements](../HOSTING.md)

## How recovery works

- The nightly keeps `--freshest-day`. The separate `--fast-nightly` flag defaults off. Setting `FAST_NIGHTLY=1` in the job environment opts in. Both nightly jobs in `.github/workflows/nightly.yml` set their `env:` explicitly, so turning it on needs a workflow edit (owner approval): add `FAST_NIGHTLY: ${{ vars.FAST_NIGHTLY }}` to the score step and the retry step, then set the repository variable.
- A full, valid response seeds the cache for a model. The request signature includes the endpoint, requested place coordinates, elevation, API model ID, fields and timezone. A digest covers the grid, units, hourly time axis and all hourly data, including provider-supplied nulls. The cache and its signature are written together through the existing atomic writer.
- A warm run keeps the prefix that overlaps the target training window. It replaces every field in the tail, including corrections to null, discards expired hours and refreshes ECCC observations across the full station window. The hourly scorer reads the same model files as before.
- A legacy cache, damaged file, missing hour or field, changed request, or gap beyond the seven-day request triggers a full fetch for that model. A short response with a broken time axis, changed grid or changed units also triggers a full fetch. A transport refusal uses the last verified copy, marks the result stale and preserves the existing retry signal. On the first flagged run, before a verified copy exists, a refusal falls back to the unsigned copy as the default path does (audit fix), but only if that copy never carried a signature, passes the response shape checks and answers this place's request. A signed copy that failed its checks is never used (fix of 3 Dec 2026, see `docs/BUILD_PLAN.md`).
- A model provider could revise an old, previously valid archived forecast outside the seven-day window. A short request cannot detect that revision. The full ECCC station refresh does pick up older station corrections within the training window. Since 3 Dec 2026 the Sunday nightly downloads the full window, replaces the stitched histories and records how much they had drifted (`<place>/history/rebuild_drift.jsonl`; `docs/BUILD_PLAN.md`, to-do #14).

## Evidence

`docs/research/fast_nightly/replay.py` reads the cached annual Forest Ave observations and nine archived model files. Single Runs, the climate normal and station logs come from data snapshot `9621709fdcc2c2323b2f0736e74232ea3776c6b8`. It exercises the nightly scoring entry point on copies of these inputs.

- The issue date was 31 October 2026. To simulate a late correction, the replay withheld the 13 October station high, low and precipitation, then restored the archived values. The negative control confirmed that restoring them changed the score. This tests a correction older than the forecast overlap. The correction timing is synthetic.
- The enabled and full paths produced identical bytes for `scores.json`, `hourly_scores.json`, `live_scores.csv`, `live_consensus.csv` and `live_issues.csv`. The scorer covered all 14 leads and 2,265 leaf values in its complete score object. Equality of the CSV files tests serialization on this fixture. It makes no claim about live sample size or accuracy.
- The preceding audit's `docs/research/hourly_tests/hourly_diff.py` generated outputs independently for the pinned base and draft using the same data and clock. The public place and backtest used the frozen store. The regenerated scores and backtest used the harness's seeded fixture.

| Default output | SHA-256 on both sides |
| --- | --- |
| `public/kitimat.json` | `bb429a0af17ef102aa1499434f086b7a695dd12dc97a8ca725d3c06ac8ff36fb` |
| `public/backtest/kitimat.json` | `f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d` |
| `scores.json` | `b833f8f772d6c87cdf4f0f1b28c07030cf347c2891b097573be5999a606919eb` |
| `data/backtest/kitimat.json` | `e56236849d2d959abbcb3482a0cf987733f4a56e24d0e745f742eb054d5cc86e` |

## Reproduce

Use the existing annual cache and a read-only copy of the pinned data snapshot. The expected cache layout is `prev/<model>.json` plus `daily_1064324.json`. Use the locked Python environment and include the optional h5py research dependency for the complete pytest suite.

```sh
uv run python docs/research/fast_nightly/replay.py --cache "$PILOT_CACHE" --store "$FROZEN_STORE"
uv run python docs/research/hourly_tests/hourly_diff.py --base 64e19503c235754e5ee2307d67943de4b0dd54f1 --store "$FROZEN_STORE"
uv run pytest -q
```

## Validation on fetched main

The backend passed all 377 baseline tests and all 393 Step 1 tests, including the 16 fast-nightly cases, with no skips. The four-file audit reran with Git extraction at `64e1950` and the same hashes shown above. The late-correction replay reran with the same five matching outputs. The iOS 27.2 simulator baseline passed after normal Xcode extraction. Xcode reported 244 tests, including 259 executions when parameterized cases are counted, zero failures and zero skips. The extracted catalog matched the committed file byte for byte.

## Live cost comparison

The 29 November production job recorded 9 Previous Runs charges of 20.0 and 9 Single Runs charges of 1.0, totalling 189.0 units. This full run preceded the freshest-day deployment. The later job skipped an already scored place. These headers describe the production request window that actually ran. [Production job](https://github.com/deirdeezy/weather-consensus/actions/runs/46249771866)

The isolated warm audit uses the 29 November issue and the preceding store snapshot. The verified annual archive ends on 31 October. Nine bounded requests supply 1 through 22 November for the initial copy. The scoring path may then request nine seven-day tails and nine missing 28 November Single Runs. The offline preflight reserved at most 46.8 units, including preparation. The transport rejects any URL outside that list, redirects, duplicates, retries and a full fallback. The first unknown cost or failed request stops further dispatch. See `docs/research/fast_nightly/measure.py` for the exact request shapes. No production activation is required for the measurement.

### Results for 29 November 2026

| Phase | Successful responses | Each `X-RateLimit-Cost` | Subtotal |
| --- | ---: | ---: | ---: |
| Prepare isolated archive | 9 | 2.1999998 | 19.7999982 |
| Warm Previous Runs | 9 | 1.4 | 12.6 |
| Missing Single Runs | 9 | 1.0 | 9.0 |

The scoring night used **21.6 units**. Including archive preparation, all 27 attempts cost **41.3999982 units**. All returned HTTP 200. All nine histories passed validation, scoring reported no stale downloads, and the hourly scorer completed. The measured warm night cost 167.4 fewer units than the production full night (88.6% less). This compares two actual request windows for one place on one issue date. The four-file and late-correction replays provide the controlled, identical-input comparison. Header rows apply to each of the nine configured deterministic models.

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. [Forecast licence](https://open-meteo.com/en/licence) · [Station licence](https://eccc-msc.github.io/open-data/licence/readme_en/)

## Audit (Claude Code, 29 November 2026)

- Branch base 64e1950 confirmed; no rebase needed.
- Flag off: a real Kitimat scoring night (issue 31 October, pinned snapshot 9621709) run from main and from this branch produced byte-identical store files (2,178) and an identical echoed log. `hourly_diff.py --base 64e1950` reproduced the four hashes above. `backtest.py` output and `data/backtest/kitimat.json` matched main byte for byte (day 1 high 1.004).
- Flag on: `replay.py` reproduced identical bytes for all five outputs with the late 13 October station correction; full night 189.9 estimated units, warm night 21.6.
- Cost check: the production log of run 46249771866 shows 9 × 20.0 + 9 × 1.0 = 189.0, matching the table. The 21.6 measurement headers (`headers.jsonl`) were written outside the repo and are not committed; the figures match the provider formula (1.4 per seven-day Previous Runs request with 14 fields, 1.0 per Single Run).
- Fix: first enabled night now falls back to the unsigned saved copy on a refusal instead of dropping the model (`read_legacy`, new test).
