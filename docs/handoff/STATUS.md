# Weather Consensus engineering handoff

| Step | Review branch | Status | Open-Meteo research units |
| --- | --- | --- | ---: |
| 14. Nightly history | `chatgpt/14-fast-nightly` | Published at `47d59f2`. | 41.3999982 |
| 30. Checked places | `chatgpt/30-places` | Archive and station comparisons in progress. | Pending final ledger |
| 31 and 32. Places and location | `chatgpt/31-32-location` | Follows Step 2. | 0 |

## 29 November 2026

- Fetched main at `64e1950` in the designated checkout. Baselines passed 377 Python tests and 244 Swift tests (259 parameterized executions included in Xcode's device count).
- Published the opt-in warm-night code at `a0bb425`, then measured it on an isolated store and published the report at `47d59f2`. All 393 backend tests passed. The four default files and five late-correction outputs matched byte for byte.
- Kitimat full night 189.0 units, real warm night 21.6, preparation 19.7999982. All 27 Mac requests succeeded. The full-night comparison uses existing production logs.
- The owner authorized commits and pushes on the review and tracker branches. Feature switches default off. Merging and production activation remain owner decisions.
