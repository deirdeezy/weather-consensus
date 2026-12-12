# 31. Family testing places (8 added, 12 total)

Added eight named catalogue places (`status: "catalogue"`) to `config/places.json` after the four starting places (Kitimat, Terrace, Lakelse Lake, MK Bay Marina). Seven have daily station truth (six ECCC MSC 24-hour automatic stations in Canada and one NOAA GHCN-Daily station in the US) and are refreshed in light mode (`"light": true`: deterministic sources only, no ensembles, no shadow hourly variables) while still being scored nightly from Previous Runs history (`--fast-nightly`) so they earn local weights, habit fixes and Certainty. Tsawwassen has no valid 24-hour truth station and publishes the uncorrected model average with `"local track record unavailable"`, marked `"archive": "pending"` until the lead runs the archive script.

## Places added

Points and elevations are from Open-Meteo's elevation API (checked 12 Dec 2026). All Canadian truth stations were checked on 12 Dec 2026: ECCC `climate-daily` max, min and precipitation current to 10 or 11 Dec 2026, provider MSC (not NAV CANADA), 24-hour automatic stations.

| id | name | lat | lon | elev m | timezone | truth | normal (1991 to 2020) | ECCC city forecast | live obs station |
| --- | --- | ---: | ---: | ---: | --- | --- | --- | --- | --- |
| `victoria` | Victoria | 48.4284 | -123.3656 | 21 | `America/Vancouver` | ECCC `1018611` Victoria Gonzales CS (48.4133, -123.3248, 61 m) | none | `s0000775` BC Victoria | Victoria Gonzales CS (`1018611`, 3.5 km / 2.1 mi) |
| `powell-river` | Powell River | 49.8353 | -124.5247 | 44 | `America/Vancouver` | ECCC `1046392` Powell River (49.8346, -124.4968, 125 m) | `1046391` Powell River A | `s0000634` BC Powell River | Powell River (`1046392`, 2.0 km / 1.2 mi) |
| `squamish` | Squamish | 49.7016 | -123.1558 | 3 | `America/Vancouver` | ECCC `10476F0` Squamish Airport (49.7832, -123.1612, 54 m; 9.1 km north) | none | `s0000323` BC Squamish | Squamish Airport (`10476F0`, 9.1 km / 5.6 mi) |
| `burnaby` | Burnaby | 49.2488 | -122.9805 | 61 | `America/Vancouver` | ECCC `1108446` Vancouver Harbour CS (49.2954, -123.1219, 2.5 m; 11.5 km) | none | `s0000141` BC Vancouver | omitted (11.5 km / 7.1 mi exceeds `obs.MAX_KM` 10 km / 6.2 mi; see note below) |
| `vancouver` | Vancouver | 49.2827 | -123.1207 | 40 | `America/Vancouver` | ECCC `1108446` Vancouver Harbour CS | `1105669` N Vancouver Wharves | `s0000141` BC Vancouver | Vancouver Harbour CS (`1108446`, 1.4 km / 0.9 mi) |
| `tsawwassen` | Tsawwassen | 49.0063 | -123.0868 | 62 | `America/Vancouver` | none (`archive: "pending"`) | none | `s0000862` BC Richmond | Tsawwassen Ferry Auto (`1108291`, 3.4 km / 2.1 mi) |
| `ottawa` | Ottawa | 45.4215 | -75.6972 | 76 | `America/Toronto` | ECCC `6105978` Ottawa CDA RCS (45.3833, -75.7167, 79 m) | `6105976` Ottawa CDA | `s0000430` ON Ottawa (Kanata - Orléans) | Ottawa CDA RCS (`6105978`, 4.5 km / 2.8 mi) |
| `yuma` | Yuma | 32.6927 | -114.6277 | 63 | `America/Phoenix` | NOAA GHCN-Daily `USW00003145` Yuma MCAS (ICAO `KNYL`, 32.65, -114.6167, 65 m) | none | none (US) | none |

## Station choices and notes

- **Victoria**: Victoria Gonzales CS (`1018611`, MSC `WLM`) is a current 24-hour automatic ECCC station 3.5 km (2.1 mi) from downtown Victoria; no 1991 to 2020 normal is configured.
- **Powell River**: Powell River (`1046392`, MSC `VOP`) is a current 24-hour automatic ECCC station 2.0 km (1.2 mi) from the point; Powell River A (`1046391`) supplies the 1991 to 2020 climate normal.
- **Squamish**: Squamish Airport (`10476F0`, MSC `WSK`) is a current 24-hour automatic ECCC station 9.1 km (5.6 mi) north of the forecast point (noted in `truth.note`). Within the 10 km (6.2 mi) live observation limit.
- **Burnaby**: Vancouver Harbour CS (`1108446`, MSC `WHC`) is the nearest valid 24-hour MSC station at 11.5 km (7.1 mi) from the forecast point (noted in `truth.note`). Because 11.5 km (7.1 mi) exceeds `obs.MAX_KM` (10.0 km / 6.2 mi) and `docs/place-v1.schema.json` (`now.station.distance_km` maximum `10`), `obs_station` was left out for Burnaby so `obs.py` does not reject and log a refusal every hour. If the owner wants Burnaby to show Vancouver Harbour CS as live observations, raise `obs.MAX_KM` (or allow a per-station override) and update the schema maximum.
- **Vancouver**: Vancouver Harbour CS (`1108446`, MSC `WHC`) is 1.4 km (0.9 mi) from the forecast point; N Vancouver Wharves (`1105669`) supplies the 1991 to 2020 normal.
- **Tsawwassen**: No valid 24-hour truth station (the local climate station is a volunteer morning-read site whose day does not match our 06 UTC day). Configured as a plain catalogue place like Lakelse Lake, with `"archive": "pending"` until the archive script runs, plus ECCC city forecast `s0000862` (BC Richmond) and live SWOB observations from Tsawwassen Ferry Auto (`1108291`, MSC `VTF`, 3.4 km / 2.1 mi; station coordinates from the MSC SWOB station inventory).
- **Ottawa**: Ottawa CDA RCS (`6105978`, MSC `XOA`) is a current 24-hour automatic ECCC station 4.5 km (2.8 mi) from the point; Ottawa CDA (`6105976`) supplies the 1991 to 2020 normal.
- **Yuma**: NOAA GHCN-Daily `USW00003145` (Yuma MCAS, ICAO `KNYL`) via NCEI Access Data Service v1 (`backend/wxc/noaa.py`, US Government public domain). NCEI lags roughly 10 days behind real time; `score.already_scored()` recognises NOAA lag so the second daily nightly slot does not re-score Yuma unnecessarily. No ECCC city forecast, alerts, fog, normal or SWOB live observations; all ECCC features skip cleanly.
- **`sky_breaks_k`**: The publisher has no default (`sky.sunny_breaks()` returns `False` when `k` is absent), so all eight new places copy Kitimat's values (`{"1": 2, "2": 2, "3": 2}`).

## Climate day windows

Our scoring climate day runs **06:00 UTC to 06:00 UTC** (`backend/wxc/daily.py`, `CLIMATE_DAY_OFFSET_H = -6`).

- **All six Canadian ECCC 24-hour automatic stations** (Victoria, Powell River, Squamish, Burnaby, Vancouver, Ottawa): ECCC's climatological day for 24-hour synoptic/automatic stations runs **06:00 UTC to 06:00 UTC** across Canada (0 hours difference from our window; in Ottawa that is 01:00 EST / 02:00 EDT to 01:00 EST / 02:00 EDT).
- **Yuma** (`USW00003145`, `America/Phoenix`, MST = UTC-7 year-round, no DST): NOAA GHCN-Daily airport (`USW*`) records cover local standard midnight to midnight, which is **07:00 UTC to 07:00 UTC** (1 hour difference from our 06:00 UTC window).
- **Tsawwassen**: no truth station (plain model average).
- **Summary**: no truth place's station daily window differs from ours by more than 1 hour.

## Open-Meteo call estimate

Using the measured figures from [30. Checked places](30-places.md):

- Hourly refresh per light or plain place (deterministic sources only, no ensembles, no shadow hourly): **about 46 weighted units/day** (measured range 40 to 46).
- Warm nightly (`--fast-nightly`) per scored place: **21.6 weighted units/day**.
- First full night (and weekly Sunday full rebuild) per scored place: **189 weighted units** for Previous Runs, plus one-time Single Runs backfill for days 8 to 14 (cached once downloaded).

| Group | Refresh (units/day) | Warm nightly (units/day) | Warm daily total | First full night (Previous Runs) |
| --- | ---: | ---: | ---: | ---: |
| 7 new scored light places | 322.0 | 151.2 | 473.2 | 1,323.0 |
| 1 new plain place (Tsawwassen) | 46.0 | 0.0 | 46.0 | 0.0 |
| **8 new places subtotal** | **368.0** | **151.2** | **519.2** | **1,323.0** |
| Existing 4 places (`30-places.md` baseline: 365.6; with Terrace 2-point nightly: 408.8) | 344.0 | 21.6 to 64.8 | 365.6 to 408.8 | 189.0 to 378.0 |
| **All 12 places total** | **712.0** | **172.8 to 216.0** | **884.8 to 928.0** | **1,512.0 to 1,701.0** |

In steady state, all 12 places sit at roughly **885 to 928 weighted units/day** (under 10% of Open-Meteo's 10,000/day free limit, under 19% of the 5,000/day planning limit, and about 27,400 to 28,800 units per 31-day month against the 300,000/month limit).

## Live steps for the lead

1. **Dry run check** (contacts Open-Meteo free metadata endpoints only, 0 counted calls):
   ```sh
   PLACE_CATALOGUE=1 uv run python backend/scripts/refresh.py --dry-run
   ```
   Confirm all 12 places appear (Kitimat with 12 sources, the other 11 with 9 deterministic sources) and `Open-Meteo: no counted calls`.
2. **Archive Tsawwassen** (exact commands from `docs/handoff/30-places.md`), then remove `"archive": "pending"` from Tsawwassen in `config/places.json` once `config/catalogue-archive.json` has its verified record:
   ```sh
   python docs/research/catalogue/archive.py --cache "$ARCHIVE"
   python docs/research/catalogue/verify.py --cache "$ARCHIVE" --output config/catalogue-archive.json
   python docs/research/catalogue/cost.py --store "$FROZEN_STORE"
   ```
3. **Initial live refresh and obs** for the new places (populate `data/store/<place>/` before the first publish or nightly):
   ```sh
   PLACE_CATALOGUE=1 uv run python backend/scripts/refresh.py
   PLACE_CATALOGUE=1 uv run python backend/scripts/obs.py
   ```
4. **First full nightly scoring** (stage in small batches with `--place <id>` so the first full Previous Runs + Single Runs backfill stays well under Open-Meteo's daily and minutely limits, and verify live NCEI GHCN-Daily download for `yuma`):
   ```sh
   PLACE_CATALOGUE=1 uv run python backend/scripts/score.py --fast-nightly --place victoria
   PLACE_CATALOGUE=1 uv run python backend/scripts/score.py --fast-nightly --place yuma
   ```
   (Repeat for `powell-river`, `squamish`, `burnaby`, `vancouver`, `ottawa`.)
5. **Publish and verify** `public/places.json` lists all 12 places and each `public/<place>.json` validates against `docs/place-v1.schema.json`.
6. **Decide on Burnaby live obs**: either leave `obs_station` absent for Burnaby (respecting the 10 km / 6.2 mi rule) or approve widening `obs.MAX_KM` and `docs/place-v1.schema.json` to include Vancouver Harbour CS at 11.5 km (7.1 mi).

## Lead review (12 Dec 2026)
- Live check from one home connection: Victoria, Yuma and Tsawwassen pulled, scored and published cleanly. Victoria day 1 high consensus recent miss 0.74 deg C (1.34 deg F) on 9 sources; Yuma 0.47 deg C (0.85 deg F), with NOAA records through the NCEI lag. These are the scoring script's own outputs, not a backtest.
- Changed after review: a light place no longer downloads the 200-day Single Runs backfill for days 8 to 14. The first try took about 35 minutes and was on course for about 1,800 counted calls per place, which would overrun the nightly job and most of the daily allowance for seven places. Light places are now scored on days 1 to 7 only (highs, lows and precipitation: weights, habit fix, Certainty). Days 8 to 14 are a plain average without Certainty, the same rule as Terrace's town blend (`wxc.townblend.scored`, `scores["scored"]`).
- Measured cost: the first night's Previous Runs download is 180 weighted units per scored place (Yuma, measured), then the warm nightly. Seven scored places: about 1,260 units on the first night.
- Burnaby has no live "now" block: Vancouver Harbour is 11.5 km away, over the 10 km rule.
- To do: Tsawwassen archive (commands above), then remove `"archive": "pending"`.
