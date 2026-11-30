# Weather Consensus engineering handoff

| Step | Review branch | Status | Open-Meteo research units |
| --- | --- | --- | ---: |
| 14. Nightly history | `chatgpt/14-fast-nightly` | Published at `47d59f2`. | 41.3999982 |
| 30. Checked places | `chatgpt/30-places` | Published at `a826b2a`. | 2077.071309 |
| 31 and 32. Places and location | `chatgpt/31-32-location` | Published at `8e70234`. | 26.035713 estimated |

The branches are stacked in table order. Each branch contains its numbered report under `docs/handoff/`. The tracker is on `chatgpt/handoff`.

## 29 November 2026

- Fetched main at `64e1950` in the designated checkout. Baselines passed 377 Python tests and 244 Swift tests (259 parameterized executions included in Xcode's device count).
- Published the opt-in warm-night code at `a0bb425`, then measured it on an isolated store and published the report at `47d59f2`. All 393 backend tests passed. The four default files and five late-correction outputs matched byte for byte.
- Kitimat full night 189.0 units, real warm night 21.6, preparation 19.7999982. All 27 Mac requests succeeded. The full-night comparison uses existing production logs.
- The owner authorized commits and pushes on the review and tracker branches. Feature switches default off. Merging and production activation remain owner decisions.
- Backfilled nine deterministic models at three new places from January 2024 through 28 November 2026. All 324 archive requests and 27 preview pulls succeeded. Kitimat retained Forest Ave and its four byte-identical outputs. Terrace and the marina have temperature comparisons, with 1,054 and 1,027 matched day-one forecasts respectively. Lakelse Lake has no suitable current reference. The three places show model means with Certainty hidden. All 396 backend tests passed. The full and now-only CLI previews emitted the four places and index.
- Verified the free endpoint terms for this noncommercial app, then tested catalogue selection, live Apple Maps search, direct phone forecasts and foreground-only Follow me. All 248 Swift tests passed, including 263 executions with parameterized cases. The final simulator UI flow passed and produced five local screenshots under `ios/screenshots/31-32-location/`. The Kitimat normals wording passed after Xcode string extraction.
- Step 3 used nine successful forecast requests. Seven response headers totalled 20.249999 units. Two earlier simulator requests had the same shape and an estimated 5.785714 units. Total Mac usage for Steps 1 to 3 was approximately **2144.51 weighted units**. The full-night comparison comes from production logs and is excluded.

## Owner decisions

1. Review the stacked branches in order. The measured warm night used 21.6 units against 189.0 on the production full night. The combined four-place planning estimate is 350.6 units per day.
2. To activate the backend, review the exact workflow variable proposal in `docs/handoff/30-places.md`. Enable `FAST_NIGHTLY` for nightly scoring and `PLACE_CATALOGUE` for the hourly, now and nightly jobs including retries. Run an hourly refresh first so the three new places have pulls to publish.
3. Review the iOS feature with **Settings → Places → Place search and location**. Before distribution, publish the updated privacy policy and confirm the proposed App Store disclosures in `docs/handoff/31-32-location.md`, including the host's treatment of retained IP addresses. Reassess the free endpoint if monetization or expected usage changes.

## No-station research

Completed on `chatgpt/37-40-no-station` at `22b0a04`. Across 20 stations in the summer holdout, local calibration reduced mean absolute error by 0.16 °C [0.29 °F] for highs, 0.61 °C [1.09 °F] for lows and 0.05 mm for precipitation. The offline replay reproduced the result tables. [Report, intervals and reproducible inputs](https://github.com/deirdeezy/weather-consensus/blob/22b0a04b589a03016e1d25617b57221b065f7299/docs/handoff/37-40-no-station.md)

The owner decision is whether to trial a half-strength temperature correction from terrain-matched stations, CaPA/RDPA precipitation weights in Canada and URMA for US lows. Keep daily Certainty hidden at Terrace and MK Bay Marina until independent daily extrema verify it. Repeat the temperature comparison in winter before rollout.

## Daily weather verification, step 41

Merged into main at `1486792` after the independent review of `89bfd71`. The full backend suite passed 409 tests with 4 skipped, and all 253 Swift tests passed. The review confirmed byte-identical place files and compatibility with mixed old and new ledger rows. The new columns preserve the daily word, snow fraction and peak of a complete hourly wind strip. The task used zero Open-Meteo requests. Two offline pilot runs produced identical output. [Report, coverage and owner decisions](https://github.com/deirdeezy/weather-consensus/blob/89bfd71/docs/handoff/41-overall-weather.md)

In the **preliminary** replay at the old Terrace point, the vote from three cached models correctly called eight of twelve summer days wet or dry against ECCC's RDPA grid. Always dry got eleven correct. There was one wet hit and four false alarms. The grid supplied no independent full-word, phase, sky or wind verification. The remaining owner decision is whether to allocate the estimated 4,032 weighted units after confirming open station coverage. [Pre-registration](https://github.com/deirdeezy/weather-consensus/blob/417f65f/docs/research/overall_weather/PREREGISTRATION.md)

## App Store preparation

Completed on `chatgpt/app-store-prep` at `ee0c18a`. Read the submission checklist, listing, privacy policy, trademark screen and owner decisions with `git show ee0c18a:docs/handoff/app-store-prep.md`. Submission is blocked by #38/#45. The owner must also resolve the unfinished Radar tab, beta features, seller identity, bundle ID, public support route and privacy answers.

The device archive and simulator Release product contained the manifest and passed the fixture exclusion test. All 413 backend tests and 255 Swift tests passed, including 270 Swift executions with parameterized cases. The fixed-clock offline publication comparison restored every byte of all four place files after removing the new credit. The other two published outputs and all 2,738 store files matched. Zero Open-Meteo requests.
