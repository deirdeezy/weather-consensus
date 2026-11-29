# What it would cost to serve places across Canada and the US

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/29-places-location` (`856f7f7`). Rerun offline: `places_location/place_scaling.py` reproduces the inputs, all 48 scenario rows quoted below and the seed table exactly. Every cost is an assumption-driven planning number, not a measurement: users, cells, runner seconds and the 395 a place a day (an upper bound from `docs/HOSTING.md`). Prices and limits were read by ChatGPT on 28 Nov 2026 and not rechecked in this review; recheck them before any cost decision.

Keep the named-place engine for the pilot. It gives a measured forecast error where a station verifies the forecast, and another reader of the same place costs no extra weather calls. At the current upper estimate of 395 weighted calls per place per day, 25 places use 9,875 of the free service's 10,000 daily allowance. Twelve places fit a 5,000/day operating budget with headroom for other work. Supporting 30 places continuously would require a measured average of at most 333 calls per place per day, and 100 places would require at most 100. The nightly alone measured 189 per place. Measure a full week of headers across places before committing to a free network size. [Project measurements](../HOSTING.md) · [Provider limits, rates and terms](PLACES_SOURCES.md)

For broader coverage, test whether weights learned at one station help a forecast at another. If that holds in coastal, mountainous and inland areas, add an on-demand cache of forecast cells. Keep a manual place choice and show when a forecast uses a distant station or neighbouring cell. The matrix below sets a budget for that work. It cannot establish forecast skill or demand.

## Four engines

| Engine | Accuracy and failure behaviour | What leaves the phone | What carries over |
|---|---|---|---|
| A. Published station places | Preserves current on-station skill. Picking a distant place substitutes that place's weather. A served forecast survives upstream trouble until its displayed issue time becomes stale. | With bundled search, only the selected place ID and ordinary network metadata including IP reach the static host. The server contacts weather providers for the published place. | Existing data download, station scoring, blend, public JSON and iOS decoding. Add a place catalogue and parallel station jobs. |
| B. Phone applies station weights | Queries model grids for the selected position, but transplanted weights, local corrections and cold-start behaviour require held-out testing. On-device blends can drift from the reference implementation. Nine responses increase latency and points of failure. | Free direct route sends IP and coordinates to Open-Meteo. For the priced route, a keyed broker receives IP and coordinates and sends coordinates with its own IP to the provider. The static host sees the station ID used for weights. | Keep server scoring. Port model normalization, daily aggregation, missing-model rules, blending and parity tests to Swift. Publish a versioned weights schema. A paid key stays at the broker. |
| C. Precomputed server grid | Returns the same forecast throughout one cell. Grid terrain and transferred station weights need validation. Slow or incomplete cycles can leave an entire region on an older forecast. Serve complete versioned generations. | A static tile/cell ID and IP reach the host. Upstream requests identify preselected grid centres. | Reuse server-side forecast logic and JSON. Add grid registration, station-to-cell assignment, job partitioning, object manifests and an iOS cell selector. |
| D. On-demand cell cache | Same expected forecast as C for the same cell, engine and cycle. First reads can wait on the provider. Serve the last successful cycle while one worker refreshes the cell. Rate-limit cache misses and set a maximum age. | A client-computed cell ID and IP reach the edge. On a cache miss the provider sees the cell centre and edge IP. The selected verification card reveals its station ID to the static host. | Reuse station verification, blends and client response schema. Add cycle-keyed storage, concurrent request coalescing, a circuit breaker, stale-data policy and a queue or origin worker for expensive fills. |

These paths assume local search and no analytics, account or advertising ID. Optional MapKit/web search sends typed input to its provider as described in the source note. Free Open-Meteo limits can apply to the application as well as the IP, and the free endpoint has no guaranteed uptime. The phone design uses nine deterministic models in the estimate. Additional ensemble, current-observation or station-local features need their own data paths and cost before claiming feature parity. [Location, upstream terms and attribution](PLACES_SOURCES.md)

## Operating assumptions and observations

- **Measured once.** The Kitimat snapshot at data commit `9621709fdcc2c2323b2f0736e74232ea3776c6b8` publishes a 22,580-byte forecast (4,682 gzip), a 44,398-byte score object (6,011 gzip) and a 13,045-byte Tested card (2,170 gzip). The nine latest deterministic response bodies together occupied 26,316 gzip bytes. The mean on-disk fixed-run file was 11,154 bytes. These are application payloads from one place. HTTP headers, app assets, locale-specific data, TLS and retries are additional.
- **Weather calls.** All designs retain S station-verified places, including their dispatch and nightly training, at 395 weighted units per station per day. A published station token costs zero additional units per view. B adds nine 1-unit pulls for each view. C adds nine pulls per cell per cycle, D per active cell per cycle. Simple multi-location batching saves HTTP traffic but does not justify treating multiple weighted locations as one. Check production cost headers, caches and refresh cadence before changing these budgets. [Measured request costs](../HOSTING.md) · [Weighting and plans](PLACES_SOURCES.md)
- **Demand and grid.** Model 30 days, U daily active users, two views per day, one Tested card per user per month and one set of station weights per phone per day. C uses a planning grid of 32,000 land cells, about 20 million km² at 25 × 25 km per cell. This sets the arithmetic scale and does not define a validated cell footprint. C refreshes four cycles per day. D fills one active set per cycle, sized `min(32,000, ceil(0.2 × U))`. With these assumptions D saturates at 160,000 daily users. Change `--cells` and `--active-share` to test a smaller region, higher resolution or more dispersed users.
- **Runner.** Allow 60 seconds per station nightly plus one second for each of 48 station-level refresh or light-update tasks each day. Add 30 seconds per scheduled invocation, 50 per day. C adds six seconds per cell per cycle; D performs cell fills outside Actions. These are capacity assumptions, with no multi-station timing benchmark. Extra per-shard start-up, retries and contention increase consumption. Standard public-repository runners currently cost $0. The checked-in workflows set 60/30/15-minute nightly/refresh/light job timeouts. GitHub's hosted-job cap is six hours. At this pace, a serial 32,000-cell cycle needs 53.3 hours. Finishing within six hours takes at least nine simultaneous workers with evenly divided work, before queueing or retries. [Job limits and billing](PLACES_SOURCES.md)
- **Weather price.** Values use European monthly list prices before tax and currency conversion. €99 Professional supplies the historical endpoints and 5 million units. Above that the script prices whole 10-million blocks at the public quantity rates. Confirm provider capacity and contractual terms before launch at the high end. A €29 Standard subscription would need a separate source for station-training history. [Price tiers and volume selector](PLACES_SOURCES.md)

## Monthly weather service

Each cell shows **million weighted calls per 30 days / EUR per month**. It excludes one-time seeding, object storage, runner capacity beyond public Actions and optional location search. The executable CSV retains exact counts.

| Stations | Daily users | A. Station places | B. Phone | C. Full grid | D. Cell cache |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 1,000 | 1.185 / €99 | 1.725 / €99 | 35.745 / €420 | 1.401 / €99 |
| 100 | 10,000 | 1.185 / €99 | 6.585 / €160 | 35.745 / €420 | 3.345 / €99 |
| 100 | 100,000 | 1.185 / €99 | 55.185 / €600 | 35.745 / €420 | 22.785 / €345 |
| 100 | 1,000,000 | 1.185 / €99 | 541.185 / €4,675 | 35.745 / €420 | 35.745 / €420 |
| 1,000 | 1,000 | 11.850 / €260 | 12.390 / €260 | 46.410 / €500 | 12.066 / €260 |
| 1,000 | 10,000 | 11.850 / €260 | 17.250 / €260 | 46.410 / €500 | 14.010 / €260 |
| 1,000 | 100,000 | 11.850 / €260 | 65.850 / €665 | 46.410 / €500 | 33.450 / €420 |
| 1,000 | 1,000,000 | 11.850 / €260 | 551.850 / €4,760 | 46.410 / €500 | 46.410 / €500 |
| 5,000 | 1,000 | 59.250 / €600 | 59.790 / €600 | 93.810 / €900 | 59.466 / €600 |
| 5,000 | 10,000 | 59.250 / €600 | 64.650 / €665 | 93.810 / €900 | 61.410 / €665 |
| 5,000 | 100,000 | 59.250 / €600 | 113.250 / €1,080 | 93.810 / €900 | 80.850 / €855 |
| 5,000 | 1,000,000 | 59.250 / €600 | 599.250 / €5,100 | 93.810 / €900 | 93.810 / €900 |

## Runner, bandwidth and hosting ceilings

| Stations | A, B or D Actions minutes/month | C Actions minutes/month | A published MB | B published MB | C published MB | D published MB |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 6,150 | 390,150 | 3.562 | 5.744 | 723.865 | 1.304 |
| 1,000 | 54,750 | 438,750 | 35.625 | 57.443 | 735.605 | 13.045 |
| 5,000 | 270,750 | 654,750 | 178.125 | 287.215 | 787.785 | 65.225 |

The published-site columns use the uncompressed latest JSON objects. D stores its forecast cell objects at the edge and serves its station cards through Pages. A 1 GB published-site cap leaves C at about 788 MB with 5,000 stations before app assets, history or another generation. A doubled grid or two retained complete generations would exceed it. At the assumed 60 seconds per station, one serial nightly needs about 100 minutes for the smallest network and 5,000 minutes for the largest, before overhead. Shard and measure before using the figures as an operating budget. [GitHub Pages size and transfer limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) · [Actions limits](https://docs.github.com/en/actions/reference/limits)

| Daily users | A or C Pages GB/month | B weight and card Pages GB/month | B additional mobile weather GB/month | D total delivered GB/month | D Pages GB/month |
|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.283 | 0.182 | 1.579 | 0.283 | 0.002 |
| 10,000 | 2.831 | 1.825 | 15.79 | 2.831 | 0.022 |
| 100,000 | 28.309 | 18.25 | 157.896 | 28.309 | 0.217 |
| 1,000,000 | 283.09 | 182.5 | 1578.96 | 283.09 | 2.17 |

At one million users A, B and C exceed the 100 GB/month soft Pages bandwidth limit on these payloads alone. D keeps only card traffic on Pages. B's weather payloads traverse the paid broker if one is required. Phone-control traffic, forecast availability checks and response headers increase consumption. All transfer figures use decimal GB.

For an object-storage alternative the model keeps latest serving objects in R2 Standard, assumes every intended read reaches origin, and charges writes for every modeled publication. D puts only its cell forecasts there. A and C need an alternate distribution path if Pages traffic is exceeded. Example monthly prices are in USD. R2 has free internet egress, 10 GB-month storage, one million Class A and ten million Class B operations included. Above them the modeled rates are $0.015 per GB-month, $4.50 per million writes and $0.36 per million reads, applying billing-unit rounding. Optional Worker compute uses the $5 base, 10 million requests and 30 million CPU-ms included. B budgets 20 ms CPU per view and D budgets 2 ms per view plus 40 ms per cold fill. Network waits, queues, unmeasured origin compute, private runners, persistent training history and operational labour each need a separate budget. Edge cache hits can reduce origin reads. [R2 rates](https://developers.cloudflare.com/r2/pricing/) · [Workers rates](https://developers.cloudflare.com/workers/platform/pricing/)

| Engine | 1k users/100 stations, R2 + Worker USD | 1M users/5k stations, R2 + Worker USD |
|---|---:|---:|
| A. Station places | $0.00 + $0.00 | $49.86 + $0.00 |
| B. Phone | $0.00 + $5.00 | $7.56 + $43.40 |
| C. Full grid | $13.50 + $0.00 | $31.86 + $0.00 |
| D. Cell cache | $0.00 + $5.00 | $31.50 + $24.87 |

For a validated ≤12-place pilot with low traffic and no commercial features, public runners, Pages and free noncommercial weather access can fit $0. At 100 stations and 1,000 daily users the current assumptions already require €99/month for A. The same D case models €99/month weather and $5/month edge compute.

## The first 200 training days

The existing API pattern requests nine weighted Previous Runs histories at 20 units each plus nine fixed-issue cycles at one unit each on each of 200 dates. That is 1,980 weighted units and 1,809 forecast HTTP requests per station. Daily observation downloads and retries are additional. These are seed-only counts. Daily operating calls compete for the same quota. With live use L and a cap C, the lower-bound seed duration is `ceil(seed / (C − L))` where C exceeds L. Under the operator's conservative 5,000/day allocation the largest network would take over five years even with no live workload.

| Stations | Weighted full API seed | Forecast HTTP requests | Days at 5k/day | Days at 10k/day | Fixed JSON raw GB | AWS recent range GB, 16–64 KiB | Remaining weighted API units |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 198,000 | 180,900 | 40 | 20 | 2.008 | 2.654–10.617 | 117,000 |
| 1,000 | 1,980,000 | 1,809,000 | 396 | 198 | 20.077 | 26.542–106.168 | 1,170,000 |
| 5,000 | 9,900,000 | 9,045,000 | 1,980 | 990 | 100.386 | 132.71–530.842 | 5,850,000 |

A one-off seed of 100, 1,000 or 5,000 stations in an otherwise empty month uses 198,000, 1.98 million or 9.9 million units respectively. It could fit €0 spread across at least 20 days, €99 or €160 under the listed plans, subject to per-minute, per-hour and daily caps. With recurring operations in the same month, add seed to operating units before choosing the volume block. All counts presume the provider actually has the model, issue and variable. Inventory effective dates first and represent missing archives explicitly. [Coverage and plans](PLACES_SOURCES.md)

Open-Meteo's public AWS fixed-run layout retains roughly three months and excludes ensembles. Its long public time series overwrite vintages, so those data cannot reproduce a historical issue. For an illustrative 90 recent days, nine physical model families and two variables imply 1,620 run-variable groups. Group stations by native grid chunk, issue byte-range GETs once per shared chunk, and record grid/elevation, forecast issue, lead and correction settings. At an assumed effective 16–64 KiB per station per group the table gives the network range to investigate. These are sensitivity inputs. Compressed chunks, seek tables, time slicing, retries, overlapping stations and model components can change both request count and transferred bytes. Anonymous access to the open bucket removes weighted API calls for those retrieved variables. It does not price the caller's compute or storage. Compare sampled bulk results to the same cycle of the API before expanding the method. [AWS registry](https://registry.opendata.aws/open-meteo/) · [Layout, chunking and retention](https://github.com/open-meteo/open-data#data-organization) · [Alternate fixed GFS data](https://registry.opendata.aws/noaa-gfs-bdp-pds/)

If those 90 days match, the last column budgets the remaining 110 issue dates plus the nine Previous Runs requests per station. At 5,000 stations that means 5.85 million weighted units in addition to bulk extraction. A provider-specific archive might supply some of that history, subject to retention, licences and a proven matching interpolation. For comparison the full 200-day API JSON seed alone is about 100.4 GB raw at 5,000 stations. Storing it for a full month in otherwise empty R2 Standard would model $1.37 in capacity and up to $36 in writes if all 9 million single files were uploaded once individually. Packing station/date partitions reduces write operations. Those costs exclude observation downloads, GETs and version retention. Compare a real stratified sample's bytes, request count, CPU and API differences before bulk import.

## Reproduce

Use the project Python environment and a clone containing the pinned data commit (normally in the history of the `data` branch). Each invocation reconstructs the Kitimat serving payload offline in a temporary cache directory. The script writes CSV to standard output. The inputs command prints the measured bytes and the seed command prints the seed assumptions.

```sh
python docs/research/places_location/place_scaling.py --table inputs
python docs/research/places_location/place_scaling.py --table scenarios
python docs/research/places_location/place_scaling.py --table seed
python docs/research/places_location/place_scaling.py --cells 8000 --active-share 0.05
python -m pytest -q tests/test_place_scaling.py
```
